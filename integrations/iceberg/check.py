"""Exercise the offline gate, optional fresh captures and the hub's evidence protocol."""

import argparse
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import Requirement, observe
from factory.acceptance.trees import inventory
from factory.projects import Failure
from . import approval
from .demo import EXITS, HERE, build
from .formats import canonical, decode, digest, read, require, rows_digest, write
from .pack import package
from .run import freeze

HUB = HERE.parents[1]


def load(path):
    return decode(read(path))


def edit(path, mutate):
    obj = load(path)
    mutate(obj)
    path.write_bytes(canonical(obj) + b"\n")


def command(where, args, expected):
    run = subprocess.run([sys.executable, "-EBS", *args], cwd=where,
                         capture_output=True, timeout=240)
    require(run.returncode == expected, f"{args[:2]} returned {run.returncode}, "
            f"expected {expected}. {(run.stderr or run.stdout)[-1500:]!r}")
    return run


def verify(root, folder, out, status, signal=None):
    run = command(HUB, ["-m", "integrations.iceberg.run", "--root", root,
                        "--input", folder, "--out", out], status)
    if status == 2:
        require(run.stderr and not out.exists(), "invalid batch published evidence")
        require(signal is None or signal in run.stderr, "wrong input rejection")
        return None
    result = load(out / "result.json")
    req = Requirement("reader", "iceberg", digest(canonical(inventory(folder))))
    actual = observe(req, result, status, inventory(out))
    require(bool(actual.facts) == (status == 0), "unusable or unexpected release facts")
    details = result["details"]
    proof = read(out / details["batchProof"])
    audit = details["batchAudit"]
    require(audit["leanchecker"] and audit["theorems"] >= 15
            and details["readerStatus"] == result["status"]
            and details["batchProof"] in result["proofs"]
            and {0: b"theorem everyReader ", 1: b"theorem mismatch ", 3: b"theorem missingReader "}[status] in proof,
            "missing audited reader decision")
    for name, pin in audit["sha256"].items():
        require(digest(read(out / "proofs/batch" / name)) == pin, "wrong reader module")
    for case in result["details"]["checks"]:
        proof = read(out / case["proof"])
        require(digest(proof) == case["proofSHA256"], "wrong certificate hash")
        for i, label in enumerate(["snapshot", "baseline", "candidate"]):
            file = folder / case["id"] / f"{label}.json"
            if file.exists():
                key = f"-- input-{i}-sha256 {sha256(read(file)).hexdigest()}".encode()
                require(key in proof.splitlines(), "proof did not bind its exact data")
        if case["decision"] == "ready":
            require(b"theorem agree1 " in proof, "missing proof of multiset agreement")
        elif case["decision"] == "regression":
            require(b"theorem refuted1 " in proof, "missing candidate refutation")
    return result


def changed_decisions(root, inputs, fresh, report, work):
    """Hold the row proofs fixed and challenge the joins inside the kernel."""
    checks, _ = freeze(inputs, work / "copy")
    manifest = read(work / "copy/batch.json")
    review = work / "relinked"
    (review / "proofs").mkdir(parents=True)
    for check in checks:
        name = check.name + ".lean"
        shutil.copyfile(fresh / "proofs" / name, review / "proofs" / name)

    def reject(tasks, observations, state):
        doc = deepcopy(report)
        doc["details"]["manifestSHA256"] = digest(tasks)
        doc["status"] = state
        try:
            approval.verify(root / "lean-iceberg", review, tasks, observations, doc)
        except Failure as exc:
            require(re.search(r"Decision\.lean:\d+:\d+: error\b", str(exc)), "unexpected proof failure")
        else:
            raise AssertionError("kernel accepted a changed plan, measurement or decision")
        require(not (review / "proofs/batch").exists(), "published incomplete batch proof")

    changed = decode(manifest)
    changed["checks"].reverse()
    reject(canonical(changed), checks, "accepted")
    first, *rest = checks
    swapped = dict(first.candidate, version="other")
    reject(manifest, [replace(first, candidate=swapped), *rest], "accepted")
    reject(manifest, [replace(first, candidate=None), *rest], "accepted")
    reject(manifest, checks, "pending")


def semantics(root, data, work, catalog):
    inputs = data / "sample"
    observed = verify(root, inputs, work / "accepted", 0)
    changed_decisions(root, inputs, work / "accepted", observed, work)
    cases = observed["details"]["checks"]
    require([c["expectedRows"] for c in cases] == [9, 3], "wrong expected query counts")
    orders, settlements = [load(inputs / name / "candidate.json") for name in ("orders", "settlements")]
    require(orders["rows"].count(["tea", 5, True]) == 3 and orders["rows"].count([None, 7, True]) == 2
            and orders["rows"].count(["茶", 12, True]) == 2, "changed retail observations")
    require(settlements["rows"] == [[9007199254740993, "2025-05-25", "1234567890123456.70"],
                                    [9007199254740995, "2025-05-25", "1234567890123456.70"],
                                    [9007199254740999, "2025-05-26", "1234567890123456.70"]],
            "wrong exact settlement values")
    facts = observed["snapshots"]
    require(len(facts) == 2 and {f["rowsSHA256"] for f in facts} ==
            {sha256(canonical(sorted(r["rows"], key=canonical))).hexdigest() for r in (orders, settlements)},
            "wrong order-independent digest")
    moved = work / "moved input"
    shutil.copytree(inputs, moved)
    verify(root, moved, work / "replayed", 0)
    require(inventory(work / "accepted") == inventory(work / "replayed"), "outputs depend on input location")
    repo = root / "lean-iceberg"
    results = {}
    for scenario, code in EXITS.items():
        if scenario == "accepted":
            continue
        source, output = work / f"case-{scenario}", work / scenario
        build(data, scenario, source, catalog)
        results[scenario] = verify(root, source, output, code)
    require(results["cross"]["snapshots"] == facts, "engine name or row order changed business facts")
    regression = results["regression"]["details"]["checks"][0]
    witness = regression["candidate"]["witness"]
    require(witness["row"] == ["tea", 5, True] and witness["expected"] == 3 and witness["observed"] == 4
            and witness["maskedLocations"] == [{"path": "data/region-west/orders-2.parquet", "position": 2}],
            "unexpected deleted-row diagnosis")
    delta = load(work / "regression" / regression["changes"]["file"])
    require(delta["changes"] == [dict(row=["tea", 5, True], baseline=3, candidate=4)], "unexpected row diff")
    require(results["repair"]["details"]["checks"][0]["decision"] == "baseline-failed",
            "a bad reference must not be silently promoted")
    pending = results["pending"]["details"]["checks"][0]
    require(pending["candidate"]["reason"] == "vectorized-boolean-rle" and
            pending["candidate"]["accepted"] is None and pending["changes"] is None,
            "unavailable reader treated as a row result")

    eq = results["equality"]["details"]["checks"][0]
    require(eq["expectedRows"] == 18 and eq["binding"] == load(catalog / "catalog.json")["binding"]
            and b"theorem physicalCount1 " in read(work / "equality" / eq["proof"]),
            "missing physical-origin multiplicity proof")
    missing = results["equality-regression"]["details"]["checks"][0]
    witness = missing["candidate"]["witness"]
    require(missing["candidate"]["observedRows"] == 12 and missing["changes"]["removed"] == 6
            and witness["row"] == ["east", 100] and witness["expected"] == 2 and witness["observed"] == 0
            and witness["survivingLocations"] == [dict(path="data/b-east.parquet", position=p) for p in (0, 1)]
            and b"theorem survivingSound1 " in read(work / "equality-regression" / missing["proof"]),
            "wrong diagnosis of missing surviving rows")
    pending = results["equality-pending"]["details"]["checks"][0]
    require(pending["candidate"]["reason"] == "equality-deletes-unsupported" and pending["changes"] is None,
            "unsupported equality-delete read treated as a row result")
    downgrade = work / "downgrade"
    shutil.copytree(work / "case-equality", downgrade)
    edit(downgrade / "returns/snapshot.json", lambda obj: obj.update(format="iceberg-snapshot-v1"))
    verify(root, downgrade, work / "downgrade-out", 2, b"unexpected equality delete inventory")

    # The rejected stale observation is independently correct on its own snapshot.
    latest = data / "recordings"
    verified = command(repo, ["scripts/accept.py", latest / "latest-snapshot.json",
                              latest / "settlements-latest.json"], 0)
    require(decode(verified.stdout)["expectedRows"] == 6, "expected two real settlement commits")
    for name, directory, code in (("accepted", inputs, 0), ("regression", work / "case-regression", 1)):
        args = ["scripts/accept.py", *(directory / "orders" / f"{k}.json"
                                      for k in ("snapshot", "baseline", "candidate")), "--verify"]
        command(repo, args + [work / name / "proofs/orders.lean"], code)
        other = "regression" if code == 0 else "accepted"
        command(repo, args + [work / other / "proofs/orders.lean"], 2)


def negative_controls(root, data, work):
    sample = data / "sample"
    orders = sample / "orders"
    snap, before, after = (orders / f"{key}.json" for key in ("snapshot", "baseline", "candidate"))
    legacy = data / "recordings/orders-legacy.json"
    # Changing only row order must preserve the answer but change the bound proof.
    permuted = work / "permuted"
    command(HUB, ["-m", "integrations.iceberg.pack", "--out", permuted,
                  "--case", "orders", snap, before, after], 0)
    edit(permuted / "orders/candidate.json", lambda d: d["rows"].reverse())
    same = verify(root, permuted, work / "permuted-result", 0)
    require(same["snapshots"][0] in load(work / "accepted/result.json")["snapshots"]
            and read(work / "permuted-result/proofs/orders.lean") != read(work / "accepted/proofs/orders.lean"),
            "row order should affect proof binding but preserve the published multiset")
    # Two readers can agree and both be wrong. Distinguish this from a regression.
    paired = work / "paired"
    package(paired, [("common", snap, legacy, legacy)], [("missing", snap, before, "external", "v1")])
    mixed = verify(root, paired, work / "mixed", 1)["details"]["checks"]
    require([c["decision"] for c in mixed] == ["shared-failure", "await-candidate"]
            and mixed[0]["changes"]["distinctRows"] == 0, "unresolved cases masked a shared error")

    # Preserve row count and every unit amount while changing one boolean.
    changed = work / "changed"
    package(changed, [("orders", snap, before, after), ("empty", snap, before, after)])
    edit(changed / "orders/candidate.json", lambda d: d["rows"][0].__setitem__(2, True))
    edit(changed / "empty/candidate.json", lambda d: d.update(rows=[]))
    altered, empty = verify(root, changed, work / "counterexamples", 1)["details"]["checks"]
    require(altered["changes"]["added"] == altered["changes"]["removed"] == 1,
            "same-count substitution missed")
    require(empty["candidate"]["observedRows"] == 0 and empty["decision"] == "regression",
            "an actual empty result is not pending")

    # Two internally consistent records for a single logical key must agree.
    # This simulates a dishonest exporter altering both the inventory and the results.
    other = work / "other"
    other.mkdir()
    frozen = load(snap)
    frozen["inventory"]["files"][2]["rows"][3][2] = "mango"
    frozen["binding"]["inventorySha256"] = digest(canonical(frozen["inventory"]))
    write(other / "snapshot.json", frozen)
    for role in ("baseline", "candidate"):
        obj = load(orders / f"{role}.json")
        obj["binding"] = frozen["binding"]
        obj["rows"][obj["rows"].index(["tea", 5, True])][0] = "mango"
        write(other / f"{role}.json", obj)
    package(work / "collision", [("original", snap, before, after),
            ("other", other / "snapshot.json", other / "baseline.json", other / "candidate.json")])
    verify(root, work / "collision", work / "collision-result", 2, b"contradictory verified references")

    # Files are data only, even when package-shaped names appear.
    for i, (path, change) in enumerate([
        ("batch.json", lambda d: d["checks"][0].update(id="../escape")),
        ("batch.json", lambda d: d["checks"][0]["baseline"].update(engine="another")),
        ("batch.json", lambda d: d["checks"].append(d["checks"][0])),
        ("orders/candidate.json", lambda d: d["binding"].update(snapshotId=303)),
        ("orders/candidate.json", lambda d: d["columns"].reverse()),
        ("orders/snapshot.json", lambda d: d["query"].update(sql="select 1")),
        ("orders/snapshot.json", lambda d: d["inventory"]["files"][0]["rows"].clear()),
        ("orders/baseline.json", lambda d: d["rows"][0].__setitem__(2, 0)),
    ]):
        source = work / f"invalid-{i}"
        shutil.copytree(sample, source)
        edit(source / path, change)
        verify(root, source, work / f"invalid-out-{i}", 2)
    for i, raw in enumerate((b'{"format":1,' + read(sample / "batch.json")[1:], b'{"x":NaN}', b'{"x":1.0}')):
        source = work / f"broken-{i}"
        shutil.copytree(sample, source)
        (source / "batch.json").write_bytes(raw)
        verify(root, source, work / f"broken-out-{i}", 2)
    source = work / "unexpected"
    shutil.copytree(sample, source)
    (source / "extension.py").write_text("raise RuntimeError('unexpected import')\n")
    verify(root, source, work / "extension-out", 2)
    linked = work / "linked"
    linked.symlink_to(sample, target_is_directory=True)
    verify(root, linked, work / "link-out", 2)
    command(HUB, ["-m", "integrations.iceberg.pack", "--out", work / "unsafe",
                  "--case", "../outside", snap, before, after], 2)
    require(not (work / "unsafe").exists() and not (work / "outside").exists(), "path escaped the packer")
    source = work / "linked-file"
    shutil.copytree(sample, source)
    target = source / "orders/candidate.json"
    target.unlink()
    target.symlink_to(after)
    verify(root, source, work / "linked-file-out", 2)

    existing = work / "accepted"
    saved = inventory(existing)
    command(HUB, ["-m", "integrations.iceberg.run", "--root", root, "--input", sample, "--out", existing], 2)
    require(saved == inventory(existing), "existing evidence changed")
    require(rows_digest([[True]]) != rows_digest([[1]]) and rows_digest([[1]]) != rows_digest([[1], [1]]),
            "scalar type or multiplicity lost")


def compare_capture(candidate):
    def signals(root):
        observed = {}
        for folder in ("sample", "recordings"):
            for path in sorted((root / folder).rglob("*.json")):
                if path.name == "batch.json":
                    continue
                obj = load(path)
                if "inventory" in obj:
                    inv = obj["inventory"]
                    observation = dict(columns=inv["columns"], projected=obj["query"]["columns"],
                                       predicates=obj["query"]["predicates"], partitionBy=inv["partitionBy"],
                                       sequence=inv["sequence"], files=len(inv["files"]),
                                       rows=rows_digest(row for f in inv["files"] for row in f["rows"]),
                                       deleteTargets=[f["targets"] for f in inv["deletes"]])
                else:
                    observation = dict(engine=obj["engine"], version=obj["version"],
                                       reason=obj.get("reason"), columns=obj.get("columns"),
                                       digest=rows_digest(obj["rows"]) if "rows" in obj else None)
                observed[path.relative_to(root).as_posix()] = observation
        return observed
    require(signals(HERE) == signals(candidate), "fresh recordings changed logical evidence")


def compare_catalog(candidate):
    def signals(folder):
        out = {}
        for name in ("measurement", "snapshot", "catalog", "duckdb", "spark", "duckdb-legacy", "pyiceberg"):
            obj = load(folder / (name + ".json"))
            obj.pop("binding", None)
            if "inventory" in obj:
                obj["inventory"].pop("artifacts")
            if "rows" in obj:
                obj["rowsSHA256"] = rows_digest(obj.pop("rows"))
            out[name] = obj
        return canonical(out)
    require(signals(candidate) == signals(HERE / "catalog_cases"), "catalog evidence changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--recaptured", type=Path)
    parser.add_argument("--catalog-cases", type=Path, help="catalog_live output's catalog_cases folder")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    command(HUB, ["-m", "integrations.iceberg.check_catalog"], 0)
    data = HERE if args.recaptured is None else args.recaptured.resolve(strict=True)
    if args.recaptured is not None:
        compare_capture(data)
    catalog = HERE / "catalog_cases" if args.catalog_cases is None else args.catalog_cases.resolve(strict=True)
    if args.catalog_cases is not None:
        compare_catalog(catalog)
    with TemporaryDirectory() as tmp:
        semantics(root, data, Path(tmp), catalog)
        negative_controls(root, data, Path(tmp))
    print("Verified stable reports, position and equality deletes, reader agreement, stale inputs and rejections.")


if __name__ == "__main__":
    main()
