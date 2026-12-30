"""Replay pinned source exports through their original importers and the common intake."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from . import intake
from .certificates import sha
from .paired import bound_file
from .projects import HERE, Failure, check_revision, command, equal_json, read_json, read_lock


# Input paths are relative to the pinned examples directory. The placeholder
# denotes an exclusive output file. No command is read from an export.
RECIPES = {
    "ai-metering": ("export", {
        "good": ("source/good", "@"),
        "reopened": ("source/reopened", "@"),
        "combined": ("source/good", "@", "--then", "source/reopened"),
        "bad": ("source/bad", "@"),
    }),
    "nccl-trace": ("project", {"bad": ("recorder", "@")}),
    "cctp": ("from_logs", {
        key: ("raw/good.calls.json", f"raw/{key}.journal.json", "@") for key in ("good", "bad")
    }),
    "async-nav": ("from_calls", {
        "good": ("raw/good.calls.json", "@"),
        "bad": ("raw/good.calls.json", "@", "--latest"),
    }),
}


def source_files(folder, recipes):
    names = set()
    for args in recipes.values():
        for item in args:
            if item == "@" or item.startswith("--"):
                continue
            location = folder / "examples" / item
            paths = list(location.iterdir()) if location.is_dir() else [location]
            if not paths:
                raise Failure(f"empty export at {item}")
            names.update(p.relative_to(folder).as_posix() for p in paths)
    return {p: sha(bound_file(folder, p)) for p in sorted(names)}


def check_windows(documents, observations):
    """No request deduplication at a billing boundary. Verify both sides of the cut."""
    left, right, both = (documents[key] for key in ("good", "reopened", "combined"))
    for key in ("schema", "retail", "provider"):
        if not (equal_json(left[key], right[key]) and equal_json(left[key], both[key])):
            raise Failure(f"changed {key} between billing windows")
    for key in ("attempts", "ledger", "statement"):
        if not equal_json(both[key], left[key] + right[key]):
            raise Failure(f"lost or reordered {key} at billing boundary")
    conflict = observations["combined"]["conflict"]
    first, second = left["attempts"][-1], right["attempts"][0]
    expected = dict(earlierAttempt=first["id"], earlierIndex=len(left["attempts"]) - 1,
                    laterAttempt=second["id"], laterIndex=len(left["attempts"]), rule="retryAfterDelivery")
    if (not equal_json(conflict, expected) or first["delivered"] is not True
            or first["request"] != second["request"]
            or not any(row["attempt"] == second["id"] and row["request"] == first["request"]
                       and row["amount"] > 0 for row in right["ledger"])):
        raise Failure("missing cross-window charge after delivery")
    return dict(request=first["request"], **conflict)


def replay(root, out):
    projects = {p.name: p for p in read_lock()}
    readback = read_json(HERE / "evidence/readback.json")
    summary = {}
    for label, (script, recipes) in RECIPES.items():
        project = projects["lean-" + label]
        folder = root / project.name
        check_revision(folder, project)
        raw = source_files(folder, recipes)
        work = out / label
        work.mkdir()
        traces, observations = {}, {}
        for name, args in recipes.items():
            dest = work / (name + ".json")
            expanded = [str(dest) if x == "@" else x for x in args]
            command(folder / "examples", sys.executable, "-EBS", "../scripts/" + script + ".py", *expanded)
            if name in ("good", "bad") and dest.read_bytes() != bound_file(folder, "examples/" + dest.name):
                raise Failure(f"export differs from captured {label}/{name}")
            traces[name] = dest
        proofs = work / "proofs"
        proofs.mkdir()
        report = intake.run(root, label, list(traces.values()), proofs)
        pinned = {item["path"]: item for item in readback[label]["inputs"]}
        records = {}
        for index, (name, row) in enumerate(zip(traces, report["records"], strict=True), 1):
            proof = row["files"]["Replay.lean"]
            outcome = "refuted" if name in ("combined", "bad") else "accepted"
            if row["outcome"] != outcome or row["equalityAxioms"] != [] or row["leanchecker"] is not True:
                raise Failure(f"unexpected verdict or readback in {label}/{name}")
            if name in ("good", "bad"):
                ref = pinned["examples/" + name + ".json"]
                if ref["inputSHA256"] != row["inputSHA256"] or ref["proofSHA256"] != proof:
                    raise Failure(f"unexpected compiled proof in {label}/{name}")
            observations[name] = row["observation"]
            records[name] = dict(record=f"R{index}", outcome=outcome, inputSHA256=row["inputSHA256"],
                                 proofSHA256=proof)
        result = dict(project=project.name, revision=project.revision, sources=raw, records=records)
        if label == "ai-metering":
            result["crossWindow"] = check_windows({k: read_json(p) for k, p in traces.items()}, observations)
        if raw != source_files(folder, recipes):
            raise Failure(f"source files changed during {label} replay")
        summary[label] = result
    (out / "summary.json").write_bytes(intake.encode(summary))
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of the pinned projects")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="a fresh directory")
    mode.add_argument("--verify", type=Path, help="replay and compare the entire supplied directory as data")
    args = parser.parse_args(argv)
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error("choose a fresh output directory")
    try:
        with TemporaryDirectory(prefix="lf-exports-", dir=args.out.parent if args.out else None) as tmp:
            work = Path(tmp).resolve()
            summary = replay(args.root.resolve(), work)
            if args.verify:
                intake.compare(work, args.verify)
            else:
                args.out.mkdir(mode=0o700)
                for name in (*summary, "summary.json"):
                    (work / name).rename(args.out / name)
        print("Checked", sum(len(s["sources"]) for s in summary.values()), "source files and",
              sum(len(s["records"]) for s in summary.values()), "certificates, including two billing periods.")
        return 0
    except (Failure, OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError) as exc:
        print(f"exports failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
