"""Project a decoded worker recording onto its typed fields, without running the issuer."""
from copy import deepcopy


def _chunks(words, width):
    # A partial packet must fail, even if its final word would be padding.
    stream = iter(words)
    return zip(*[stream] * width, strict=True)


def project(doc: dict) -> dict:
    """Check the fixed envelope, then group wire words into packets and tagged replies."""
    result = deepcopy(doc)
    wire = result.pop("transport")
    for version in (result.pop("version"), wire.pop("version")):
        if type(version) is not int or version != 1:
            raise ValueError("expected worker and transport version 1")
    ranks = wire["ranks"]
    group = wire["group"]
    if (wire.keys() != {"group", "ranks"} or group != list(range(len(ranks)))
            or any(type(i) is not int for i in group)):
        raise ValueError("expected the full ordered rank group")

    width = len(result["features"][0]) + 2
    for rank, rows in zip(ranks, result["workers"], strict=True):
        if rank.keys() != {"rank", "events"}:
            raise ValueError("expected rank and events")
        counts, dispatch, back = rank.pop("events")
        for event in (counts, dispatch, back):
            if (event.pop("op"), event.pop("dtype")) != ("all_to_all", "int64"):
                raise ValueError("expected int64 all_to_all")
        for side in ("input", "output"):
            dispatch[side] = [dict(job=job, row=row, features=xs)
                              for job, row, *xs in _chunks(dispatch[side], width)]
            back[side] = [list(pair) for pair in _chunks(back[side], 2)]
        rank.update(counts=counts, dispatch=dispatch, back=back, rows=rows)
    result["workers"] = ranks
    return result


def reconstruct(value: dict) -> dict:
    """Restore the pair and Option constructors erased by Lean's JSON encoding."""
    record = deepcopy(value)
    for worker in record["workers"]:
        back = worker["back"]
        for side in ("input", "output"):
            back[side] = [(None, job, scalar) for job, scalar in back[side]]
        for row in worker["rows"]:
            row["slots"] = [None if cell is None else ("some", cell) for cell in row["slots"]]
    return record
