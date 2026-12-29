"""Additional input-bound paths, including a verified refusal with a distinct policy status."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .anchors import Anchor, ANCHORS, link
from .certificates import Case, control_audit, file_checks, invoke, kernel_audit, sha
from .controls import template
from .pair_cases import PAIRS
from .paired import bound_file, check_pair, expect_values
from .related import check_related, related_paths
from .standalone import audit_one
from .profile_controls import NEGATIVES, control, include_observation
from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, equal_json, parse_json, read_lock


@dataclass(frozen=True)
class Profile:
    project: str
    case: Case
    anchor: Anchor
    expect: dict


LABS = {"MiniGPU": (512, 504), "MiniTensor": (4, 2), "MiniFloat": (98, 8),
        "MiniCompiler": (256, 64), "MiniCollectives": (36, 18), "MiniAttention": (9, 2),
        "MiniKVCache": (7, 4)}
EXPERIMENT = "python3 -S scripts/experiments.py"
QWEN = "python3 -S examples/qwen_int8_block.py --input {0} --json"
MX = "python3 -S scripts/check_pair.py --row-words"


def profiles():
    for lab, (count, _) in LABS.items():
        src = "examples/observations/" + lab
        case = Case((src + ".json",), EXPERIMENT + " {0} --write {proof}",
                    EXPERIMENT + " {0} --verify {proof}", EXPERIMENT + " " + src + "-bad.json",
                    '"accepted": false')
        yield lab, Profile("lean-ai-labs", case,
                           link("Observed", "conclusion", "sample", "checked", lab + ".Capture.sound"),
                           dict(lab=lab, accepted=True, checks=count, differences=0))
    for label, f, status, phase in (("wallet", "sdk/atomic", 0, "confirmed"),
                                    ("viem-allowed", "viem/method-not-found", 0, "serial_submitted"),
                                    ("viem-blocked", "viem/anvil", 1, "fallback_blocked")):
        normal = label == "wallet"
        flag = "" if normal else "--viem "
        mode = "--wallet" if normal else "--viem"
        case = Case((f"examples/{f}.json",), ".lake/build/bin/wallet " + flag + "--certificate {proof} {0}",
                    "python3 scripts/verify.py " + mode + " {0} {proof}", "", "",
                    1, "certificate_mismatch", emit_status=status)
        anchor = Anchor("certified", "sample", "accepted" if normal else "executed",
                        "Wallet.Recording.evidence" if normal else "Wallet.Evm.FallbackRun.evidence")
        expected = dict(confirmed=normal, phase=phase, valid=status == 0)
        if not normal:
            expected.update(executionMatches=True, rpcError=-32601-status, sdkStatus=600)
        yield label, Profile("lean-wallet-calls", case, anchor, expected)
    for mode in ("encode", "produce", "queues"):
        f = "examples/evm-" + mode
        case = Case((f + ".json", f + ".observed.json"),
                    ".lake/build/bin/requests --certificate {proof} {0} --observed {1}",
                    "python3 scripts/verify.py {0} {proof} --observed {1}", "", "", 1, "certificate_mismatch")
        anchor = Anchor("certified", "observed", "accepted", "Prague.Electra.Production." + mode + "_sound")
        yield mode, Profile("lean-eth-requests", case, anchor, dict(valid=True))
    for suffix, index, half, ideal, wide, recip in (("", 567, 3, 3, 0, 3), ("-wide", 1486, 1, 0, 1, 0)):
        case = Case((f"docs/qwen-int8-block{suffix}.json",), QWEN + " --output {out}",
                    QWEN + " --verify-lean {proof}", "", "", 1, "certificate mismatch", "QwenBlock.lean")
        anchor = link("QwenBlock", "changes", "row", "validated", "SafeTensors.BF16.Block.count")
        yield "qwen" + suffix, Profile("lean-safetensors", case, anchor,
                                      dict(output=index, values=896, valid=True, half_peaks=half,
                                           ideal_differences=ideal, division64_differences=wide,
                                           reciprocal32_differences=recip))
    case = Case(("examples/pair/tiled.json",), MX + " --emit-lean {0}",
                MX + " --verify-lean {proof} {0}", "", "")
    yield "row-words", Profile("lean-mxfp4-convert", case, ANCHORS["lean-mxfp4-convert"],
                               dict(certificate_verified=True, ok=True, live_coefficients=10560))

    for label, spec in PAIRS.items():
        yield label, Profile(spec.project, spec.case, spec.anchor, spec.expect)


PROFILES = dict(profiles())

def rejected_lab(folder, name, scratch, case, original):
    """Replay a second, faulty observation. The CLI checks ¬ Matches even when exiting 1."""
    path = case.files[0].removesuffix(".json") + "-bad.json"
    raw = bound_file(folder, path)
    bad = scratch / "Rejected.lean"
    files = [folder / path]
    report = invoke(folder, case.argv(case.emit, files, bad), 1, case.fault)
    checked = invoke(folder, case.argv(case.verify, files, bad), 1, case.fault)
    count, differences = LABS[name]
    if report != checked:
        raise Failure(f"rejected report changed during verification for {name}")
    expect_values(parse_json(checked, name), dict(lab=name, accepted=False, checks=count, differences=differences))
    result = bad.read_bytes()
    if result.count("theorem rejected : ¬ Matches sample := by decide +kernel".encode()) != 1:
        raise Failure(f"missing kernel rejection for {name}")
    invoke(folder, case.argv(case.verify, [folder / case.files[0]], bad), case.mismatch, case.reason)
    invoke(folder, case.argv(case.verify, files, original), case.mismatch, case.reason)
    # Exit 1 is the correct prediction for this sample. It is distinct from
    # a mismatch, which must return 2 even if the altered bytes still parse.
    refusal = replace(case, files=(path,), emit_status=1, verify_status=1)
    sub = scratch / "fault"
    sub.mkdir()
    pairs, replayed = file_checks(folder, refusal, files, [raw], sub, bad)
    if replayed != checked or bad.read_bytes() != result:
        raise Failure(f"rejected proof changed during relocation for {name}")
    return dict(path=path, sha256=sha(raw), proofSHA256=sha(result), source=result.decode(),
                differences=differences, exit=1, verified=1, inputs=pairs, truncated=case.mismatch,
                appendedSource=case.mismatch, wrongGoodProof=case.mismatch, wrongBadProof=case.mismatch)


def check_profile(root, pins, label, artifacts):
    profile = PROFILES[label]
    project, case = pins[profile.project], profile.case
    folder = root / project.name
    paths = [folder / path for path in case.files]
    data = [bound_file(folder, path) for path in case.files]
    with TemporaryDirectory(prefix="lf-profile-") as temp:
        scratch = Path(temp)
        proof = case.proof_path(scratch)
        output = invoke(folder, case.argv(case.emit, paths, proof), case.emit_status)
        if case.stdout:
            proof.write_bytes(output)
        if proof.is_symlink() or not proof.is_file() or proof.stat().st_size == 0:
            raise Failure(f"no fresh proof for {label}")
        source = proof.read_bytes()
        pairs, checked = file_checks(folder, case, paths, data, scratch, proof)
        expect_values(parse_json(checked if case.stdout else output, label), profile.expect)
        if label in ("encode", "produce", "queues"):
            measured = parse_json(data[1], case.files[1])
            expected = {"input": parse_json(data[0], case.files[0]), "observed": parse_json(output, label)}
            if not equal_json(measured, expected):
                raise Failure(f"{label} response differs from its captured output")
        if label in ("qwen", "qwen-wide"):
            expect_values(parse_json(checked, label), dict(**profile.expect, input_sha256=sha(data[0]),
                                                     source_sha256=sha(source)))
        count, dependency = kernel_audit(folder, scratch, source, profile.anchor)
        pair = None
        separate = {}
        if label in PAIRS:
            expect_values(parse_json(checked, label), profile.expect)
            spec = PAIRS[label]
            pair = check_pair(folder, spec, scratch, proof, pairs)
            for module in ("Peer", "Formatted", "Compact", "Reordered", "Refused"):
                separate[module + ".lean"] = module != "Refused"
            if related_paths(label, spec):
                pair["related"] = check_related(folder, scratch, label, spec, proof)
                for item in pair["related"]["items"]:
                    separate[item["proof"]] = item["issued"] == 0
        rejected = rejected_lab(folder, label, scratch, case, proof) if label in LABS else None
        if rejected:
            separate["Rejected.lean"] = False
        standalone = {}
        for file, positive in separate.items():
            # Each companion is compiled on its own, under a fixed module name.
            module = "Companion" if file.startswith("Related") else Path(file).stem
            args = (profile.anchor, dependency) if positive else ()
            standalone[file] = audit_one(folder, scratch, (scratch / file).read_bytes(), module, *args)
        # Only a proof freshly generated by the pinned issuer and verified on
        # the bad recording may supply data for the typed intervention.
        negative = (scratch / "Rejected.lean").read_bytes() if rejected else None
        step, tactic = control(label)
        text = include_observation(template(step, profile.anchor, tactic), negative)
        counterexample = control_audit(folder, scratch, step, profile.anchor, text)
        if artifacts is not None:
            out = artifacts / label
            out.mkdir()
            for filename in ("FactoryReplay.lean", "Audit.lean", "FactoryControl.lean", "ControlAudit.lean",
                             *separate, *(["FactoryContrast.lean", "ContrastAudit.lean"] if pair else []),
                             *(["FactoryRelated.lean", "RelatedAudit.lean"] if pair and "related" in pair else [])):
                (out / filename).write_bytes((scratch / filename).read_bytes())
    print(label, "verified", file=sys.stderr)
    return dict(label=label, project=project.name, revision=project.revision,
                inputs=pairs, control=counterexample, truncated=case.mismatch,
                commands=case.commands(), issued=case.emit_status, verified=0, stale=case.mismatch,
                appendedSource=case.mismatch, observation=profile.expect, rejection=rejected,
                proofSHA256=sha(source), theorems=count, leanchecker=True, dependency=dependency,
                **({"standalone": standalone} if standalone else {}), **({"pair": pair} if pair else {}))


def run(root, jobs, artifacts=None):
    pins = {project.name: project for project in read_lock()}
    if set(NEGATIVES) != set(LABS):
        raise Failure("missing faulty lab capture")
    group = sorted({p.project for p in PROFILES.values()})
    if artifacts is not None:
        artifacts.mkdir()
    for name in group:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks = [pool.submit(check_profile, root.resolve(), pins, label, artifacts) for label in PROFILES]
        rows = [task.result() for task in tasks]
    for name in group:
        check_revision(root / name, pins[name])
    return dict(toolchain=TOOLCHAIN, profiles=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path)
    args = parser.parse_args()
    if args.jobs < 1 or args.out.exists() or args.out.is_symlink():
        parser.error("use a positive job count and fresh output paths")
    try:
        data = run(args.root, args.jobs, args.artifacts)
        with args.out.open("x") as out:
            print(json.dumps(data, indent=2, sort_keys=True), file=out)
    except (Failure, OSError, subprocess.TimeoutExpired) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
