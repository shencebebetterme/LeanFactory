"""Negative controls on actual paged model calls, isolated from the normal capture path."""
from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from integrations.pretrained import consumer
from integrations.pretrained.common import NAME, need
from integrations.pretrained.run import make_order


def check(job, dest, mode, expected):
    original = consumer.model_for
    fires = []
    calls = 0

    with ExitStack() as stack:
        def instrument(order):
            model = original(order)
            if mode in ("input", "position", "cache"):
                def inject(module, args, kwargs):
                    nonlocal calls
                    if kwargs.get("cache") is None:
                        return
                    calls += 1
                    if calls != 4:
                        return
                    if mode == "cache":
                        kwargs["cache"] = None
                    else:
                        key = "input_ids" if mode == "input" else "position_ids"
                        actual = kwargs[key].clone()
                        if mode == "input":
                            need(actual[0, -1].item() == order["prompts"]["warm"][-1], "wrong test suffix")
                        actual[0, -1] += 1
                        kwargs[key] = actual
                    fires.append(mode)
                stack.callback(model.register_forward_pre_hook(inject, with_kwargs=True).remove)
            elif mode == "embedding":
                def replace(module, args):
                    ids = args[0].clone()
                    ids[0, -1] += 1
                    fires.append(mode)
                    return (ids,)
                stack.callback(model.model.embed_tokens.register_forward_pre_hook(replace).remove)
            else:
                # Preserve module hooks. Bypass or change only the inner linear operator.
                up = model.model.layers[-1].mlp.up_proj
                linear = up.forward

                def changed(x):
                    fires.append(mode)
                    if mode == "skip":
                        return torch.zeros((*x.shape[:-1], up.weight.shape[0]), dtype=x.dtype)
                    word = up.weight.view(torch.int16)[-1, -1]
                    word.bitwise_xor_(1)
                    try:
                        return linear(x)
                    finally:
                        word.bitwise_xor_(1)
                stack.enter_context(patch.object(up, "forward", changed))
            return model

        stack.enter_context(patch.object(consumer, "model_for", instrument))
        try:
            consumer.deploy(job, dest, "good")
        except ValueError as exc:
            need(fires == [mode] and str(exc) == expected, f"unexpected failure for {mode}: {exc}")
            need(not any((dest / name).exists() for name in ("audit.json", "bindings.json")),
                 "a failed live call produced evidence")
            return
        raise ValueError(f"missed live {mode} fault")


def main():
    root, tmp, checkpoint, packet = map(Path, sys.argv[1:5])
    sys.path.insert(0, str(root / "lean-kv-cache" / "scripts"))
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    need(sys.argv[5] in ("local", "public"), "unexpected test profile")
    tiny = sys.argv[5] == "local"
    args = SimpleNamespace(checkpoint=checkpoint / "base" if tiny else checkpoint,
                           candidate=checkpoint / "candidate" if tiny else None,
                           model="local/demo" if tiny else NAME, world=2 if tiny else 3,
                           first_version=101 if tiny else 41, second_version=317 if tiny else None,
                           prompts=checkpoint / "workload.json" if tiny else None,
                           controls=False)
    order = make_order(args)
    with TemporaryDirectory(dir=tmp) as name:
        stage = Path(name)
        shutil.copytree(packet / "good/weights", stage / "weights")
        check(order, stage, "input", "unexpected paged input_ids")
        if tiny:
            check(order, stage, "position", "unexpected paged position_ids")
            check(order, stage, "cache", "unexpected paged cache")
            check(order, stage, "embedding", "unexpected ATen embedding indices")
            check(order, stage, "skip", "missing or reordered ATen gate/up execution")
            check(order, stage, "weight", "projection changed inside forward")


if __name__ == "__main__":
    main()
