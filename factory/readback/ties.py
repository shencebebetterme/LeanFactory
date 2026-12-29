"""Read complete checkpoint bytes and both tied-weight runs from a verified envelope."""
from copy import deepcopy


def _run(run):
    for key, field in (("embedding.weight", "base"), ("lm_head.weight", "head")):
        view = run.pop(key)
        view["rows"], view["cols"] = view.pop("shape")
        view["strideRow"], view["strideCol"] = view.pop("stride")
        run[field] = view
    return run


def project(doc: dict) -> dict:
    """Runtime versions are provenance. Strict loading and fixed SGD are preconditions."""
    optimizer = doc["optimizer"]
    if (doc["schema"] != "lean-safetensors/tied-step-v1" or doc["strict"] is not True
            or doc["missing"] != [] or doc["unexpected"] != []
            or optimizer["name"] != "SGD" or optimizer["learning_rate"] != "1/8"
            or optimizer["weight_decay"] != "1/16"
            or type(optimizer["momentum"]) is not int or optimizer["momentum"] != 0
            or optimizer["foreach"] is not False or optimizer["fused"] is not False):
        raise ValueError("expected a strict load and the tied-step SGD profile")
    return dict(checkpoint=list(bytes.fromhex(doc["checkpoint"])), probe=deepcopy(doc["probe"]),
                source=_run(deepcopy(doc["source"])), loaded=_run(deepcopy(doc["loaded"])))


def reconstruct(value: dict) -> dict:
    """The exported fields match the structure names, including integer F32 bit patterns."""
    return deepcopy(value)
