"""Bind one eager paged call to its actual embedding indices, positions and gate/up operators."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack

import torch
from torch.utils._python_dispatch import TorchDispatchMode

from common import need


def sequence(tensor, expected, what):
    need(isinstance(tensor, torch.Tensor) and tensor.dtype == torch.long and tensor.device.type == "cpu"
         and tensor.shape == (1, len(expected)) and tensor.tolist() == [expected], f"unexpected {what}")


def region(tensor):
    return (tensor.data_ptr(), tensor.shape, tensor.stride(), tensor.dtype)


class Operators(TorchDispatchMode):
    """Observe the tensors after module pre-hooks, at the pinned eager ATen boundary."""
    def __init__(self, model, order, world):
        super().__init__()
        from mount_observer import observe
        self.observe = observe
        self.ids = order["tokens"][order["past"]:]
        self.world = world
        self.embedding = region(model.model.embed_tokens.weight)
        self.params = {region(getattr(layer.mlp, k + "_proj").weight): (i, k)
                       for i, layer in enumerate(model.model.layers) for k in ("gate", "up")}
        need(len(self.params) == 2 * len(model.model.layers), "aliased projection parameters")
        self.checked_ids = 0
        self.stamps = {}

    def __torch_dispatch__(self, func, types, args=(), kwargs=None):
        if func == torch.ops.aten.embedding.default:
            weight, ids = args[:2]
            need(region(weight) == self.embedding and not self.checked_ids, "unexpected embedding table")
            sequence(ids, self.ids, "ATen embedding indices")
            self.checked_ids = ids.numel()
        elif func == torch.ops.aten.linear.default:
            x, weight = args[:2]
            key = self.params.get(region(weight))
            if key is not None:
                need(self.checked_ids == len(self.ids) and x.shape == (1, len(self.ids), weight.shape[1])
                     and key not in self.stamps, "unexpected projection invocation")
                # An earlier module hook alone cannot detect a replaced weight inside forward().
                self.stamps[key] = self.observe(weight, self.world, False)
        return func(*args, **(kwargs or {}))

    def verify(self, recorded):
        need(self.checked_ids == len(self.ids) > 0 and list(self.stamps) == list(self.params.values()),
             "missing or reordered ATen gate/up execution")
        for (layer, part), (_, full, shards) in self.stamps.items():
            stamp = recorded["layers"][layer]
            key = part + "Sha256"
            need(stamp["layer"] == layer and full == stamp[key] and
                 shards == [s[key] for s in stamp["shards"]], "projection changed inside forward")


@contextmanager
def measured_call(model, cache, order, observer):
    """No hooks remain active during the later, uncached reference evaluation."""
    actual = Operators(model, order, observer.world)
    positions = list(range(order["past"], order["total"]))
    entered, completed, outputs = [], [], []
    start = len(observer.forwards)

    def check_inputs(module, args, kwargs):
        need(kwargs.get("cache") is cache and kwargs.get("inputs_embeds") is None, "unexpected paged cache")
        sequence(kwargs.get("input_ids"), actual.ids, "paged input_ids")
        sequence(kwargs.get("position_ids"), positions, "paged position_ids")
        entered.append(module)

    def check_positions(module, args, kwargs):
        sequence(kwargs.get("position_ids"), positions, "rotary position_ids")
        entered.append(module)

    def output(module, args, result):
        outputs.append(result.logits[0, -1].clone())

    with ExitStack() as stack:
        for module in (model, model.model):
            stack.callback(module.register_forward_pre_hook(check_inputs, with_kwargs=True).remove)
        rotary = model.model.rotary_emb
        stack.callback(rotary.register_forward_pre_hook(check_positions, with_kwargs=True).remove)
        for i, layer in enumerate(model.model.layers):
            def finished(module, args, kwargs, result, index=i):
                need(kwargs.get("cache") is cache, "unexpected decoder cache")
                sequence(kwargs.get("position_ids"), positions, "decoder position_ids")
                completed.append(index)
            stack.callback(layer.register_forward_hook(finished, with_kwargs=True).remove)
        stack.callback(model.register_forward_hook(output).remove)
        with actual:
            yield outputs, actual
    need(entered == [model, model.model, rotary] and len(outputs) == 1, "incomplete model forward")
    need(completed == list(range(len(model.model.layers))), "incomplete decoder execution")
    need(len(observer.forwards) == start + 1, "missing forward readback")
    observed = observer.forwards[-1]
    need((observed["request"], observed["version"]) == (order["request"], order["version"]),
         "wrong forward registration")
    actual.verify(observed)
