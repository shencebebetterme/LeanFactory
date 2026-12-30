"""Reproduce two-rank parity, missing coverage, a genuine version conflict and a pending run."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require
from factory.acceptance.trees import compare, read_document
from factory.projects import Failure, HERE

from .capture import call, capture
from .demo import BASE, CASES, stage


def run(root, work, live):
    native = BASE.parent / "engine/sample"
    tp = BASE / "recordings"
    if live:
        capture(root, work / "tp")
        compare(work / "tp", tp)
        call("integrations.engine.capture", "--case", "reset", "--root", root, "--out", work / "native")
        compare(work / "native", native)
        native, tp = work / "native", work / "tp"
        print("All three CPU recordings reproduced byte for byte.", flush=True)

    for case in (*CASES, "pending", "edited"):
        folder, out = work / case, work / (case + "-review")
        spec = stage("matched" if case in ("pending", "edited") else case, folder, native, tp)
        expected = {"matched": 0, "pending": 3, "edited": 2}.get(case, 1)
        if case == "pending":
            (folder / "runs/native/live.json").unlink()
        if case == "edited":
            policy = folder / "runs/tp2/vllm.json"
            policy.write_bytes(policy.read_bytes() + b"\n")
        proc = subprocess.run([sys.executable, "-EBS", "-m", "integrations.replicas.run",
                               "--input", folder, "--out", out, "--root", root,
                               "--expect-order", spec["orderSHA256"]], cwd=HERE, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=1800)
        require(proc.returncode == expected, f"unexpected exit for {case}: {(proc.stderr or proc.stdout)[-850:]!r}")
        if case == "edited":
            require(not out.exists() and b"unapproved owner files" in proc.stderr, "accepted a different approval")
            print(case, "invalid", flush=True)
            continue
        result = read_document(out / "result.json")
        info, source = result["details"], (out / "proofs/Match.lean").read_text()
        require(proc.stdout == encoded(result) and info["kernel"]["leanchecker"] and
                bool(result.get("releases")) == (expected == 0), "incorrect identity projection")
        if case == "matched":
            require(len(result["releases"]) == 4 and "theorem everyLayer" in source and
                    "theorem everyBackend" in source, "missing agreement theorem")
        else:
            require("theorem denied" in source, "missing denial")
        if case == "gap":
            w = info["first"]
            require(info["jointStatus"] == "accepted" and w["expected"]["layer"] == 2
                    and w["observed"]["version"] == 42 and "gap present different" in source,
                    "incomplete layer coverage was not isolated")
        if case == "collision":
            need = {("local/llama-64-bf16", i, 42) for i in (0, 1)}
            require(all(row["status"] == "accepted" for row in info["replicas"])
                    and {tuple(c["key"]) for c in info["conflicts"]} == need,
                    "expected a real conflict after two independent local passes")
        if case == "pending":
            require(info["jointStatus"] == result["status"] == "pending", "missing backend released")
        print(case, result["status"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", default=HERE.parent, type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as tmp:
            run(args.root.resolve(), Path(tmp), args.live)
    except (Failure, OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
