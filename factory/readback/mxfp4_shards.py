"""Extract the selected tensor bytes and exact probe ticks from verified shard requests."""
import base64
from copy import deepcopy
from math import prod

from ..projects import parse_json


def _file(encoded):
    data = base64.b64decode(encoded, validate=True)
    start = 8 + int.from_bytes(data[:8], "little")
    if len(data) < 8 or start > len(data):
        raise ValueError("truncated tensor envelope")
    return parse_json(data[8:start].decode("utf-8"), "tensor header"), data[start:]


def _bytes(file, name, dtype, shape):
    header, payload = file
    spec = header[name]
    lo, hi = spec["data_offsets"]
    size = prod(shape) * {"BF16": 2, "U8": 1}[dtype]
    if (any(type(n) is not int or n < 0 for n in [*shape, *spec["shape"], lo, hi])
            or spec["dtype"] != dtype or spec["shape"] != shape
            or not 0 <= lo <= hi <= len(payload) or hi - lo != size):
        raise ValueError(f"unexpected tensor descriptor for {name}")
    return list(payload[lo:hi])


def _source(file, layer):
    original = f"block.{layer}.mlp."
    hf = f"model.layers.{layer}.mlp.experts.gate_up_proj_"
    families = [(original + "mlp1_weight.blocks", original + "mlp1_weight.scales", original + "mlp1_bias"),
                (hf + "blocks", hf + "scales", hf + "bias")]
    header, _ = file
    (blocks, scales, bias), = [names for names in families if set(names) <= header.keys()]
    experts, rows, groups = header[scales]["shape"]
    if rows % 2:
        raise ValueError("expected pairs of interleaved rows")
    shape = dict(experts=experts, width=rows // 2, groups=groups)
    fields = dict(blocks=_bytes(file, blocks, "U8", [experts, rows, groups, 16]),
                  scales=_bytes(file, scales, "U8", [experts, rows, groups]),
                  bias=_bytes(file, bias, "BF16", [experts, rows]))
    return shape, fields


def _shard(file, shape):
    experts, rows = shape["experts"], 2 * shape["width"]
    width = file[0]["weight"]["shape"][1]
    return dict(width=width, weights=_bytes(file, "weight", "BF16", [experts, width, rows]),
                bias=_bytes(file, "bias", "BF16", [experts, rows]))


def project(doc: dict) -> dict:
    """Layer selects the source keys. Notice, container metadata and unrelated tensors are external."""
    if doc["format"] != "mxfp4-bf16-shards-v1":
        raise ValueError("expected the MXFP4 shard profile")
    shape, source = _source(_file(doc["source"]), doc["layer"])
    shards = [_shard(_file(data), shape) for data in doc["shards"]]
    probes = {}
    for key, values in doc["probes"].items():
        kind, mode = key.split("_")
        name = kind + mode.title()
        if kind == "partial":
            probes[name] = [list(map(int, row)) for row in values]
        else:
            probes[name] = list(map(int, values))
    return dict(shape=shape, source=source, shards=shards, lane=doc["lane"], probes=probes)


def reconstruct(value: dict) -> dict:
    """Pack each complete little-endian field as a Lean natural without decimal conversion."""
    trace = deepcopy(value)
    for field in [trace["source"], *trace["shards"]]:
        for key, data in field.items():
            if key != "width":
                field[key] = int.from_bytes(data, "little")
    return trace
