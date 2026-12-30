"""Input rules shared by the controller and two isolated CPU environments."""
from __future__ import annotations

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import stat

NAME = "HF/SmolLM2-135M"
FLEET_SCHEMA = "rollout-fleet-v2"
REPO = "HuggingFaceTB/SmolLM2-135M"
REVISION = "93efa2f097d58c2a74874c7e644dbc9b0cee75a2"
PINS = {
    "config.json": (704, "1d556eab73b69c7f11f64c557a2f9c6f440bd4c6b89bb2584a6b498c92603843"),
    "model.safetensors": (269060552, "80521b40281d6ce74e35c9282c22539e75aa0ac8578892b2a59955ef78d55da1"),
}
# Tokenized without special tokens using tokenizer.json from the pinned revision.
PROMPTS = {
    "train": [49, 1165, 2534, 6850, 1971, 260, 10379, 30, 378, 6064, 1251,
              47332, 12363, 37800, 8889, 284, 2396, 990, 971, 6850, 30],
    "cold": [504, 725, 1743, 314, 4421, 327, 260, 808, 3116, 30],
    "warm": [504, 725, 1743, 314, 4421, 327, 260, 1867, 3116, 30],
}
PAGE = 4
HUB = Path(__file__).resolve().parents[2]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    need(len(result) == len(pairs), "duplicate JSON key")
    return result


def finite(text):
    value = float(text)
    need(math.isfinite(value), "non-finite JSON number")
    return value


def read(path, maximum=4 << 20):
    with os.fdopen(os.open(path, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY), "rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= maximum,
             f"expected a bounded regular file for {path.name}")
        raw = f.read(info.st_size + 1)
        need(len(raw) == info.st_size, "input size changed")
    return raw


def parse(raw):
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_float=finite, parse_constant=finite)
    need(type(obj) is dict, "expected a JSON object")
    return obj


def encode(doc):
    return (json.dumps(doc, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write(path, doc):
    with path.open("xb") as f:
        f.write(encode(doc))


def fingerprint(path, maximum=1 << 30):
    h = sha256()
    with os.fdopen(os.open(path, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY), "rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= maximum,
             f"expected bounded regular data for {path.name}")
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
        need(f.tell() == info.st_size, "input changed")
    return dict(bytes=info.st_size, sha256=h.hexdigest())


def directory(path):
    need(path.is_dir() and not path.is_symlink(), "expected a real directory")
    return path.resolve(strict=True)


def check_trainer(raw, version):
    """Verify any producer stamp before serializing a fresh receiver layout."""
    size = int.from_bytes(raw[:8], "little")
    need(1 < size <= 16 << 20 and 8 + size <= len(raw), "invalid Safetensors header")
    metadata = parse(raw[8:8 + size]).get("__metadata__", {})
    need(type(metadata) is dict, "invalid Safetensors metadata")
    if "weight_sync" not in metadata:
        return
    tag = metadata["weight_sync"]
    need(type(tag) is str, "expected a weight_sync metadata string")
    stamp = parse(tag.encode("utf-8"))
    need(stamp.keys() == {"version", "world", "rank"}, "incomplete or unknown weight_sync fields")
    need(type(stamp["version"]) is int and stamp["version"] == version,
         f"weight_sync version does not match approved version {version}")
    need(stamp["rank"] is None, "weight_sync rank must be null on a trainer input")
    # A complete trainer matrix can move from TP3 into a single-rank engine.
    need(type(stamp["world"]) is int and stamp["world"] > 0, "invalid weight_sync producer world")


def checkpoint(path, public):
    """Only config.json and local Safetensors are read. No model-supplied code."""
    path = directory(path)
    files = {"config.json": fingerprint(path / "config.json", 1 << 20)}
    index = path / "model.safetensors.index.json"
    if os.path.lexists(index):
        need(not os.path.lexists(path / "model.safetensors"), "ambiguous checkpoint layout")
        files[index.name] = fingerprint(index, 4 << 20)
        mapping = parse(read(index)).get("weight_map")
        need(type(mapping) is dict and mapping and
             all(type(name) is str and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._-]{0,180}\.safetensors", name)
                 for name in mapping.values()), "invalid or nonlocal shard name")
        shards = sorted(set(mapping.values()))
        need(len(shards) <= 128, "too many shards")
    else:
        shards = ["model.safetensors"]
    for name in shards:
        files[name] = fingerprint(path / name)
    need(sum(f["bytes"] for f in files.values()) <= 1 << 30, "checkpoint exceeds 1 GiB")
    if public:
        need(files == {k: dict(bytes=n, sha256=x) for k, (n, x) in PINS.items()},
             "public checkpoint pin mismatch. Use a separate model ID for your own checkpoint")
    return files


def geometry(path, world):
    """Construct a small whitelist of plain Llama configuration fields."""
    raw = parse(read(path / "config.json", 1 << 20))
    need(raw.get("model_type") == "llama" and raw.get("architectures") == ["LlamaForCausalLM"],
         "expected a full LlamaForCausalLM checkpoint")
    need(raw.get("hidden_act", "silu") == "silu" and not raw.get("attention_bias")
         and not raw.get("mlp_bias") and not raw.get("rope_interleaved") and not raw.get("rope_scaling")
         and not raw.get("auto_map") and not raw.get("quantization_config") and not raw.get("sliding_window")
         and raw.get("partial_rotary_factor", 1) == 1,
         "expected plain, bias-free SiLU Llama with default RoPE")
    fields = ("num_hidden_layers", "hidden_size", "intermediate_size", "num_attention_heads",
              "num_key_value_heads", "max_position_embeddings", "vocab_size")
    config = {k: raw.get(k) for k in fields}
    need(all(type(x) is int and 1 <= x <= 1 << 20 for x in config.values()), "invalid Llama dimensions")
    config["tie_word_embeddings"] = raw.get("tie_word_embeddings", False)
    need(type(config["tie_word_embeddings"]) is bool, "invalid embedding tie")
    rope = raw.get("rope_parameters") or {}
    need(type(rope) is dict and set(rope) <= {"rope_theta", "rope_type"}
         and rope.get("rope_type", "default") == "default", "unsupported RoPE settings")
    config["rope_theta"] = rope.get("rope_theta", raw.get("rope_theta", 10000))
    config["rms_norm_eps"] = raw.get("rms_norm_eps", 1e-6)
    need(all(type(config[k]) in (int, float) and 0 < config[k] <= 1e12 for k in ("rope_theta", "rms_norm_eps")),
         "invalid RoPE base or RMSNorm epsilon")
    depth, width, height, heads, kv, _, vocab = (config[k] for k in fields)
    need(width % (2 * heads) == 0 and width // heads == raw.get("head_dim", width // heads)
         and heads % kv == 0 and height % world == 0 and 1 <= depth <= 64 and world * depth <= 512,
         "incompatible attention dimensions or MLP sharding")
    logical = depth * width * height
    need(16 * logical < (1 << 30) - (4 << 20), "two-release packet exceeds the fleet budget")
    need(4 * width * height // world <= 24 << 20, "one fused rank/layer exceeds the receiver budget")
    need(width * vocab * (1 if config["tie_word_embeddings"] else 2)
         + depth * (3 * width * height + 2 * width * width + 2 * width * width * kv // heads)
         <= (1 << 29), "model exceeds RAM profile")
    return config


def schedule(prompts, geom, versions):
    """Fix the calls, independent of the allocator observations and release manifest."""
    need(prompts.keys() == {"train", "cold", "warm"}, "expected train, cold and warm token lists")
    for k, ids in prompts.items():
        max_len = min(geom["max_position_embeddings"], 128 if k == "train" else 20)
        need(type(ids) is list and 2 <= len(ids) <= max_len and
             all(type(x) is int and 0 <= x < min(2**31, geom["vocab_size"]) for x in ids),
             "invalid prompt length or token ID")
    cold, warm = prompts["cold"], prompts["warm"]
    need(min(len(cold), len(warm)) > PAGE and cold[:PAGE] == warm[:PAGE] and
         (min(len(cold), len(warm)) < 2 * PAGE or cold[PAGE:2 * PAGE] != warm[PAGE:2 * PAGE]),
         "the prompts must share exactly one full initial page")
    # Snapshot complete inputs, including the warm prefix, before serving.
    return [dict(request=101 + 2 * i + j, version=v, adapter=0, past=j * PAGE, total=len(xs), tokens=list(xs))
            for i, v in enumerate(versions) for j, xs in enumerate((cold, warm))]
