"""Physical Arrow buffers and provenance in an already checked arrow-nested-v1 input.

Format and PyArrow version are outside the record. The source digest is a
separate certificate constant, independent of the trace. Hex buffers
include all bytes, even those outside a slice or hidden by a null.
"""

from copy import deepcopy

EXTRAS = ("NestedReplay.parquetSHA256",)


def extra_values(value: dict) -> list:
    return [value["source"]["sha256"]]


def project(doc: dict) -> dict:
    if doc["format"] != "arrow-nested-v1":
        raise ValueError("unexpected nested input format")

    fields = ("groups", "query", "lists", "mask", "filtered", "selected", "flat", "owners")
    result = {k: deepcopy(doc[k]) for k in fields}
    result["source"] = {"sha256": doc["source"]["sha256"]}
    for key in ("lists", "mask", "filtered", "flat"):
        for view in result[key]:
            layers = (view, view["child"]) if "child" in view else (view,)
            for layer in layers:
                for name in ("valid", "offsets", "fieldValid", "data", "bits"):
                    if layer.get(name) is not None:
                        layer[name] = list(bytes.fromhex(layer[name]))
    return result


def reconstruct(value: dict) -> dict:
    def option(v):
        return None if v is None else ("some", v)

    def buffer(data):
        return dict(data=dict(toList=list(data)))

    def bitmap(data):
        return None if data is None else option(buffer(data))

    def view(v):
        return dict(window=dict(offset=v["offset"], length=v["length"]), present=bitmap(v["valid"]))

    def structs(v):
        return dict(**view(v), fieldOffset=v["fieldOffset"], fieldPresent=bitmap(v["fieldValid"]),
                    data=buffer(v["data"]))

    def chunk(v):
        return dict(**view(v), offsets=buffer(v["offsets"]), child=structs(v["child"]))

    def origin(file, group, row):
        return dict(file=file, group=group, row=row)

    query = value["query"]
    return dict(
        groups=[[option(t) for t in group] for group in value["groups"]],
        query=dict(beforeUs=query["beforeUs"], atUs=query["atUs"]),
        source=[chunk(v) for v in value["lists"]],
        masks=[dict(**view(v), bits=buffer(v["bits"])) for v in value["mask"]],
        filtered=[chunk(v) for v in value["filtered"]],
        selected=[origin(*coords) for coords in value["selected"]],
        flat=[structs(v) for v in value["flat"]],
        owners=[(None, origin(f, g, r), k) for f, g, r, k in value["owners"]],
    )
