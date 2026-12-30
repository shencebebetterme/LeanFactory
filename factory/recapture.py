"""Optional CPU and EVM recapture at the locked revisions. See evidence/SOURCES.md."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from . import peft
from .certificates import CASES, invoke, issue, kernel_audit, sha
from .comparisons import EXTRA, compare
from .industrial import BASELINE, STUDIES
from .pair_cases import PAIRS
from .paired import capture_pair
from .related import related_source
from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, equal_json, read_lock, read_json

# Preserve every acquisition target. Losing a secondary sample or swapping a
# failing witness for a second success must invalidate even the offline index.
PRIMARY = {
    "lean-collectives": (
        "examples/gloo.json", "examples/subgroup.json",
    ),
    "lean-resharding": (
        "examples/optimizer/adam.json", "examples/optimizer/differential.json",
        "examples/optimizer/positional.json",
    ),
    "lean-seq-packing": (
        "examples/measured/bad-backward.json", "examples/measured/ddp.json", "examples/measured/empty.json",
        "examples/measured/local-mean.json", "examples/measured/tail.json",
    ),
    "lean-moe-routing": (
        "examples/ep-equal-bad.json", "examples/ep-equal-transport.json", "examples/ep-equal.json",
        "examples/ep-transport-bad.json", "examples/ep-transport.json", "examples/ep.json",
    ),
    "lean-erc-vaults": (
        "examples/accrual.evm.json", "examples/proofs/accrual.lean",
    ),
    "lean-reorg": (
        "examples/before-revert.json", "examples/fork-replay.json", "examples/missing-backfill.json",
    ),
    "lean-parquet": (
        "examples/datafusion-safe.json", "examples/datafusion-unsafe.json",
    ),
    "lean-stablehlo": (
        "examples/profile/aligned-mlir.lean", "examples/profile/dense-mlir.lean",
        "examples/profile/export.mlir",
    ),
    "lean-apache-arrow": (
        "examples/wine-writeback.json",
    ),
    "lean-ai-labs": (
        "examples/autodiff.json", "examples/bad-gradient.json",
        *(f"examples/observations/Mini{lab}{suffix}.json"
          for lab in ("GPU", "Tensor", "Float", "Compiler", "Collectives", "Attention", "KVCache")
          for suffix in ("", "-bad")),
    ),
}
FILES = {**PRIMARY, **EXTRA, **{name: (BASELINE,) for name in STUDIES}}
for spec in PAIRS.values():
    FILES[spec.project] += spec.files
CORE = tuple(PRIMARY)
NAMES = tuple(FILES)


def recapture(root, venvs, project):
    name = project.name
    folder = root / name
    check_revision(folder, project)
    command(folder, "lake", "build")
    python = str(venvs / name / ".venv/bin/python")
    compared = {}

    def match(relative, raw):
        path = folder / relative
        if (path.is_symlink() or not path.resolve().is_relative_to(folder.resolve())
                or raw != invoke(folder, ["git", "show", "HEAD:" + relative])
                or raw != path.read_bytes()):
            raise Failure(f"{name}: capture differs at {relative}")
        compared[relative] = sha(raw)

    def rerun(*argv, status=0, signal=""):
        return invoke(folder, [str(a) for a in argv], status, signal)

    with TemporaryDirectory(prefix="lf-source-") as tmp:
        work = Path(tmp)
        case = CASES[name]
        proof = None
        extra = {}
        if name in EXTRA:
            compare(folder, venvs, work, match)
            if name == "lean-lora":
                grid = invoke(HERE, [python, "-m", "factory.peft_torch", str(work / "peft/conv1d")])
                extra["peftGrid"] = peft.compare_grid(grid)
        elif name == "lean-collectives":
            for label, flags in [("gloo", []), ("subgroup", ["--ranks", "4", "--subgroup", "--repeat", "2"])]:
                target = work / f"{label}.json"
                rerun(python, "scripts/gloo.py", *flags, "--export", target)
                match("examples/" + target.name, target.read_bytes())
        elif name == "lean-moe-routing":
            rerun(python, "scripts/gloo.py", "--export", work)
            for path in sorted((folder / "examples").glob("ep*.json")):
                match("examples/" + path.name, (work / path.name).read_bytes())
        elif name == "lean-seq-packing":
            rerun(python, "scripts/capture_ddp.py", "--out", work)
            for m in ("ddp", "tail", "empty", "local-mean", "bad-backward"):
                match(f"examples/measured/{m}.json", (work / f"measured/{m}.json").read_bytes())
        elif name == "lean-resharding":
            # The project compares its JSON bytes in memory before it prints this summary.
            rerun(python, "scripts/optimizer_capture.py", signal="7 equal continuations and 5 divergent")
            for m in ("adam", "positional", "differential"):
                path = f"examples/optimizer/{m}.json"
                match(path, (folder / path).read_bytes())
        elif name == "lean-reorg":
            for m in ("before-revert", "fork-replay", "missing-backfill"):
                match(f"examples/{m}.json", rerun("node", "scripts/capture.mjs", m))
        elif name == "lean-erc-vaults":
            # run.mjs already compares the acquired log and proof against both pinned files.
            rerun("node", "tests/accrual/run.mjs", signal="125 ERC-4626 checkpoints, 21 reverted")
            for path in ("examples/accrual.evm.json", "examples/proofs/accrual.lean"):
                match(path, (folder / path).read_bytes())
        elif name == "lean-ai-labs":
            rerun(python, "tests/capture_torch.py", "--out", work / "examples", signal="338 backward passes")
            rerun(python, "tests/capture_experiments.py", "--out", work / "examples/observations",
                  signal="14 CPU observations")
            for path in PRIMARY[name]:
                match(path, (work / path).read_bytes())
        elif name == "lean-stablehlo":
            rerun(python, "tests/profile_differential.py", signal="16 exact CPU outputs, 102 guard failures")
            mlir = work / "export.mlir"
            mlir.write_bytes(rerun(python, "tools/profile_export.py"))
            match("examples/profile/export.mlir", mlir.read_bytes())
            runner = [python, "tools/check_profile.py", "--mlir", mlir]
            for label, code in (("aligned", 0), ("dense", 1)):
                path = "examples/profile/" + label
                target = work / (label + ".lean")
                target.write_bytes(rerun(*runner, "--emit-lean", path + ".json", status=code))
                match(path + "-mlir.lean", target.read_bytes())
                rerun(*runner, "--verify-lean", target, path + ".json", status=code,
                      signal='"mlir_checked": true')
            proof = work / "aligned.lean"
        elif name == "lean-parquet":
            for label, code, toggle in (("safe", 0, "off"), ("unsafe", 1, "on")):
                plan = f"examples/datafusion-{label}.json"
                target = work / f"{label}.lean"
                target.write_bytes(rerun(".lake/build/bin/parquet-prune", "--emit-lean", plan, status=code))
                report = json.loads(rerun(python, "scripts/verify.py", plan, target,
                                          "--parquet", "examples/midnight.parquet",
                                          "--datafusion", "time32-eq-" + toggle, status=code))
                if (report.get("verified") is not True or report["report"]["accepted"] is not (code == 0)
                        or report["report"]["lost"] != ([[0, 1]] if code else [])):
                    raise Failure("DataFusion midnight replay disagrees with row positions")
                match(plan, (folder / plan).read_bytes())
            proof = work / "safe.lean"
        elif name == "lean-apache-arrow":
            wine = work / "wine"
            match("examples/wine-writeback.json",
                  rerun(python, "scripts/inference_demo.py", "--certify", "--output", wine))
            for mode, code in (("aligned", 0), ("stale", 1)):
                bundle = wine / ("proof-" + mode)
                def check_order(order, status, signal=""):
                    candidates = [arg for i in order for arg in ("--candidate", wine / f"{mode}-{i}.parquet")]
                    return rerun(python, "scripts/verify_keyed.py", bundle / "snapshot.json",
                                 bundle / "Proof.lean", "--expected", wine / "expected.parquet",
                                 *candidates, "--id", "sample_id", "--column", "label",
                                 "--candidate-column", "prediction", "--batch-size", "19",
                                 "--take", bundle / "order.arrow", status=status, signal=signal)
                # Workers finish in order 2, 0, 1. Sorting filenames is a real substitution.
                check_order((0, 1, 2), 2, "source mismatch")
                report = json.loads(check_order((2, 0, 1), code))
                if report.get("verified") is not True or report["diff"]["mismatch_count"] != 90 * code:
                    raise Failure("Arrow writeback differs from its replay")
            proof = wine / "proof-aligned/Proof.lean"
        elif name not in STUDIES:
            raise Failure("missing recapture implementation")
        pairs = {}
        for label, spec in PAIRS.items():
            if spec.project == name:
                manifest, proofs = capture_pair(folder, venvs, work, label, spec, match)
                if proofs:
                    manifest["relatedSHA256"] = sha(related_source(label, spec, proofs).encode())
                pairs[label] = manifest
        if name in STUDIES:
            # The four files come from one run. Issue on the newly acquired
            # baseline, and compare the input both before and after replay.
            label = name.removeprefix("lean-")
            fresh = work / label / "fresh" / Path(BASELINE).name
            match(BASELINE, fresh.read_bytes())
            proof = issue(folder, case, [fresh], work / "emit")
            match(BASELINE, fresh.read_bytes())
        if proof is None:
            proof = issue(folder, case, [folder / path for path in case.files], work / "emit")
        if compared.keys() != set(FILES[name]) or len(compared) != len(FILES[name]):
            raise Failure(f"incomplete comparisons for {name}")
        source = proof.read_bytes()
        count, dependency = kernel_audit(folder, work, source)
    check_revision(folder, project)
    print(name, "recaptured", file=sys.stderr)
    return dict(name=name, revision=project.revision, compared=compared,
                proofSHA256=sha(source), theorems=count, dependency=dependency,
                **extra, **({"pairs": pairs} if pairs else {}))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--venvs", type=Path, help="alternate parent of project-specific Python environments")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--jobs", type=int, default=2)
    scope = cli.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="include all comparisons and the Qwen CPU run")
    scope.add_argument("--industrial", action="store_true", help="only the industrial recording studies")
    scope.add_argument("--project", action="append", choices=NAMES,
                       help="only recapture this project, repeat to select several")
    cli.add_argument("--check", action="store_true", help="require the committed results for this selection")
    args = cli.parse_args()
    if args.jobs < 1 or args.out.exists() or args.out.is_symlink():
        cli.error("use positive --jobs and a fresh output file")
    root = args.root.resolve()
    venvs = (args.venvs or root).resolve()
    os.environ.update(JAX_PLATFORMS="cpu", PYTHONOPTIMIZE="0", OMP_NUM_THREADS="1",
                      OPENBLAS_NUM_THREADS="1", GLOO_SOCKET_IFNAME="lo")
    projects = {p.name: p for p in read_lock()}
    names = NAMES if args.all else CORE
    selected = STUDIES if args.industrial else args.project
    if selected:
        names = tuple(name for name in NAMES if name in selected)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = [pool.submit(recapture, root, venvs, projects[name]) for name in names]
        result = dict(toolchain=TOOLCHAIN, projects=[job.result() for job in jobs])
    if args.check:
        expected = read_json(HERE / "evidence/recapture.json")
        expected["projects"] = [r for r in expected["projects"] if r["name"] in names]
        if not equal_json(expected, result):
            raise Failure("fresh replays differ from the checked-in capture report")
    with args.out.open("x") as out:
        print(json.dumps(result, indent=2, sort_keys=True), file=out)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, ValueError, KeyError) as exc:
        sys.exit(f"error: {exc}")
