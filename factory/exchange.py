"""Check Gloo exchanges against both the transport and expert-parallel models."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, read_lock

NAMES = ("lean-collectives", "lean-moe-routing")


def perturb(trace: dict, *, consistent: bool) -> tuple[dict, dict]:
    """Change one remote response at the receiver, optionally also at its source."""
    altered = deepcopy(trace)
    ranks = altered["ranks"]
    for i, sender in enumerate(ranks):
        src = sender["events"][1]
        for j, count in enumerate(src["send"]):
            if i == j or not count:
                continue
            dst = ranks[j]["events"][1]
            a, b = sum(src["send"][:j]), sum(dst["recv"][:i])
            old = src["input"][a]
            if dst["recv"][i] != count or dst["output"][b] != old:
                raise Failure("response does not match the original wire")
            dst["output"][b] = old + 1
            if consistent:
                src["input"][a] = old + 1
            return altered, dict(sender=sender["rank"], receiver=ranks[j]["rank"],
                                 inputIndex=a, outputIndex=b, before=old, after=old + 1)
    raise Failure("expected a remote expert response")


def run(folder: Path, args: list[str], expected: int) -> dict:
    proc = subprocess.run(args, cwd=folder, capture_output=True, text=True)
    if proc.returncode != expected:
        raise Failure(f"{args}: expected exit {expected}, got {proc.returncode}\n"
                      f"{proc.stdout}\n{proc.stderr}")
    return json.loads(proc.stdout)


def generate(root: Path) -> dict:
    root = root.resolve()
    pins = {p.name: p for p in read_lock()}
    for name in NAMES:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    comm, moe = (root / name for name in NAMES)
    path = moe / "examples/ep-transport.json"
    trace = json.loads(path.read_bytes())
    router = [".lake/build/bin/moe", "--ep", "examples/ep.json"]
    wire = [".lake/build/bin/collectives"]
    cases = {}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        certificates = []
        for case, status in [("observed", 0), ("receiverOnly", 1), ("bothEnds", 0)]:
            target = path
            if case != "observed":
                edited, delta = perturb(trace, consistent=case == "bothEnds")
                target = scratch / (case + ".json")
                target.write_text(json.dumps(edited))
            cases[case] = dict(collectives=run(comm, wire + [str(target)], status),
                               moe=run(moe, router + [str(target)], int(case != "observed")))
            for folder, cli in [(comm, wire), (moe, router)]:
                source = command(folder, cli[0], "--emit-lean", *cli[1:], str(target))
                # Scope each emitter's open directives and options. Nested namespaces
                # keep its definitions and theorem statements unchanged.
                header, body = source.split("\n", 1)
                if header != ("import Collectives" if folder == comm else "import Moe"):
                    raise Failure(f"unexpected certificate header: {header}")
                certificates.append(f"namespace {case}\n{body}\nend {case}\n")
        (scratch / "ExpertCase.lean").write_text(
            "import Collectives\nimport Moe\n" + "\n".join(certificates))
        log = command(HERE, "./scripts/exchange.sh", str(root), tmp)
        audit = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
        if len(audit) != 1 or audit[0][0] != "2":
            raise Failure(f"missing expert replay audit\n{log}")
    for name in NAMES:
        check_revision(root / name, pins[name])
    return dict(toolchain=TOOLCHAIN, revisions={n: pins[n].revision for n in NAMES},
                transportSHA256=hashlib.sha256(path.read_bytes()).hexdigest(),
                change=delta, cases=cases, audit=dict(modules=2, theorems=int(audit[0][1])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = generate(args.root)
    with args.out.open("x") as handle:
        print(json.dumps(report, indent=2, sort_keys=True), file=handle)
