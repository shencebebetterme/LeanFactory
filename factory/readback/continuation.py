"""Project the wire record to the optimizer and continuation fields held by Lean."""

from copy import deepcopy


def project(doc: dict) -> dict:
    result = deepcopy(doc)
    optimizer = result["optimizer"]
    # The two profile selectors belong to the input format, outside the typed record.
    if result.pop("profile") != "cpu-dropout-steplr-v1" or optimizer.pop("profile") != "adamw-f32-v1":
        raise ValueError("unexpected continuation or optimizer profile")
    for p in optimizer["saved"] + optimizer["loaded"]:
        p["info"]["name"] = list(map(ord, p["info"]["name"]))
    for p in optimizer["loaded"]:
        p["origin"] = list(map(ord, p["origin"]))

    encoded = result.pop("rng_base")
    base = bytes.fromhex(encoded)
    if len(base) != 5056 or encoded != base.hex() or result["saved"]["rng"] != []:
        raise ValueError("expected a canonical full CPU generator at the checkpoint")

    def generator(patch):
        # Every patch is relative to the saved bytes, including outgoing draws.
        state = bytearray(base)
        previous = -1
        for i, value in patch:
            if type(i) is not int or type(value) is not int or not previous < i < len(base) or value == base[i]:
                raise ValueError("noncanonical CPU generator patch")
            state[i] = value
            previous = i
        return [int.from_bytes(state[i:i + 64], "little") for i in range(0, len(state), 64)]

    for name in ("saved", "restored"):
        result[name]["rng"] = generator(result[name]["rng"])
    for f in result["reference"] + result["resumed"]:
        f["rng_in"] = generator(f["rng_in"])
        f["rng"] = generator(f["rng"])
    return result


def reconstruct(value: dict) -> dict:
    """Map the projection to named Lean record fields without sharing mutable input."""
    def cells(rows):
        return [dict(weight=w, first=m, second=v) for w, m, v in rows]

    def generator(words):
        first, *tail = words
        return dict(first=first, tail=tail)

    result = deepcopy(value)
    for p in result["optimizer"]["saved"]:
        p["cells"] = cells(p["cells"])
    for p in result["optimizer"]["loaded"]:
        for shard in p["shards"]:
            shard["cells"] = cells(shard["cells"])
    for name in ("saved", "restored"):
        state = result[name]
        state["rng"] = generator(state["rng"])
    for f in result["reference"] + result["resumed"]:
        f["cells"] = cells(f["cells"])
        f["nextRates"] = f.pop("next_rates")
        f["rngIn"] = generator(f.pop("rng_in"))
        f["rng"] = generator(f["rng"])
    return result
