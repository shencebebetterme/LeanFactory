"""Rebuild the real export proofs and exercise type, binding and completeness failures."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from venv import EnvBuilder

from factory.acceptance.trees import inventory
from ..formats import canonical, decode, digest, read, require, write
from .live import COMMAND, HERE, HUB, invoke


def load(path):
    return decode(read(path))


def verify(root, sample, work, decoder_python=None):
    orders = sample / "orders"
    ledger = sample / "settlements"
    baseline = ledger / "duckdb"
    cases = work / "controls"
    python = root / "lean-iceberg/.venv/bin/python" if decoder_python is None else decoder_python.absolute()
    runs = 0

    def call(op, *args, code=0, reason=None, checkout=root, decoder=decoder_python):
        nonlocal runs
        runs += 1
        out = work / f"run-{runs}"
        options = [] if decoder is None else ["--decoder-python", decoder]
        job = subprocess.run([*COMMAND, op, "--root", checkout, "--out", out, *options, *args],
                             cwd=HUB, capture_output=True, timeout=240)
        require(job.returncode == code, f"command {runs} expected {code}, got {job.returncode}. {job.stderr[-500:]!r}")
        if code == 2:
            require(job.stderr and not out.exists(), "invalid data produced an artifact")
            require(reason is None or reason in job.stderr, f"unexpected rejection {runs}. {job.stderr[-350:]!r}")
        else:
            require(out.is_dir(), "no output produced")
        return out

    def convert(path, table=ledger, code=0, reason=None):
        return call("convert", "--snapshot", table / "snapshot.json", "--source", path, code=code, reason=reason)

    def pair(table, after, code=0, before=None, reason=None):
        flags = ["--waiting", "reader", "v1"] if after is None else ["--candidate", after]
        out = call("verify", "--snapshot", table / "snapshot.json", "--baseline", before or table / "duckdb",
                   *flags, code=code, reason=reason)
        if code != 2:
            audit = load(out / "imports.json")
            result = load(out / "report/result.json")
            item, = result["details"]["checks"]
            require(item["status"] == audit["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[code],
                    "inconsistent release status")
            proof = read(out / "report" / item["proof"])
            require(digest(proof) == item["proofSHA256"], "wrong proof digest")
            for i, name in enumerate(("baseline", "candidate"), 1):
                missing = "reason" in audit[name]
                file = out / "input/table" / ("pending.json" if missing else name + ".json")
                bound = digest(read(file))
                require(bound == audit[name]["resultSHA256"], "conversion bound the wrong data")
                if not missing:
                    require(f"-- input-{i}-sha256 {bound}".encode() in proof.splitlines(),
                            "certificate did not bind its exported rows")
        return out

    # Simulate a freezer-only checkout with its reader installed in a different environment.
    detached = work / "workspace"
    scripts = detached / "lean-iceberg/scripts"
    scripts.mkdir(parents=True)
    for source in ("upgrade_format.py", "verify.py"):
        shutil.copyfile(root / "lean-iceberg/scripts" / source, scripts / source)
    export = ["--snapshot", orders / "snapshot.json", "--source", orders / "pyiceberg.arrow"]
    call("convert", *export, checkout=detached, decoder=None, code=2,
         reason=os.fsencode(detached / "lean-iceberg/.venv/bin/python"))
    call("convert", *export, decoder=work / "absent", code=2, reason=b"--decoder-python PATH")
    bare = work / "no arrow"
    EnvBuilder(with_pip=False, symlinks=True).create(bare)
    call("convert", *export, decoder=bare / "bin/python", code=2, reason=b"cannot load PyArrow 27.0.0")
    relative = os.path.relpath(python, HUB)
    selected = call("convert", *export, checkout=detached, decoder=relative)
    # A normalized JSON result must still work without a decoder installation.
    normalized = call("convert", "--snapshot", orders / "snapshot.json", "--source", selected / "result.json",
                      checkout=detached, decoder=None)
    require(read(selected / "result.json") == read(normalized / "result.json"), "JSON-only conversion changed rows")
    invoke(root / "lean-iceberg", [python, "-IB", HERE / "controls.py", sample, cases])
    result = pair(ledger, ledger / "pyiceberg.arrow")
    rows = load(result / "input/table/candidate.json")["rows"]
    require(rows == [
        [2**63 - 1, "2024-02-29", "12345678901234567890123456789012.340000", 2**31 - 1, True],
        [-(2**63), "1969-12-31", "-0.000001", -(2**31), False],
        [9007199254740993, None, "0.000000", 0, None],
        [None] * 5,
    ], "decimal, date, integer or null changed in transport")
    moved = work / "relocated input"
    shutil.copytree(ledger, moved)
    repeat = pair(moved, moved / "pyiceberg.arrow")
    require(inventory(result) == inventory(repeat), "receipt changed after relocation")
    raw = baseline / "part-0000.parquet"
    later = sample / "later"
    require(read(raw) == read(later / "duckdb/part-0000.parquet"), "expected byte-identical settlement exports")
    first = digest(read(baseline / "manifest.json"))
    embedded = digest(read(ledger / "pyiceberg.arrow"))
    checked = call("verify", "--snapshot", ledger / "snapshot.json", "--baseline", baseline / "manifest.json",
                   "--candidate", ledger / "pyiceberg.arrow", "--baseline-sha256", first,
                   "--candidate-sha256", embedded, decoder=relative)
    require(inventory(result) == inventory(checked), "source pin changed a verified result")
    for source, stamp in ((later / "duckdb", first), (later / "pyiceberg.arrow", embedded)):
        call("convert", "--snapshot", later / "snapshot.json", "--source", source, "--source-sha256", stamp,
             code=2, reason=b"source digest mismatch")
    other = pair(later, later / "pyiceberg.arrow")
    require(load(result / "input/table/snapshot.json")["binding"]["snapshotId"] !=
            load(other / "input/table/snapshot.json")["binding"]["snapshotId"], "expected distinct snapshots")
    for stale in (later / "duckdb", later / "pyiceberg.arrow"):
        pair(ledger, stale, 2, reason=b"snapshotId")
    empty = pair(sample / "empty", sample / "empty/pyiceberg.arrows")
    require(load(empty / "input/table/candidate.json")["rows"] == [], "empty output lost")
    valid_zero = pair(ledger, cases / "empty", 1)
    require(load(valid_zero / "imports.json")["candidate"]["rows"] == 0, "wrong empty result was hidden")
    wait = pair(orders, None, 3)
    require((wait / "input/table/pending.json").is_file(), "missing explicit waiting notice")
    pair(orders, cases / "missing", 2)
    changed = pair(ledger, cases / "same-count", 1)
    diff = load(changed / "report/result.json")["details"]["checks"][0]["changes"]
    require(diff["added"] == diff["removed"] == 1, "same-count substitution missed")
    order_report = pair(orders, orders / "pyiceberg.arrow")
    legacy = pair(orders, orders / "legacy", 1)
    old = load(legacy / "imports.json")["candidate"]
    require(old["rows"] == 10 and sum(x["batches"] for x in old["parts"]) == 4
            and len(old["witnessMatches"]) == 4 and len({m["part"] for m in old["witnessMatches"]}) == 2,
            "multipart duplicate diagnosis failed")
    actual = load(legacy / "input/table/candidate.json")["rows"]
    require(all(actual[m["ordinal"]] == ["tea", 5, True] for m in old["witnessMatches"]),
            "wrong witness coordinates")
    # Output from convert is also directly usable by the existing offline packer and verifier.
    current = convert(orders / "pyiceberg.arrow", orders)
    require(inventory(current) == inventory(selected), "decoder path changed the normalized result or receipt")
    with_json = pair(orders, current / "result.json")
    require(inventory(order_report / "report") == inventory(with_json / "report"), "JSON bridge changed the proof")
    for name in ("dictionary", "large-utf8"):
        out = pair(orders, cases / name)
        require(load(out / "imports.json")["candidate"]["rowsSHA256"] ==
                load(order_report / "imports.json")["candidate"]["rowsSHA256"], "string or multiplicity lost")
    for name in ("stream", "embedded.parquet"):
        out = convert(cases / name)
        require(load(out / "result.json")["rows"] == rows, "embedded results changed")
    for name in ("bad-order", "duplicate", "no-origin", "incomplete", "short", "wrong-count", "missing-part",
                 "bool-count", "non-boolean", "wrong-query", "float-id", "unsigned", "timestamp", "scale",
                 "precision", "text", "widen", "boolean-as-int", "untyped-null", "conflict.parquet",
                 "external.parquet"):
        convert(cases / name, code=2)
    convert(raw, code=2, reason=b"lacks independent execution")
    for name in ("stream", "embedded.parquet", "large-utf8"):
        original = read(cases / name)
        for i, data in enumerate((b"", original[:-8], original + original, original + b"trailing")):
            path = work / f"{name}-damage-{i}"
            path.write_bytes(data)
            convert(path, orders if name == "large-utf8" else ledger, 2)
    # Rebuilt manifests must not mask stale embedded origins or hidden file truncation.
    call("record", "--execution", cases / "execution.json", "--files", later / "pyiceberg.arrow",
         code=2, reason=b"conflicts")
    call("record", "--execution", cases / "execution.json", "--files", cases / "short",
         code=2, reason=b"incomplete producer")
    manifest = load(orders / "legacy/manifest.json")
    header = work / "receipt.json"
    write(header, manifest["execution"])
    chunk = orders / "legacy/part-0000.arrows"
    recorded = call("record", "--execution", header, "--files", chunk, chunk.with_name("part-0001.arrows"),
                    checkout=detached, decoder=relative)
    require(load(recorded / "manifest.json") == manifest, "alternate decoder changed the producer manifest")
    call("record", "--execution", header, "--files", chunk, code=2)
    call("record", "--execution", header, "--files", chunk, chunk, code=2)
    for i, mutation in enumerate([
        lambda m: m["execution"].update(complete=False),
        lambda m: m["execution"].update(tableUuid="00000000-0000-0000-0000-000000000000"),
        lambda m: m["execution"].update(metadataSha256="0" * 64),
        lambda m: m["execution"].update(inventorySha256="0" * 64),
        lambda m: m["execution"].update(rowCount=9),
        lambda m: m["execution"].update(sql="user input"),
        lambda m: m["parts"].pop(),
        lambda m: m["parts"][1].update(name=m["parts"][0]["name"]),
        lambda m: m["parts"][0].update(name="../outside"),
        lambda m: m["parts"][0].update(encoding="ipc-file"),
        lambda m: m["parts"][0].update(sha256="0" * 64),
        lambda m: (m["parts"][0].update(rows=5), m["parts"][1].update(rows=5)),
    ]):
        folder = work / f"mutation-{i}"
        shutil.copytree(orders / "legacy", folder)
        changed = load(folder / "manifest.json")
        mutation(changed)
        (folder / "manifest.json").write_bytes(canonical(changed))
        convert(folder, orders, 2)
    for mode in ("missing", "extra", "link", "hardlink", "truncated", "duplicate-key"):
        folder = work / mode
        shutil.copytree(orders / "legacy", folder)
        target = folder / chunk.name
        if mode == "extra":
            (folder / "part-9999.arrows").write_bytes(read(chunk))
        elif mode == "truncated":
            target.write_bytes(read(chunk)[:-8])
        elif mode == "duplicate-key":
            file = folder / "manifest.json"
            file.write_bytes(b'{"parts":[],' + read(file)[1:])
        else:
            target.unlink()
            if mode == "link":
                target.symlink_to(chunk)
            if mode == "hardlink":
                target.hardlink_to(folder / "part-0001.arrows")
        convert(folder, orders, 2)
    require(load(sample / "measurement.json") == load(HERE / "sample/measurement.json"),
            "new physical capture changed the logical reference")
    return runs


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--decoder-python", type=Path, help="trusted Python with the pinned PyArrow")
    p.add_argument("--sample", type=Path, default=HERE / "sample")
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        decoder = args.decoder_python.absolute() if args.decoder_python is not None else None
        runs = verify(args.root.resolve(strict=True), args.sample.resolve(strict=True), Path(tmp), decoder)
    print(f"Passed {runs} file import and certificate checks.")


if __name__ == "__main__":
    main()
