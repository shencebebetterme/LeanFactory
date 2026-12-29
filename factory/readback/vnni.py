"""Preserve physical bytes, lane histories and measured outputs. Version is external."""

from copy import deepcopy


def project(doc: dict) -> dict:
    if type(doc["version"]) is not int or doc["version"] != 1:
        raise ValueError("unexpected vnni input format")

    trace = deepcopy(doc)
    del trace["version"]
    return trace


def _quad(lanes: list) -> dict:
    return dict(zip("abcd", lanes, strict=True))


def reconstruct(value: dict) -> dict:
    trace = deepcopy(value)
    seen = trace["seen"]
    # Keep the observed states even when a physical operand is wrong.
    seen["states"] = [dict(even=_quad(even), odd=_quad(odd)) for even, odd in seen["states"]]
    seen["merged"] = _quad(seen["merged"])
    return trace
