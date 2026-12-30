"""Replay the frozen pairs and failure controls with Lean, without starting a JVM."""

import argparse
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from ..evolution.layout import use_repository
from ..evolution.run import replay
from ..formats import canonical, decode, digest, read, require, write
from ..pack import package
from ..run import process
from . import mixed
from .driver import ENGINE, VERSION, completed
from .runtime import JARS, verified

SAMPLE = Path(__file__).resolve().parent / "sample"


@contextmanager
def rejected(reason):
    try:
        yield
    except (ValueError, FileNotFoundError) as exc:
        require(reason in str(exc), f"expected {reason}, got {exc}")
    else:
        raise AssertionError("unexpected acceptance of " + reason)


def incomplete(work, snapshot):
    request = b"test request"
    receipt = dict(flink="1.20.6", iceberg="1.10.2", jobId="1" * 32, rows=1,
                   tableUuid=snapshot["binding"]["tableUuid"], snapshotId=202,
                   requestSha256=digest(request), rowsSha256=digest(b""))
    path = work / "completed.json"
    (work / "rows.jsonl").write_bytes(b"")
    with rejected("completed.json"):
        completed(work, request, snapshot)
    for override, reason in [
        (dict(iceberg="1.9.2"), "runtime"), (dict(snapshotId=303), "another request"),
        (dict(requestSha256="1"*64), "another request"), (dict(rowsSha256="1"*64), "bytes changed"),
        ({}, "incomplete sink output"), (dict(rows=False), "incomplete sink output"),
    ]:
        path.write_bytes(canonical(receipt | override))
        with rejected(reason):
            completed(work, request, snapshot)
    fake = work / "fake-cache"
    fake.mkdir()
    for name in JARS:
        (fake / name).touch()
    with rejected("runtime digest mismatch"):
        verified(fake)


def check(root, work):
    repo = use_repository(root)
    orders = SAMPLE / "orders"
    frozen, flink = orders / "snapshot.json", orders / "flink.json"
    incomplete(work, decode(read(frozen)))
    for key in ("snapshotId", "tableUuid", "querySha256", "metadataSha256", "inventorySha256"):
        different = decode(read(flink))
        different["binding"][key] = (303 if key == "snapshotId" else
                                     "00000000-0000-0000-0000-000000000000" if key == "tableUuid" else "0"*64)
        path = work / (key + ".json")
        write(path, different)
        with rejected("result binding mismatch in " + key):
            package(work / "stale", [("wrong", frozen, orders / "duckdb.json", path)])
        require(not (work / "stale").exists(), "published a misbound batch")

    good, bad = [], []
    for name in ("orders", "ledger"):
        folder = SAMPLE / name
        snapshot, actual = folder / "snapshot.json", folder / "flink.json"
        good.append((name, snapshot, folder / "duckdb.json", actual))
        bad.append((name, snapshot, actual, folder / "legacy.json"))
    package(work / "good", good)
    result = process(work / "good", work / "accepted", root)
    require(result["status"] == "accepted" and len(result["snapshots"]) == 2, "missing verified snapshots")
    for row, count in zip(result["details"]["checks"], (9, 18), strict=True):
        candidate = row["candidate"]
        source = read(work / "accepted" / row["proof"])
        require(candidate["engine"] == ENGINE and candidate["version"] == VERSION and
                row["expectedRows"] == candidate["observedRows"] == count and
                candidate["rowsSHA256"] == row["baseline"]["rowsSHA256"] and
                b"theorem agree1 : observed0.Perm observed1" in source, "missing bag equality")

    # Perturb one typed value while holding row count and schema fixed.
    changed = decode(read(flink))
    changed.update(engine="same-count-control", version="1")
    changed["rows"][0][1] += 1
    write(work / "wrong.json", changed)
    bad.append(("same-count", frozen, flink, work / "wrong.json"))
    package(work / "bad", bad)
    report = process(work / "bad", work / "refuted", root)
    first, second, same = report["details"]["checks"]
    require(report["status"] == "refuted" and "snapshots" not in report and
            all(x["decision"] == "regression" for x in (first, second, same)), "expected refutations")
    extra = first["candidate"]["witness"]
    require(first["candidate"]["observedRows"] == 10 and extra["row"] == ["tea", 5, True]
            and extra["observed"] == 4 and extra["expected"] == 3 and
            extra["maskedLocations"] == [dict(path="data/region-west/orders-2.parquet", position=2)],
            "wrong physical position for the surplus tea order")
    missing = second["candidate"]["witness"]
    require(second["candidate"]["observedRows"] == 12 and missing["row"] == ["east", 100]
            and missing["observed"] == 0 and missing["expected"] == 2 and
            missing["survivingLocations"] == [dict(path="data/b-east.parquet", position=i) for i in (0, 1)],
            "wrong surviving equality-delete positions")
    require(same["candidate"]["observedRows"] == same["expectedRows"] == 9 and
            same["changes"]["added"] == same["changes"]["removed"] == 1, "count-only decision")

    package(work / "absent", [], [("absent", frozen, orders / "duckdb.json", ENGINE, VERSION)])
    wait = process(work / "absent", work / "pending", root)
    require(wait["status"] == "pending" and "snapshots" not in wait and
            wait["details"]["checks"][0]["candidate"]["accepted"] is None, "missing read counted as complete")
    mixed.check(root, mixed.SAMPLE, work)
    evolved = SAMPLE / "evolution"
    comparison = replay(repo, evolved / "capture", control=True, external=evolved / "flink.json",
                        out=work / "evolution")
    require(comparison["status"] == "refuted" and
            comparison["checked"] == ["pyiceberg", "duckdb", "external", "by-name"] and
            [engine["accepted"] for engine in comparison["engines"]] == [True, True, True, False] and
            all(engine["observedRows"] == 9 for engine in comparison["engines"]),
            "expected the by-name control alone to fail the field-ID proof")
    print("Lean replay passed. Two accepted pairs, two legacy discrepancies, a same-count "
          "refutation, a pending job, field-ID evolution and rejected stale or incomplete inputs.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[4])
    with TemporaryDirectory() as tmp:
        check(cli.parse_args().root.resolve(), Path(tmp))
