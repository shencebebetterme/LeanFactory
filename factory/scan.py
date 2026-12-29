"""Replay physical Parquet row selection through nested Arrow IPC writes."""
import argparse
import json
from pathlib import Path
import re
import tempfile

from .certificates import invoke, issue, sha
from .pair_cases import PAIRS
from .paired import bound_file, expect_values, wrap_certificate
from .projects import Failure, HERE, TOOLCHAIN, check_revision, command, parse_json, read_lock

SOURCES = {"groups": ("Scan", "import ParquetGroups"), "nested": ("Arrow", "import Arrow.NestedReport")}


def assemble(proofs: dict[str, bytes]) -> bytes:
    """Recover the very same two-project module from the individually audited replays."""
    bodies = []
    for prefix, header in SOURCES.values():
        for suffix in ("Good", "Alt", "Fault"):
            label = prefix + suffix
            imports, text = wrap_certificate(label, proofs[label])
            if imports != [header]:
                raise Failure(f"unexpected imports in {label}")
            bodies.append(text)
    if len(proofs) != len(bodies):
        raise Failure("unexpected proof in scan comparison")
    return "\n".join([*(h for _, h in SOURCES.values()), *bodies, ""]).encode()


def issue_samples(paths: dict[str, Path], scratch: Path) -> dict:
    parquet = bound_file(paths["lean-parquet"], "examples/groups.parquet")
    digest = sha(parquet)
    records, proofs = {}, {}
    for profile, (prefix, _) in SOURCES.items():
        spec = PAIRS[profile]
        folder = paths[spec.project]
        for suffix, case, expected in (("Good", spec.case, spec.expect), ("Alt", spec.second_case, spec.other),
                                        ("Fault", spec.negative, spec.failure)):
            label = prefix + suffix
            relative, = case.files
            raw = bound_file(folder, relative)
            trace = parse_json(raw, relative)
            if trace["source"]["sha256"] != digest:
                raise Failure(f"{relative} does not name the locked Parquet file")
            inputs = [folder / relative]
            cert = issue(folder, case, inputs, scratch / label).read_bytes()
            observation = invoke(folder, case.argv(case.reject, inputs, Path("unused")), case.verify_status)
            expect_values(parse_json(observation, relative), expected)
            proofs[label] = cert
            records[label] = dict(project=spec.project, source=relative, inputSHA256=sha(raw),
                                  proofSHA256=sha(cert), observation=expected)
    source = assemble(proofs)
    (scratch / "ScanCases.lean").write_bytes(source)
    return dict(inputs=records, parquetSHA256=digest, moduleSHA256=sha(source))


def generate(root: Path) -> dict:
    projects = {p.name: p for p in read_lock()}
    paths = {PAIRS[key].project: root.resolve() / PAIRS[key].project for key in SOURCES}
    for name, folder in paths.items():
        check_revision(folder, projects[name])
        command(folder, "lake", "build")
    with tempfile.TemporaryDirectory() as tmp:
        result = issue_samples(paths, Path(tmp))
        log = command(HERE, "./scripts/scan.sh", str(root.resolve()), tmp)
        audit = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
        if len(audit) != 1 or audit[0][0] != "2":
            raise Failure(f"missing nested scan proof audit\n{log}")
    for name, folder in paths.items():
        check_revision(folder, projects[name])
    return dict(toolchain=TOOLCHAIN, revisions={n: projects[n].revision for n in paths}, **result,
                proofSourceSHA256=sha((HERE / "examples/Scan.lean").read_bytes()),
                audit=dict(certificates=len(result["inputs"]), modules=2, theorems=int(audit[0][1])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = generate(args.root)
    with args.out.open("x") as handle:
        print(json.dumps(report, indent=2, sort_keys=True), file=handle)
