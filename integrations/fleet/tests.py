"""Exercise real physical recordings and joint-only counterexamples."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import compare, read_document
from factory.projects import HERE, Failure
from .demo import CASES, stage

REASONS = {
    "handoff": "handoff", "bad": "physical", "drift": "forward", "rank": "mountedShard",
    "boundary": "publicationCut", "owner": "request", "prompt": "request", "manifest": "manifest",
}
STATUS = {0: "accepted", 1: "refuted", 3: "pending"}


def check(root, name, folder, dest, code):
    result = subprocess.run([sys.executable, "-EBS", "-m", "integrations.fleet.run", "--root", root,
                             "--input", folder, "--out", dest], cwd=HERE, timeout=600, capture_output=True)
    require(result.returncode == code, f"{name} exited {result.returncode}: {result.stderr[-1300:]!r}")
    if code == 2:
        require(not dest.exists() and b"invalid deployment" in result.stderr, "unexpected invalid result")
        return
    report = read_document(dest / "result.json")
    require(result.stdout == encoded(report) and report["status"] == STATUS[code], "inconsistent output")
    details = report["details"]
    if code == 3:
        require(not report["proofs"] and details["missing"] == ["bindings.json"], "incomplete physical evidence")
        return
    require(details["kernel"]["leanchecker"] and details["kernel"]["theorems"] >= 40, "missing kernel replay")
    for filename, digest in details["kernel"]["sha256"].items():
        require(digest == sha((dest / "proofs" / filename).read_bytes()), "proof digest mismatch")
    joint = (dest / "proofs/Joint.lean").read_text()
    item = details["first"]
    if code == 0:
        expect = [(7, 0), (8, 0)] if name == "good" else [(42, 0), (42, 1)]
        require([(r["version"], r["layer"]) for r in report["releases"]] == expect, "missing layer")
        require(item is None and all("theorem " + n in joint for n in
                ("tokens", "prompts", "allLayers", "launches")), "incomplete coverage theorem")
        return
    require(item["kind"] == REASONS[name] and "theorem refuted" in joint and "releases" not in report,
            f"wrong {name} rejection")
    if name == "handoff":
        word = item["position"]
        require((word["version"], word["rank"], word["part"], word["column"]) == (8, 1, "up", 1),
                "wrong handoff word")
    elif name == "bad":
        require(item["physical"]["reason"] == "version_reuse", "missed stale cache")
    elif name == "drift":
        require(item["bindings"]["detail"]["request"] == 103, "missed forward drift")
    else:
        require(details["delivery"]["accepted"] and details["monitor"]["accepted"]
                and "theorem bothLocal" in joint and "theorem location" in joint,
                "the two local checks must both pass, with an explicit joint counterexample")
        if name == "boundary":
            require((item["start"], item["stop"], item["expected"]) == (6, 11, [7, 12]), "wrong call span")
        if name == "prompt":
            require(item["actual"]["tokens"][-1] == 9 and item["expected"]["tokens"][-1] == 6,
                    "missed wrong final token")


def live(root, interpreter, work):
    for name in ("good", "split", "bad", "drift"):
        case, weights = ("good", "split") if name == "split" else (name, "good")
        dest = work / ("actual-" + name)
        repo = root / "lean-kv-cache"
        manifest = root / f"lean-weight-sync/examples/release/{weights}.json"
        subprocess.run([interpreter, "-B", "scripts/capture_deployment.py", manifest, "--case", case,
                        "--out", dest], cwd=repo, check=True, timeout=300)
        compare(Path(__file__).parent / "recordings" / name, dest)
        print(f"{name} matched both original physical recordings", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--live", action="store_true", help="recapture the four CPU Transformer workloads")
    p.add_argument("--python", type=Path, help="interpreter in the KV cache environment")
    args = p.parse_args()
    root = args.root.resolve()
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        if args.live:
            live(root, (args.python or root / "lean-kv-cache/.venv/bin/python").absolute(), work)
        for name in (*CASES, "manifest", "unordered", "hardlink"):
            folder = work / name
            folder.mkdir()
            stage(root, name if name in CASES else ("split" if name == "unordered" else "good"), folder)
            if name == "manifest":
                p = folder / "fleet.json"
                p.write_bytes(encoded({**read_document(p), "manifestSHA256": "0" * 64}))
            if name == "unordered":
                p = folder / "weights/release.json"
                doc = read_document(p)
                doc["layers"].reverse()
                p.write_bytes(encoded(doc))
            if name == "hardlink":
                (folder / "weights/x.safetensors").hardlink_to(folder / "weights/trainer-v7.safetensors")
            code = 1 if name in REASONS else (0 if name in ("good", "split") else 3 if name == "pending" else 2)
            check(root, name, folder, work / (name + "-proof"), code)
            print(name, STATUS.get(code, "invalid"), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
