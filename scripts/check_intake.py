"""End-to-end checks for a fresh intake and byte-for-byte verification, without live producers."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory.industrial import STUDIES
from factory.projects import Failure, equal_json, parse_json, read_json
from factory.recompute.sources import compact


def expect(condition, message):
    if not condition:
        raise Failure(message)


def invoke(label, root, files, option, target, code):
    args = [sys.executable, "-BS", "-m", "factory.intake", label, "--root", root,
            *files, option, target]
    result = subprocess.run(args, cwd=HERE, capture_output=True)
    expect(result.returncode == code,
           f"{label} {option}: expected {code}, got {result.returncode}\n{result.stderr.decode(errors='replace')}")
    if code == 2:
        expect(not result.stdout and b"intake failed" in result.stderr, f"{label}: missing diagnostic")
        return
    report = parse_json(result.stdout, label)
    expect(equal_json(report, read_json(target / "report.json")), f"{label}: changed output")
    return report


def check_project(name, root, live, signed):
    label = name.removeprefix("lean-")
    folder = root / name
    paths = ["baseline", "good", "alternate", "bad", *STUDIES[name].supplemental]
    files = [folder / "examples" / f"{kind}.json" for kind in paths]
    expected = ["accepted"] * 3 + ["refuted"]
    expected.extend("pending" if kind == "pending" else "refuted" for kind in paths[4:])
    with TemporaryDirectory(prefix="lf-cases-") as tmp:
        target = Path(tmp) / "verified"
        report = invoke(label, root, files, "--out", target, 1)
        expect(report["project"] == name and report["revision"] == live["revision"] == signed["revision"],
               f"{label}: wrong version")
        rows = report["records"]
        expect([row["outcome"] for row in rows] == expected, f"{label}: unexpected verdicts")
        for i, (row, path) in enumerate(zip(rows, files, strict=True), 1):
            rel = path.relative_to(folder).as_posix()
            expect(row["inputSHA256"] == live["compared"][rel] and row["leanchecker"] is True
                   and row["equalityAxioms"] == [], f"{label} R{i}: input or dependency mismatch")
            replay = row["files"]["Replay.lean"]
            if i == 1:
                expect(replay == live["proofSHA256"], f"{label}: baseline certificate mismatch")
                continue
            item = signed["inputs"][i - 2]
            projected = read_json(target / f"R{i}" / "record.json")
            expect(item["path"] == rel and item["exit"] == row["exit"] and replay == item["proofSHA256"]
                   and item["projectionSHA256"] == sha256(compact(projected)).hexdigest(),
                   f"{label} R{i}: mismatch with the pinned readback")
        invoke(label, root, files, "--verify", target, 1)
        if "pending" in paths:
            invoke(label, root, [files[paths.index("pending")]], "--out", Path(tmp) / "open", 3)
        if label == "iceberg":
            # An equivalent user export has new input bytes. Its proof must bind the new bytes.
            user = Path(tmp) / "export.json"
            user.write_text(json.dumps(read_json(files[1]), sort_keys=True, indent=3) + "\n")
            fresh = Path(tmp) / "user"
            new = invoke(label, root, [user], "--out", fresh, 0)
            expect(new["records"][0]["inputSHA256"] != rows[1]["inputSHA256"], "unchanged user export")
            invoke(label, root, [user], "--verify", fresh, 0)
            (fresh / "R1" / "Replay.lean").write_text("untrusted")
            invoke(label, root, [user], "--verify", fresh, 2)
            user.write_text('{"a":0,"a":0}')
            invalid = Path(tmp) / "invalid"
            invoke(label, root, [files[0], user], "--out", invalid, 2)
            expect(not invalid.exists(), "partial report published after invalid recording")
    print(f"{label}: {len(rows)} records, new issuance and verification agree", flush=True)
    return Counter(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--jobs", type=int, default=2)
    opts = parser.parse_args()
    if opts.jobs < 1:
        parser.error("expected positive job count")
    root = opts.root.resolve()
    captures = {r["name"]: r for r in read_json(HERE / "evidence/recapture.json")["projects"]}
    signed = read_json(HERE / "evidence/readback.json")
    with ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        futures = [pool.submit(check_project, name, root, captures[name], signed[name[5:]]) for name in STUDIES]
        counts = sum((f.result() for f in futures), Counter())
    print("Intake checks passed.", dict(counts))


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, ValueError) as exc:
        sys.exit(f"intake checks failed: {exc}")
