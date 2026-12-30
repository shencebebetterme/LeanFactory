"""Decode the ROS 2 CDR payloads and reconstruct the transform edges for each delivery order."""
from collections import Counter
import struct

from .common import Record, require, same


def _vec(xyz):
    return [xyz[k] for k in ("x", "y", "z")]


def _decode(raw, packet):
    data = bytes.fromhex(raw["cdr"])
    require(data == b"".join(w.to_bytes(4, "little") for w in packet["cdr"]), "ROSBag wire words")
    require(data[:4] == bytes([0, 1, 0, 0]), "ROSBag CDR encapsulation")
    payload = data[4:]
    offset = 0

    def read(fmt):
        nonlocal offset
        result = struct.unpack_from("<" + fmt, payload, offset)
        offset += struct.calcsize("<" + fmt)
        return result

    def frame():
        size, = read("I")
        name, = read(f"{size}s")
        require(size > 1 and name[-1] == 0, "ROSBag CDR string")
        return name[:-1].decode("ascii")

    point = packet["kind"] == "point"
    if not point:
        require(read("I") == (1,), "ROSBag TF batch")
    sec, nsec = read("iI")
    require(0 <= nsec < 10**9 and sec * 10**9 + nsec == packet["stamp"], "ROSBag header time")
    if not point:
        require(frame() == "map", "ROSBag transform parent")
    sensor = frame()
    require(sensor == raw["sensor"] and list(sensor.encode()) == packet["sensor"], "ROSBag sensor")
    pad = (-offset) % 8
    require(read(f"{pad}s")[0] == bytes(pad), "ROSBag CDR padding")
    xyz = read("3d")
    require(all(v.is_integer() for v in xyz) and list(xyz) == raw["xyz"] == _vec(packet["xyz"]),
            "ROSBag CDR coordinates")
    signs = None
    if not point:
        quat = read("4d")
        require((packet["kind"], quat) in (("shift", (0, 0, 0, 1)), ("half", (0, 0, 1, 0))),
                "ROSBag quaternion")
        signs = [1 - 2 * int(quat[2])**2] * 2 + [1]
    require(offset == len(payload), "ROSBag trailing bytes")
    return dict(sensor=sensor, row=packet["row"], stamp=packet["stamp"], xyz=list(map(int, xyz)), signs=signs)


def _history(raw, rows):
    events = [_decode(a, b) for a, b in zip(raw, rows, strict=True)]
    outputs = []
    for i, event in enumerate(events):
        if event["signs"] is not None:
            continue
        prior = [p for p in events[:i] if p["sensor"] == event["sensor"] and p["signs"] is not None]
        require(prior and prior[-1]["stamp"] <= event["stamp"], "ROSBag missing or future pose")
        pose = prior[-1]
        world = [d + s*x for d, s, x in zip(pose["xyz"], pose["signs"], event["xyz"], strict=True)]
        outputs.append(dict(point=event["row"], calibration=pose["row"], xyz=world))
    return outputs


def _observe(record):
    source, replay = record.view["source"], record.view["replay"]
    orig = _history(record.raw["source"], source)
    live = _history(record.raw["replay"], replay)
    require(len({r["row"] for r in source}) == len(source) and
            same(source, sorted(replay, key=lambda r: (r["received"], r["row"]))),
            "ROSBag source order or packet multiset")
    require([r["received"] for r in source] == [r["received"] for r in replay], "ROSBag receive times")
    require([r["point"] for r in live] == [r["point"] for r in record.view["readings"]],
            "ROSBag consumer order")
    for computed, observed in zip(live, record.view["readings"], strict=True):
        require(computed["calibration"] == observed["calibration"], "ROSBag consumer parent")
        require(computed["xyz"] == _vec(observed["xyz"]), "ROSBag world coordinates")
    expected = {r["point"]: r for r in orig}
    conflicts, changes = [], []
    for r in live:
        src = expected[r["point"]]
        if r["xyz"] != src["xyz"]:
            changes.append(dict(point=r["point"], expected=src["xyz"], observed=r["xyz"]))
        if r["calibration"] != src["calibration"]:
            conflicts.append(dict(point=r["point"], source=src["calibration"],
                                  replay=r["calibration"], xyz=r["xyz"]))
    require(record.status == int(bool(conflicts)), "ROSBag causal verdict")
    times = Counter(p["received"] for p in replay)
    tied = [p["row"] for p in replay if times[p["received"]] > 1]
    return dict(messages=len(source), cdrBytes=sum(4 * len(p["cdr"]) for p in source),
                tiedRows=tied, equalPositions=len(live) - len(changes),
                positionChanges=changes, conflicts=conflicts)


def _probe(hidden, drift):
    # The last 24 CDR bytes of PointStamped are three binary64 coordinates.
    # Check the rest of each stream byte for byte, including the delivery order.
    for key in ("source", "replay"):
        changed = []
        for a, b in zip(hidden.view[key], drift.view[key], strict=True):
            if same(a, b):
                continue
            require(a["kind"] == "point" and same(dict(a, xyz=b["xyz"], cdr=b["cdr"]), b)
                    and a["cdr"][:-6] == b["cdr"][:-6] and a["cdr"][-4:] == b["cdr"][-4:],
                    "ROSBag probe changed another field")
            changed.append([a["row"], _vec(a["xyz"]), _vec(b["xyz"])])
        require(changed == [[6, [2, 3, 1], [3, 3, 1]]], "ROSBag probe input")


def evaluate(records: list[Record]) -> dict:
    require([r.status for r in records] == [0, 0, 1, 1], "ROSBag four replay statuses")
    rows = [_observe(r) for r in records]
    first, second, third, fourth = records
    require(same(first.view["source"], second.view["source"]) and
            same(first.view["source"], third.view["source"]), "ROSBag common source")
    _probe(third, fourth)
    require([r["tiedRows"] for r in rows] == [[5, 6, 7], [5, 7, 6], [6, 7, 5], [6, 7, 5]],
            "ROSBag index tie orders")
    for row in rows[2:]:
        require([[c["point"], c["source"], c["replay"]] for c in row["conflicts"]] == [[6, 5, 1]],
                "ROSBag stale transform edge")
    require(all(not r["positionChanges"] for r in rows[:3]) and
            rows[2]["conflicts"][0]["xyz"] == [12, 3, 1], "ROSBag silent point readings")
    require([r["equalPositions"] for r in rows] == [5, 5, 5, 4], "ROSBag point coverage")
    require(rows[3]["positionChanges"] == [dict(point=6, expected=[11, 3, 1], observed=[13, 3, 1])],
            "ROSBag visible point drift")
    change = rows[3]["positionChanges"][0]
    return dict(replays=rows, sameSourceFirstThree=True, probeExpectedX=change["expected"][0],
                probeObservedX=change["observed"][0])
