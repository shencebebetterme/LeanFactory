"""Local CPU model assembly shared by the independent PyTorch environments."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from safetensors.torch import load
import torch
import transformers
from transformers import LlamaConfig, LlamaForCausalLM

from common import check_trainer, need, parse, read


def model_for(job, role="base"):
    source = job[role]
    path = Path(source["directory"])
    files = source["files"]

    def checked(filename):
        info = files[filename]
        raw = read(path / filename, info["bytes"])
        need(sha256(raw).hexdigest() == info["sha256"], "checkpoint bytes changed between stages")
        return raw

    checked("config.json")
    index = "model.safetensors.index.json"
    mapping = parse(checked(index))["weight_map"] if index in files else None
    params = {}
    for key in files:
        if not key.endswith(".safetensors"):
            continue
        raw = checked(key)
        check_trainer(raw, job["versions"][0 if role == "base" else 1])
        tensors = load(raw)
        del raw
        need(tensors and not params.keys() & tensors.keys(), "duplicate or empty shard")
        if mapping:
            need(all(mapping[n] == key for n in tensors), "tensor index mismatch")
        params.update(tensors)
    need(mapping is None or params.keys() == mapping.keys(), "incomplete tensor index")
    need(all(x.dtype == torch.bfloat16 and bool(torch.isfinite(x).all()) for x in params.values()),
         "expected a finite, entirely BF16 state dictionary")
    options = job["geometry"].copy()
    theta = options.pop("rope_theta")
    if transformers.__version__.startswith("5."):
        options["rope_parameters"] = dict(rope_type="default", rope_theta=float(theta))
    else:
        options["rope_theta"] = float(theta)
    config = LlamaConfig(**options, bos_token_id=0, eos_token_id=0, attn_implementation="eager")
    if config.tie_word_embeddings:
        word = params["model.embed_tokens.weight"]
        lm = params.setdefault("lm_head.weight", word)
        need(torch.equal(word.view(torch.uint8), lm.view(torch.uint8)), "inconsistent embedding tie")
    prior = torch.get_default_dtype()
    try:
        torch.set_default_dtype(torch.bfloat16)
        model = LlamaForCausalLM(config)
    finally:
        torch.set_default_dtype(prior)
    model.load_state_dict(params, strict=True)
    model.tie_weights()
    model.requires_grad_(False).eval()
    need(all(p.dtype == torch.bfloat16 for p in model.parameters()), "parameter dtype mismatch")
    if config.tie_word_embeddings:
        need(model.model.embed_tokens.weight.data_ptr() == model.lm_head.weight.data_ptr(), "tied LM head lost")
    return model


def parts(model):
    return {i: (block.mlp.gate_proj.weight, block.mlp.up_proj.weight)
            for i, block in enumerate(model.model.layers)}


def bytes_of(t):
    return t.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes()
