"""Check Gloo exchanges against both the transport and expert-parallel models."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from .certificates import sha
from .paired import bound_file, wrap_certificate
from .projects import equal_json, parse_json, HERE, TOOLCHAIN, Failure, check_revision, command, read_lock, read_json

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


def verified_source(folder: Path, scratch: Path, case: str, model: Path, trace: Path,
                    verdict: dict, *, transport: bool) -> tuple[str, str]:
    """Check the exact emission with the project's independent decoder before combining it."""
    proof = scratch / (case + ("Wire.lean" if transport else "Expert.lean"))
    if transport:
        emit = [".lake/build/bin/collectives", "--emit-lean", str(trace)]
        verify = ["python3", "scripts/verify.py", str(trace), str(proof)]
        status = int(not verdict["valid"])
    else:
        emit = [".lake/build/bin/moe", "--emit-lean", "--ep", str(model), str(trace)]
        expect = "accept" if verdict["valid"] else "reject"
        verify = ["python3", "scripts/verify_ep.py", str(model), str(trace), str(proof),
                  "--expect", expect]
        status = 0
    source = subprocess.run(emit, cwd=folder, capture_output=True, check=True).stdout
    proof.write_bytes(source)
    checked = run(folder, verify, status)
    if (checked.get("verified") is not True or
            (transport and checked != dict(verdict, verified=True)) or
            (not transport and checked.get("verdict") != expect)):
        raise Failure(f"verification disagrees with {case}: {checked}")
    header, body = source.decode("utf8").split("\n", 1)
    if header != ("import Collectives" if transport else "import Moe"):
        raise Failure(f"unexpected certificate header: {header}")
    return f"namespace {case}\n{body}\nend {case}\n", hashlib.sha256(source).hexdigest()


def verify_workers(comm: Path, moe: Path, scratch: Path) -> dict:
    """Independently issue both claims on each measured Gloo capture."""
    records, declarations = {}, []
    for name, file, expected in (
        ("two", "workers", None), ("empty", "workers-alt", None),
        ("wrongRead", "workers-bad", "worker_input"), ("wrongWrite", "workers-output-bad", "worker_output"),
        ("four", "extended/redistributed", None),
    ):
        relative = "examples/" + file + ".json"
        raw = bound_file(moe, relative)
        wire = parse_json(raw, relative)["transport"]
        path = scratch / (name + ".json")
        path.write_bytes(json.dumps(wire, separators=(",", ":"), sort_keys=True).encode())
        delivery = run(comm, [".lake/build/bin/collectives", str(path)], 0)
        source, digest = verified_source(comm, scratch, name, path, path, delivery, transport=True)
        declarations.append(source)
        proof = scratch / (name + "Layer.lean")
        cli = ["python3", "-S", "scripts/workers.py", relative]
        status = int(expected is not None)
        report = run(moe, [*cli, "--write", str(proof)], status)
        fresh = proof.read_bytes()
        repeated = run(moe, [*cli, "--verify", str(proof)], status)
        if (not equal_json(repeated, report) or report["error"] != expected or report["accepted"] is not (not status)
                or proof.read_bytes() != fresh or report["proof_sha256"] != sha(fresh)
                or report["input_sha256"] != sha(raw)):
            raise Failure(f"worker verdict disagrees for {name}")
        imports, layer = wrap_certificate(name, fresh)
        if imports != ["import Moe.Workers"]:
            raise Failure(f"unexpected worker proof imports for {name}")
        declarations.append(layer)
        records[name] = dict(source=relative, model=report, collectives=delivery,
                              transportSHA256=sha(path.read_bytes()), wireProofSHA256=digest)
    (scratch / "WorkerCase.lean").write_text("import Collectives\nimport Moe.Workers\n" +
                                             "\n".join(declarations))
    return records


def generate(root: Path) -> dict:
    root = root.resolve()
    pins = {p.name: p for p in read_lock()}
    for name in NAMES:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    comm, moe = (root / name for name in NAMES)
    samples = moe / "examples"
    path = samples / "ep-transport.json"
    trace = read_json(path)
    cases = {}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        certificates = []
        changes = {}
        for case, wire_status, expert_status in [
                ("observed", 0, 0), ("receiverOnly", 1, 1), ("bothEnds", 0, 1),
                ("equalValues", 0, 0), ("swappedIDs", 0, 1)]:
            model, target = samples / "ep.json", path
            if case in ("receiverOnly", "bothEnds"):
                edited, changes[case] = perturb(trace, consistent=case == "bothEnds")
                target = scratch / (case + ".json")
                target.write_bytes(json.dumps(edited, separators=(",", ":")).encode())
            elif case in ("equalValues", "swappedIDs"):
                model = samples / ("ep-equal.json" if case == "equalValues" else "ep-equal-bad.json")
                target = samples / "ep-equal-transport.json"
            delivery = run(comm, [".lake/build/bin/collectives", str(target)], wire_status)
            expert = run(moe, [".lake/build/bin/moe", "--ep", str(model), str(target)], expert_status)
            digests = {}
            for key, folder, verdict in (("wire", comm, delivery), ("expert", moe, expert)):
                source, digests[key] = verified_source(folder, scratch, case, model, target, verdict,
                                                       transport=folder == comm)
                certificates.append(source)
            cases[case] = dict(collectives=delivery, moe=expert, proofSHA256=digests,
                               modelSHA256=hashlib.sha256(model.read_bytes()).hexdigest(),
                               transportSHA256=hashlib.sha256(target.read_bytes()).hexdigest())
        if changes["bothEnds"] != changes["receiverOnly"]:
            raise Failure("changed different response slots")
        (scratch / "ExpertCase.lean").write_text(
            "import Collectives\nimport Moe\n" + "\n".join(certificates))
        workers = verify_workers(comm, moe, scratch)
        log = command(HERE, "./scripts/exchange.sh", str(root), tmp)
        audit = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
        if len(audit) != 1 or audit[0][0] != "4":
            raise Failure(f"missing expert replay audit\n{log}")
    for name in NAMES:
        check_revision(root / name, pins[name])
    return dict(toolchain=TOOLCHAIN, revisions={n: pins[n].revision for n in NAMES},
                transportSHA256=cases["observed"]["transportSHA256"],
                change=changes["bothEnds"], cases=cases,
                workers=workers, audit=dict(modules=4, certificates=len(certificates) + len(workers) * 2,
                                           theorems=int(audit[0][1])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = generate(args.root)
    with args.out.open("x") as handle:
        print(json.dumps(report, indent=2, sort_keys=True), file=handle)
