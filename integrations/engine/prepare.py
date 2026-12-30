"""Isolated CPU model assembly and publication order. No runtime observations."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parents[2]
sys.path[0:0] = [str(HERE), str(HERE / "integrations/pretrained"), str(Path(sys.argv[1]) / "scripts")]

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import read_bytes, read_document
from safetensors.torch import load
from checkpoint import model_for, parts
from common import check_trainer
from export_weights import save_projection, weights
import torch
from transformers import LlamaConfig, LlamaForCausalLM


def models(job):
    if "base" in job:
        first = model_for(job)
        if "candidate" in job:
            second = model_for(job, "candidate")
        else:
            spec = job["projections"]
            payload = read_bytes(Path(spec["path"]), spec["bytes"])
            require(sha(payload) == spec["sha256"], "candidate changed")
            check_trainer(payload, job["versions"][1])
            tensors = load(payload)
            second = deepcopy(first)
            for i, pair in parts(second).items():
                for role, target in zip(("gate", "up"), pair, strict=True):
                    src = tensors.pop(f"model.layers.{i}.mlp.{role}_proj.weight")
                    require(src.shape == target.shape and src.dtype == torch.bfloat16 and torch.isfinite(src).all(),
                            "invalid second-version projection")
                    target.copy_(src)
            require(not tensors, "unexpected tensors in the projection file")
    else:
        torch.manual_seed(166)
        config = LlamaConfig(**job["geometry"], bos_token_id=1, eos_token_id=2)
        first = LlamaForCausalLM(config).bfloat16().eval().requires_grad_(False)
        second = deepcopy(first)
        # A deterministic change, large enough to expose the stale KV effect.
        second.model.layers[0].mlp.gate_proj.weight.mul_(-2)
        second.model.layers[0].mlp.up_proj.weight.mul_(2)
    changed = []
    for (name, x), (other, y) in zip(first.named_parameters(), second.named_parameters(), strict=True):
        require(name == other, "different model layouts")
        if not torch.equal(x.view(torch.uint8), y.view(torch.uint8)):
            require(name.endswith((".mlp.gate_proj.weight", ".mlp.up_proj.weight")),
                    "only gate and up projections may change")
            changed.append(name)
    require(changed, "identical releases")
    return first, second


def main():
    torch.set_num_threads(1)
    job = read_document(Path("job.json"))
    order, cfg = job["order"], job["geometry"]
    layers = [dict(id=i, width=cfg["hidden_size"], intermediate=cfg["intermediate_size"], dtype="BF16")
              for i in range(cfg["num_hidden_layers"])]
    folder = Path("planned/weights")
    folder.mkdir(parents=True)
    updates = []
    start = 0
    for idx, model in enumerate(models(job)):
        # Only fresh, trusted serialization reaches vLLM. No user tokenizer or executable config.
        model.save_pretrained(f"model{idx}", safe_serialization=True)
        calls = order["requests"][2*idx:2*idx+2]
        stop = start + sum(len(r["tokens"]) - r["past"] for r in calls)
        v = calls[0]["version"]
        source = parts(model)
        target = {i: torch.cat(pair) for i, pair in source.items()}
        sent = save_projection(folder / f"trainer-{v}.safetensors", source, version=v, world=1)
        expected = save_projection(folder / f"tp0-{v}.safetensors", target, version=v, world=1,
                                   rank=0, layout="gate_up")
        updates.append(dict(version=v, start=start, stop=stop, label=v, trainer=weights(folder, "split", sent),
                            workers=[dict(rank=0, ack=v, weights=weights(folder, "gate_up", expected))]))
        start = stop
    manifest = dict(format="weight-sync-release-v1", world=1, numTokens=start, layers=layers,
                    releases=updates, probes=None)
    raw = encoded(manifest)
    (folder / "release.json").write_bytes(raw)
    order["manifestSHA256"] = sha(raw)
    (folder.parent / "vllm.json").write_bytes(encoded(order))


if __name__ == "__main__":
    main()
