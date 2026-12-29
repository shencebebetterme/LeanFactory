"""The schema tag selects the CPU lifetime format. Each session is a typed trace."""

from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["schema"] != "dlpack.cpu.lifetime.v1":
        raise ValueError("unexpected DLPack lifetime schema")
    return {"sessions": deepcopy(doc["sessions"])}


def _handle(pair):
    number, storage = pair
    return dict(id=number, storage=storage)


def _event(row):
    match row:
        case ["adopt", bool() as same]:
            return ("adopt", same)
        case ["refused"] | ["release"]:
            return (row[0],)
        case ["alias" | "copy", src, dst]:
            return (row[0], _handle(src), _handle(dst))
        case ["read", handle, words]:
            return ("read", _handle(handle), words.copy())
        case ["drop", handle]:
            return ("drop", _handle(handle))
        case ["destroy", "dltensor_versioned" | "used_dltensor_versioned"]:
            return ("destroy", row[1] == "used_dltensor_versioned")
        case _:
            raise ValueError("unexpected DLPack lifetime event")


def reconstruct(value: dict) -> list:
    return [dict(dtype=(s["dtype"],), words=s["words"].copy(),
                 events=[_event(row) for row in s["events"]]) for s in value["sessions"]]
