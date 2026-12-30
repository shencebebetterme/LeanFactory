"""Approve the expected model and both versions independently of any runtime measurement."""
from itertools import zip_longest

from factory.acceptance.protocol import atom, digest, label, natural, require

SCHEMA = "rollout-replicas-v1"
MAX_PROFILES = 8
OWNER = {"native": {"scheduler/vllm.json"}, "serving": {"fleet.json", "vllm.json"}}
MARKERS = {"scheduler/vllm.json", "fleet.json", "vllm.json", "release.json", "replicas.json"}


def roles(name):
    return OWNER["native" if name == "native" else "serving"]


def check_names(names):
    require(type(names) is list and 2 <= len(names) <= MAX_PROFILES and names[0] == "native" and
            len({label(n).casefold() for n in names}) == len(names), "require native and 1..7 distinct TP captures")


def order(obj):
    require(type(obj) is dict and obj.keys() == {"schema", "model", "versions", "layers", "profiles", "orders"}
            and obj["schema"] == SCHEMA, "expected " + SCHEMA)
    atom(obj["model"])
    versions, profiles, approvals = obj["versions"], obj["profiles"], obj["orders"]
    require(type(versions) is list and len(versions) == 2 and natural(versions[0]) < natural(versions[1]),
            "supply two increasing release versions")
    require(natural(obj["layers"], minimum=1) <= 32, "expected at most 32 layers")
    check_names(profiles)
    require(type(approvals) is dict and set(profiles) == approvals.keys(), "incomplete backend orders")
    for name in profiles:
        files = approvals[name]
        require(type(files) is dict and files.keys() == roles(name), "unexpected order files for " + name)
        for pin in files.values():
            digest(pin)
    return obj


def pins(name, files):
    required = roles(name)
    require(MARKERS.intersection(files) == required and all(files[f].get("bytes") for f in required),
            "require a completed engine profile for native and a combined serving profile for each TP backend")
    return {f: files[f]["sha256"] for f in required}


def missing_key(spec, report):
    expected = [dict(model=spec["model"], layer=i, version=v) for v in spec["versions"]
                for i in range(spec["layers"])]
    require([c["id"] for c in report["cases"]] == spec["profiles"], "wrong backend list")
    for i, row in enumerate(report["cases"]):
        if row["status"] != "accepted":
            continue
        rows = [{k: f[k] for k in ("model", "layer", "version")} for f in row["identities"]]
        for pos, (wanted, actual) in enumerate(zip_longest(expected, rows)):
            if wanted != actual:
                return dict(kind="coverage", backend=i, profile=row["id"], index=pos, expected=wanted, observed=actual)
    return None
