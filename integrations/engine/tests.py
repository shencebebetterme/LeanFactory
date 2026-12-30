"""Replay the public CPU fixtures, authenticate outputs and exercise failure controls."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import inventory, read_document
from factory.projects import HERE, Failure
from .capture import BASE, CASES
from .demo import stage
from .policy import scores

ORDER = "1809f8815e7431e89916ec374fdfed1f3ad1aa7ad7b1c7b77157f3b2ec8a9839"
COLD = "98c1ecc0f0bcb29aba70154db528bafbce9ca64e831056576afde90f6468884f"


def invoke(root, operation, code, *arguments):
    proc = subprocess.run([sys.executable, "-EBS", "-m", "integrations.engine." + operation,
                           "--root", root, *arguments], cwd=HERE, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=6000)
    require(proc.returncode == code,
            f"expected {code}, got {proc.returncode} for {operation}. {proc.stderr[-1500:]!r}")
    return proc.stdout


def review(root, src, out, code, *pins):
    body = invoke(root, "run", code, "--input", src, "--out", out, *pins)
    if code == 2:
        require(not out.exists() and not body, "published invalid evidence")
        return None
    result = read_document(out / "result.json")
    require(body == encoded(result) and result["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[code],
            "unexpected result status")
    require(bool(result.get("releases")) == (code == 0), "published identities without full approval")
    if code == 3:
        require(not result["proofs"], "missing evidence certified")
        return result
    audit = result["details"]["kernel"]
    require(audit["leanchecker"] and audit["theorems"] >= 30 and len(result["proofs"]) == 5,
            "incomplete kernel verification")
    for name, fingerprint in audit["sha256"].items():
        require(sha((out / "proofs" / name).read_bytes()) == fingerprint, "proof digest mismatch")
    return result


def fixture(root, work, mode, captured):
    folder, out = work / mode, work / (mode + "-review")
    stage(mode, folder)
    if captured:
        require(inventory(captured / mode) == inventory(folder), "live capture changed for " + mode)
    report = review(root, folder, out, int(mode != "reset"), "--expect-order", ORDER, "--expect-cold", COLD)
    joint = (out / "proofs/Joint.lean").read_text()
    stats = report["details"]
    comparison = stats["comparisons"]
    fresh = stats["monitor"]["freshTokens"]
    reused = stats["monitor"]["reusedTokens"]
    require(stats["delivery"]["comparedWords"] == 65536 and stats["delivery"]["accepted"]
            and len(comparison) == 4 and stats["monitor"]["firstPool"] is None, "incomplete measured profile")
    require([v["reference"] for v in comparison] == [[18, 117], [38, 105], [18, 89], [38, 68]],
            "independent cold result changed")
    if mode == "reset":
        require((fresh, reused) == (80, 64) and [v["cached"] for v in comparison] == [0, 32, 0, 32]
                and all(v["output"] == v["reference"] and v["changedLayers"] == []
                        and v["changedLogits"] == [0, 0] for v in comparison), "incorrect generation")
        require([(r["version"], r["layer"]) for r in report["releases"]] == [(41, 0), (41, 1), (42, 0), (42, 1)]
                and "theorem everyRelease" in joint and "theorem everyReuse" in joint, "incomplete release binding")
    elif mode == "stale":
        issue = stats["first"]
        require((fresh, reused) == (48, 96) and issue["kind"] == "staleHit"
                and [issue[k] for k in ("writer", "writerVersion", "request", "version", "block")] ==
                    [0, 41, 2, 42, 1] and "theorem stalePayload" in joint, "missing stale block witness")
        require(comparison[2]["output"] == [18, 25] and comparison[3]["output"] == [38, 68]
                and [r["changedLogits"] for r in comparison[2:]] == [[127, 126], [126, 127]]
                and all(r["changedLayers"] == [1] for r in comparison[2:]), "wrong stale output witness")
    else:
        require((fresh, reused) == (80, 64) and stats["first"] ==
                dict(kind="generation", request=2, version=42, field="live.prefill.shards")
                and "theorem scheduled" in joint and "theorem refuted" in joint, "missed post-handoff rollback")
        require(comparison[2]["output"] == [18, 117] and comparison[3]["output"] == [38, 105],
                "expected the old operator after rollback")
    return report


def controls(root, work, captured):
    require(scores("00800000", 2)["top"] == 0 and scores("00c080bf", 2)["top"] == 1,
            "incorrect BF16 ordering")
    for bad in ("807f", "ffff", "000", "800A"):
        try:
            scores(bad, 1)
        except Failure:
            continue
        raise AssertionError("invalid score accepted")
    for mode in CASES:
        fixture(root, work, mode, captured)
    # Replay after relocation. The entire bundle, including proof sources, must match.
    stage("reset", work / "moved")
    review(root, work / "moved", work / "again", 0)
    require(inventory(work / "again") == inventory(work / "reset-review"), "non-deterministic report")
    src = work / "moved"
    path = src / "live.json"
    original = path.read_bytes()
    for key, field in (("ids", "live.prefill.ids"), ("slots", "live.prefill.slots"),
                       ("before", "live.prefill.before"), ("finished", "live.finished"),
                       ("decode", "live.decode.ids"), ("logit", "reference.prefill.scores")):
        doc = read_document(path)
        run = doc["runs"][3]
        phase = run["prefill"]
        if key == "finished":
            run[key] = False
        elif key == "before":
            phase[key][0] = "0"*64
        elif key == "decode":
            run["decode"]["ids"][0] ^= 1
        elif key == "logit":
            # One non-winning score changes. Greedy tokens and the scheduler still agree.
            require(run["output"][0] != 0, "example changed")
            phase["bf16le"] = "0000" + phase["bf16le"][4:]
        else:
            phase[key][-1] ^= 1
        path.write_bytes(encoded(doc))
        result = review(root, src, work / ("bad-" + key), 1)
        require(result["details"]["first"] == dict(kind="generation", request=3, version=42, field=field),
                "incorrect rejection for " + key)
        path.write_bytes(original)
    review(root, src, work / "pin", 2, "--expect-order", "0"*64)
    review(root, src, work / "reference", 2, "--expect-cold", "0"*64)
    doc = read_document(path)
    del doc["runs"][0]["prefill"]["bf16le"]
    path.write_bytes(encoded(doc))
    review(root, src, work / "missing", 2)
    path.write_bytes(b'{"schema":"duplicate",' + original[1:])
    review(root, src, work / "duplicate", 2)
    path.unlink()
    review(root, src, work / "unfinished", 3)
    path.symlink_to(BASE / "sample/live.json")
    review(root, src, work / "link", 2)


def public_result(reports):
    releases = reports["reset"]["releases"]
    require([(r["version"], r["layer"]) for r in releases] ==
            [(v, layer) for v in (41, 42) for layer in range(30)], "missing public layer identities")
    first = reports["reset"]["details"]
    summary = dict(model=first["model"], orderSHA256=first["planSHA256"], coldSHA256=first["coldSHA256"],
                   releaseIdentities=len(releases), releasesSHA256=sha(encoded(releases)),
                   vocabulary=first["vocabulary"], cold=first["cold"], cases={})
    for mode in CASES:
        d = reports[mode]["details"]
        require(d["planSHA256"] == summary["orderSHA256"] and d["coldSHA256"] == summary["coldSHA256"] and
                d["delivery"]["comparedWords"] == 106168320 and d["delivery"]["accepted"] and
                d["live"]["completed"] == 4 and d["live"]["projectionPairs"] == 240, "unexpected public capture")
        summary["cases"][mode] = dict(status=reports[mode]["status"], first=d["first"],
                                      scheduleSHA256=d["scheduleSHA256"], liveSHA256=d["liveSHA256"],
                                      comparedWords=d["delivery"]["comparedWords"], live=d["live"],
                                      cacheHits=d["monitor"]["hits"], reusedTokens=d["monitor"]["reusedTokens"],
                                      freshTokens=d["monitor"]["freshTokens"], calls=d["comparisons"])
    return summary


def public(root, work, folder, training):
    measured = read_document(BASE / "recordings/smollm2.json")
    reports = {mode: review(root, folder / mode, work / mode, int(mode != "reset"),
                           "--expect-order", measured["orderSHA256"], "--expect-cold", measured["coldSHA256"])
               for mode in CASES}
    require(public_result(reports) == measured, "public recapture differs from the measured run")
    if training:
        prior = read_document(training)
        require(prior["status"] == "accepted" and reports["reset"]["releases"] == prior["releases"],
                "the 60 published layer identities disagree with the supplied training report")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="run all CPU engines and compare every byte")
    mode.add_argument("--compare", type=Path, help="compare an existing --case all capture to recorded data")
    mode.add_argument("--smol", type=Path, help="verify a complete SmolLM2 --case all capture")
    cli.add_argument("--training-report", type=Path, help="also compare to the previous accepted fleet result")
    args = cli.parse_args()
    require(args.smol or not args.training_report, "--training-report requires --smol")
    root = args.root.resolve()
    with TemporaryDirectory(prefix="engine-test-") as tmp:
        work = Path(tmp)
        if args.smol:
            public(root, work, args.smol.resolve(), args.training_report)
            print("Verified all three 30-layer CPU engine captures.")
            return
        captured = args.compare
        if args.live:
            captured = work / "cpu"
            invoke(root, "capture", 0, "--out", captured, "--case", "all", "--expect-order", ORDER)
        controls(root, work, captured)
    print("Verified completed generations, stale reuse, rollback, six execution controls and input isolation.")


if __name__ == "__main__":
    main()
