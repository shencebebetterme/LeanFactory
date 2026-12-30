"""Trusted, local callbacks for one eager CPU model worker."""
from __future__ import annotations

from hashlib import sha256
import os

import torch
from vllm.forward_context import get_forward_context

from factory.acceptance.protocol import require


def raw(x):
    require(x.device.type == "cpu" and x.dtype == torch.bfloat16, "expected CPU BF16 values")
    return x.detach().contiguous().view(torch.uint8).numpy().tobytes()


def effective(layer, width):
    # The CPU kernel may pack or discard the original weight parameter.
    # Probe its *actual* bias-free linear operator on every coordinate.
    # Calling forward directly bypasses observation hooks only on the probes.
    x = torch.eye(width, dtype=torch.bfloat16, device="cpu")
    y, bias = layer.forward(x)
    require(bias is None and y.shape[0] == width and torch.isfinite(y).all().item(), "bad projection")
    return y.t().contiguous()


def block_digest(layer, address):
    data = layer.kv_cache
    require(data.ndim == 5 and data.shape[0] == 2 and data.shape[3] == 32 and
            0 < address < data.shape[1], "unsupported CPU KV layout")
    return sha256(raw(data[:, address])).hexdigest()


def projections(worker, path, version):
    # This is the receiver side of the publication. Never copy the proposed target.
    from export_weights import save_projection

    model = worker.model_runner.get_model()
    with torch.inference_mode():
        values = {i: effective(layer.mlp.gate_up_proj, model.config.hidden_size)
                  for i, layer in enumerate(model.model.layers)}
        save_projection(path, values, version=version, world=1, rank=0, layout="gate_up")
    return os.getpid()


def attach(worker):
    model = worker.model_runner.get_model()
    require(type(model).__name__ == "LlamaForCausalLM" and type(worker.model_runner).__name__ == "CPUModelRunner",
            "expected the stock eager CPU Llama runner")
    worker.observations = []
    width, height = model.config.hidden_size, model.config.intermediate_size

    def begin(module, args, kwargs):
        worker.observations.append(dict(ids=kwargs["input_ids"].tolist(), positions=kwargs["positions"].tolist(),
                                        shards=[], before=[], after=[]))

    def attention(index):
        def observed(layer, args, kwargs):
            row = worker.observations[-1]
            md = get_forward_context().attn_metadata[layer.layer_name]
            length, = md.seq_lens.tolist()
            table, = md.block_table.tolist()
            # Read the assigned part of the worker's table. The remaining capacity
            # can contain stale or uninitialized padding unrelated to this request.
            table = table[:(length + 31)//32]
            for key, actual in (("table", table), ("slots", md.slot_mapping.tolist()), ("length", length)):
                require(row.setdefault(key, actual) == actual, "different metadata on separate layers")
            require(index == len(row["after"]) and md.num_actual_tokens == len(row["ids"])
                    and not md.use_sdpa_prefill and md.causal, "unexpected CPU attention execution")
            if row["positions"][0] >= 32:
                row["before"].append(block_digest(layer, table[0]))
        return observed

    def completed(index):
        def observed(layer, args, result):
            row = worker.observations[-1]
            require(index == len(row["after"]) and result.shape[0] == len(row["ids"]), "missing attention")
            row["after"].append(block_digest(layer, row["table"][0]))
        return observed

    def projected(index):
        def observed(layer, args, result):
            row = worker.observations[-1]
            count = len(row["ids"])
            require(index == len(row["shards"]) and tuple(args[0].shape) == (count, width) and
                    tuple(result[0].shape) == (count, 2*height), "missing gate/up forward")
            gate, up = effective(layer, width).chunk(2)
            row["shards"].append(dict(rank=0, layer=index, gateSha256=sha256(raw(gate)).hexdigest(),
                                      upSha256=sha256(raw(up)).hexdigest()))
        return observed

    def scores(layer, args, result):
        row = worker.observations[-1]
        require("bf16le" not in row and tuple(result.shape) == (1, model.config.vocab_size)
                and torch.isfinite(result).all().item(), "missing or non-finite greedy logits")
        row["bf16le"] = raw(result).hex()

    model.register_forward_pre_hook(begin, with_kwargs=True)
    for i, block in enumerate(model.model.layers):
        block.self_attn.attn.register_forward_pre_hook(attention(i), with_kwargs=True)
        block.self_attn.attn.register_forward_hook(completed(i))
        block.mlp.gate_up_proj.register_forward_hook(projected(i))
    model.logits_processor.register_forward_hook(scores)
    return os.getpid()


def finish(worker, address):
    model = worker.model_runner.get_model()
    phases, worker.observations = worker.observations, []
    with torch.inference_mode():
        final = [block_digest(block.self_attn.attn, address) for block in model.model.layers]
    return os.getpid(), phases, final
