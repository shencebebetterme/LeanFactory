"""Lightweight consistency checks for the two directory replay controls."""
from .implementation import NAMES, TRAIN, WALLET, digests, same
from .observed import KINDS, expect, head, movements, projection, read
from .projects import HERE, TOOLCHAIN, read_lock


def display(report):
    cpu, evm = report["training"], report["wallet"]
    expect(report["audit"]["modules"] == 8 and report["audit"]["theorems"] > 0,
           "missing joint proof audit")
    same(report["sha256"], digests(TRAIN, WALLET))
    for k, v in movements(WALLET).items():
        if k == "worlds":
            for name, world in v.items():
                same(evm[k][name], dict(world, logOwners=[0, 1, 1]))
        else:
            same(evm[k], v)
    expect(cpu["packing"]["valid"] and cpu["copyPerCheckpoint"]["valid"]
           and len(cpu["supervised"]) == cpu["packing"]["supervised"] == 7,
           "inconsistent captures")
    expect(cpu["packing"]["tokens"] == 17 and cpu["logitsPerHead"] == 272, "bad projection shape")
    same([p["index"] for p in cpu["supervised"]], [0, 1, 3, 4, 9, 10, 14])
    same([p["target"] for p in cpu["supervised"]], [11, 3, 4, 9, 3, 4, 4])
    losses = {}
    witness = cpu["cases"]["expectedOnOther"]["witness"]
    for name in KINDS:
        checkpoint = cpu["checkpoints"][name]
        losses[name] = checkpoint["loss"]
        mean = sum(point[name] for point in cpu["supervised"]) / len(cpu["supervised"])
        expect(0 <= max(checkpoint["errors"].values()) <= cpu["atol"] == 2e-6 and
               abs(mean - losses[name]) <= cpu["atol"], "loss disagrees with the active tokens")
        w = head(TRAIN / name)
        probe = read(TRAIN / name / "input.json")
        same(cpu["sharedProbe"], list(map(str, projection([probe], w)[0])))
        same(witness["expected" if name == "expected" else "observed"], str(w[witness["row"]][witness["column"]]))
    same(sorted(k for k, v in cpu["cases"].items() if v["accepted"]), sorted(KINDS))
    same(sorted(k for k, v in evm["cases"].items() if v["accepted"]), ["full"])
    worlds = [dict(key=k, **evm["worlds"][k], **evm["cases"][k]) for k in ("full", "short")]
    expect(all(w["confirmed"] and w["call_match"] == 1 for w in worlds), "missing receipt match")
    return dict(tokens=cpu["supervised"], losses=losses, worlds=worlds, units=evm["units"])


def recordings():
    report = read(HERE / "evidence/implementation.json")
    pins = {p.name: p.revision for p in read_lock()}
    same(report["toolchain"], TOOLCHAIN)
    same(report["revisions"], {name: pins[name] for name in NAMES})
    return display(report)
