"""PEFT mixed CPU records use exact ticks and standard LoRA scaling.

Schema, layer, device, dtype and software versions are capture metadata. Units
set the tick denominator but are not retained separately in the Lean record.
"""

from fractions import Fraction


def project(doc: dict) -> dict:
    units = doc["units"]
    if (doc["schema"] != "lean-lora/mixed-cpu-v1" or type(units) is not int or units <= 0
            or (doc["device"], doc["dtype"], doc["layer"]) != ("cpu", "F32", "torch.nn.Linear")):
        raise ValueError("expected the mixed CPU format with a positive denominator")

    def scaled(x):
        return list(Fraction(x, units).as_integer_ratio())

    def rows(xs):
        return [[scaled(x) for x in row] for row in xs]

    bank = doc["adapters"]
    ids = {e["name"]: i for i, e in enumerate(bank)}
    if len(ids) != len(bank) or "__base__" in ids:
        raise ValueError("ambiguous mixed adapter names")
    result = {"shape": [len(bank), len(doc["inputs"]), len(doc["base"]), len(doc["base"][0])]}
    result["adapters"] = [
        dict(name=e["name"], rank=e["rank"], alpha=[e["alpha"], 1], rule="standard",
             scale=scaled(e["scale"]),
             **{k: rows(e[k]) for k in ("a", "b", "delta", "gather", "hidden", "response")})
        for e in bank
    ]
    for k in ("base", "inputs", "mixed", "isolated", "disabled", "stacked", "merged_weight", "merged"):
        result[k] = rows(doc[k])
    for k in ("bias", "merged_bias"):
        result[k] = [scaled(x) for x in doc[k]]
    for k in ("requested", "dispatched", "active", "merge_order"):
        result[k] = doc[k].copy()
        result[k + "_ids"] = [None if name == "__base__" and k in ("requested", "dispatched")
                              else ids[name] for name in doc[k]]
    return result


def reconstruct(value: dict) -> dict:
    proof = ("@decide",)

    def fin(x):
        return (None, x, proof)

    def route(k):
        return ("@get", [None if x is None else ("some", fin(x)) for x in value[k + "_ids"]])

    def rat(pair):
        return ("@rat", *pair)

    def rows(xs):
        return [[rat(x) for x in row] for row in xs]

    def matrix(xs):
        return ("@mat", rows(xs))

    def vector(xs):
        return ("@vec", [rat(x) for x in xs])

    def entry(e):
        if e["rule"] != "standard":
            raise ValueError("mixed CPU records require standard LoRA scaling")
        factors = dict(a=matrix(e["a"]), b=matrix(e["b"]), alpha=rat(e["alpha"]),
                       rule=("standard", proof))
        return dict(name=e["name"], rank=e["rank"], factors=factors, multiplier=rat(e["scale"]),
                    delta=matrix(e["delta"]), gather=rows(e["gather"]), hidden=rows(e["hidden"]),
                    response=rows(e["response"]))

    return dict(
        base=matrix(value["base"]), bias=vector(value["bias"]),
        bank=("@get", [entry(e) for e in value["adapters"]]), inputs=matrix(value["inputs"]),
        requested=route("requested"), dispatched=route("dispatched"),
        requestNames=("@get", value["requested"]), dispatchNames=("@get", value["dispatched"]),
        mixed=matrix(value["mixed"]), isolated=matrix(value["isolated"]),
        disabled=matrix(value["disabled"]), stacked=matrix(value["stacked"]),
        active=[fin(i) for i in value["active_ids"]], activeNames=value["active"],
        mergeOrder=[fin(i) for i in value["merge_order_ids"]], mergeNames=value["merge_order"],
        mergedWeight=matrix(value["merged_weight"]), mergedBias=vector(value["merged_bias"]),
        merged=matrix(value["merged"]),
    )


def observable(a, b) -> str:
    """The pinned records have distinct routing labels. Avoid equality on functions."""
    if a["activeNames"] != b["activeNames"]:
        return "fun v => v.activeNames"
    if a["mergeNames"] != b["mergeNames"]:
        return "fun v => v.mergeNames"
    if a["requestNames"] != b["requestNames"]:
        return "fun v => List.ofFn v.requestNames"
    if a["dispatchNames"] != b["dispatchNames"]:
        return "fun v => List.ofFn v.dispatchNames"
    raise ValueError("mixed routing labels do not distinguish these records")
