"""Join Iceberg field-ID replay and optional warehouse exports in one upgrade decision."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance.protocol import encoded
from factory.acceptance.trees import inventory, publication, read_bytes
from factory.projects import Failure, HERE
from .evolution import archive
from .evolution.layout import use_repository
from .evolution.run import replay
from .formats import (MAX_BATCH_BYTES, MAX_DOCUMENT, check_binding, check_result, decode, digest, fields,
                      identical, label, read, require, write)
from .pack import package
from .run import EXIT, process

ORDER = "iceberg-column-order-v1"


def order(folder, control, external):
    meta = decode(read(folder / "capture.json", 1 << 20))
    require(type(control) is bool and (not control or "by-name" in meta["readers"]),
            "record the name-only control before requesting it")
    if external is not None:
        label(fields(external, "engine", "version"))
    return dict(format=ORDER, binding=check_binding(meta["binding"]), readers=meta["readers"],
                layoutSHA256=meta["assets"]["layout"], nameControl=control, external=external)


def pack(root, source, out, control=False, candidate=None, waiting=None, pin=None):
    require(not out.resolve().is_relative_to(source.resolve()), "output must be outside the capture")
    require(candidate is None or waiting is None, "choose a candidate export or a waiting notice")
    use_repository(root)
    with publication(out, None, marker="evolution.json") as (_, stage):
        folder = stage / "capture"
        tree = inventory(source, folder, MAX_BATCH_BYTES)
        snapshot, _, _, _, checksum = archive.load(folder)
        require(pin is None or checksum == pin, "different capture from the approved reference")
        external = None
        if candidate is not None:
            raw = read_bytes(candidate, MAX_DOCUMENT)
            external = label(check_result(decode(raw), snapshot))
            (stage / "external.json").write_bytes(raw)
        elif waiting is not None:
            external = dict(engine=waiting[0], version=waiting[1])
        request = order(folder, control, external)
        write(stage / "evolution.json", request)
        require(inventory(source, limit=MAX_BATCH_BYTES) == tree, "capture changed during packaging")
        return dict(orderSHA256=digest(read(stage / "evolution.json")), captureSHA256=checksum)


def reconcile(checked, report):
    """Both proofs must refer to the very same query and observations."""
    reference, *readers = checked["engines"]
    checks = report["details"]["checks"]
    candidates = dict(zip(checked["checked"][1:], readers, strict=True))
    for row in checks:
        require(identical(row["binding"], checked["binding"]) and
                identical(row["expectedRows"], checked["expectedRows"]), "different upgrade target")
        candidate = candidates.pop(row["id"], None)
        require(candidate is not None or row["id"] == "external" and row["candidate"]["accepted"] is None,
                "reader missing from field-ID proof")
        for key, reader in (("baseline", reference), ("candidate", candidate)):
            if reader is not None:
                got = row[key]
                require(identical(label(got), label(reader)) and got["accepted"] is reader["accepted"]
                        and identical(got["observedRows"], reader["observedRows"]),
                        "column and upgrade checks disagree")
    require(not candidates, "unverified reader")


def evaluate(folder, root, private, stage):
    repo = use_repository(root)
    frozen = private / "frozen"
    limit = MAX_BATCH_BYTES + MAX_DOCUMENT + (1 << 20)
    files = inventory(folder, frozen, limit)
    request = decode(read(frozen / "evolution.json", 1 << 20))
    capture, external = frozen / "capture", frozen / "external.json"
    control, reader = request["nameControl"], request["external"]
    require(identical(request, order(capture, control, reader)), "layout, snapshot or reader order changed")
    names = {p.name for p in frozen.iterdir()}
    require(names == {"evolution.json", "capture"} or
            reader is not None and names == {"evolution.json", "capture", "external.json"},
            "unexpected entries in the column review")
    layout = private / "layout"
    if external.exists():
        require(identical(label(decode(read(external))), reader), "wrong external engine version")
    checked = replay(repo, capture, out=layout, control=control,
                     external=external if external.exists() else None)
    baseline, *candidates = checked["checked"]
    require(baseline == "pyiceberg" and candidates, "missing column readers")
    shared = capture / "snapshot.json", capture / "pyiceberg.json"
    complete = [(key, *shared, external if key == "external" else capture / (key + ".json"))
                for key in candidates]
    waiting = []
    if reader is not None and not external.exists():
        waiting.append(("external", *shared, reader["engine"], reader["version"]))
    batch, regular = private / "batch", private / "regular"
    package(batch, complete, waiting)
    report = process(batch, regular, root)
    reconcile(checked, report)
    for directory in ("proofs", "diffs"):
        (regular / directory).rename(stage / directory)
    proof = "proofs/Columns.lean"
    (layout / "acceptance.lean").rename(stage / proof)
    report["proofs"].insert(0, proof)
    report["details"].update(evolution=checked["evolution"], fieldProof=proof, nameControl=control,
                             fieldProofSHA256=checked["proofSHA256"], captureSHA256=checked["captureSHA256"],
                             fieldReaders=checked["checked"], externalSHA256=checked.get("externalSHA256"),
                             orderSHA256=files["evolution.json"]["sha256"])
    if control and report["status"] == "accepted":
        require(checked["status"] == "no-difference", "bad control outcome")
        report.update(status="pending", summary="The name-only control did not distinguish these observations.")
        report.pop("snapshots")
    else:
        report["summary"] = "Field-ID mapping proved. " + report["summary"]
    require(inventory(folder, limit=limit) == files, "column inputs changed during review")
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", type=Path, help="package a recording from integrations.iceberg.evolution")
    mode.add_argument("--input", type=Path, help="review a packaged column order")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--expect-capture", help="trusted SHA-256 of the original capture.json")
    cli.add_argument("--name-control", action="store_true")
    extra = cli.add_mutually_exclusive_group()
    extra.add_argument("--candidate", type=Path, help="additional normalized iceberg-result-v1 export")
    extra.add_argument("--waiting", nargs=2, metavar=("ENGINE", "VERSION"))
    args = cli.parse_args()
    try:
        if args.capture:
            sys.stdout.buffer.write(encoded(pack(args.root, args.capture, args.out, args.name_control,
                                                 args.candidate, args.waiting, args.expect_capture)))
            return 0
        require(not any((args.name_control, args.candidate, args.waiting)) and args.expect_capture is None,
                "use collection flags with --capture")
        require(not args.out.resolve().is_relative_to(args.input.resolve()), "keep output outside inputs")
        with publication(args.out, None, marker="result.json") as (private, stage):
            report = evaluate(args.input, args.root, private, stage)
            write(stage / "result.json", report, limit=16 << 20)
        print(report["summary"])
        return EXIT[report["status"]]
    except (Failure, OSError, TypeError, ValueError, LookupError, ArithmeticError, AttributeError,
            RuntimeError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
