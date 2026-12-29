"""Validate the checked-in certificate and recapture reports before publishing a scope."""
from dataclasses import asdict
from pathlib import Path
import re

from .anchors import ANCHORS
from .certificates import CASES, alternate, declaration, sha
from .controls import CONTROLS, control_source
from .projects import HERE, TOOLCHAIN, Failure, command, read_lock, read_json
from .recapture import FILES, NAMES
from .scopes import SCOPES

# The recaptures below exercise a file-backed variant of the offline example.
OTHER_INPUTS = {"lean-apache-arrow", "lean-stablehlo", "lean-parquet"}


def require(condition, context):
    if not condition:
        raise Failure(f"invalid certificate evidence for {context}")


def positive(x):
    return type(x) is int and x > 0


def digest(s):
    return isinstance(s, str) and bool(re.fullmatch(r"[a-f0-9]{64}", s))


def rows(report, names):
    require(report["toolchain"] == TOOLCHAIN and [p["name"] for p in report["projects"]] == names,
            "toolchain, order or project set")
    return {p["name"]: p for p in report["projects"]}


def status(row, **expected):
    return all(type(row[k]) is type(v) and row[k] == v for k, v in expected.items())


def evaluate(certs, live):
    pins = {p.name: p for p in read_lock()}
    require(pins.keys() == CASES.keys() == SCOPES.keys() == CONTROLS.keys() == ANCHORS.keys()
            == FILES.keys(), "registries")
    proofs = rows(certs, list(pins))
    captures = rows(live, list(NAMES))
    for name, project in pins.items():
        r, case = proofs[name], CASES[name]
        dep, proof, items = r["dependency"], r["proof"], r["inputs"]
        require(status(r, revision=project.revision, verified=0, relocated=0, rejected=1,
                       appendedSource=case.mismatch, truncated=case.mismatch, mismatch=case.reason,
                       diagnostic=case.fault, commands=case.commands()), name)
        require(status(dep, **asdict(ANCHORS[name])) and positive(dep["line"]) and
                re.fullmatch(r"[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*\.lean", dep["file"]), name)
        require(all(isinstance(dep[k], str) and dep["record"] in dep[k]
                    for k in ("resultType", "witnessType")), name)
        control, step = r["control"], CONTROLS[name]
        require(status(control, target=step.target or dep["record"], leanchecker=True,
                       refuted=dep["witness"], sha256=sha(control_source(name).encode())) and
                control["target"] in dep["witnessType"] and positive(control["theorems"]) and
                control["theorems"] >= 2 + bool(step.extra), name)
        require(positive(proof["theorems"]) and positive(proof["bytes"]) and
                proof["leanchecker"] is True and digest(proof["sha256"]), name)
        require(tuple(i["path"] for i in items) == case.files and len(set(case.files)) == len(items) > 0, name)
        seen = {proof["sha256"]}
        for item in items:
            mutation = "pad header" if item["path"].endswith(".safetensors") else "append LF"
            require(status(item, originalProofOnAlternate=case.mismatch, alternateProofOnOriginal=case.mismatch,
                           mutation=mutation) and all(digest(item[k]) for k in
                           ("sha256", "alternateSHA256", "alternateProofSHA256")) and
                    item["sha256"] != item["alternateSHA256"] and item["alternateProofSHA256"] not in seen,
                    name + "/" + item["path"])
            seen.add(item["alternateProofSHA256"])
        cap = captures[name]
        require(cap["revision"] == project.revision and cap["dependency"] == dep and
                positive(cap["theorems"]) and digest(cap["proofSHA256"]) and
                cap["compared"].keys() == set(FILES[name]) and
                all(digest(d) for d in cap["compared"].values()), name)
        same = name not in OTHER_INPUTS
        require((cap["proofSHA256"] == proof["sha256"]) == same and
                (not same or cap["theorems"] == proof["theorems"]), name)
        for item in items:
            if item["path"] in cap["compared"]:
                require(cap["compared"][item["path"]] == item["sha256"], name)
    return proofs, captures


def reports():
    try:
        return evaluate(*(read_json(HERE / "evidence" / file)
                          for file in ("certificates.json", "recapture.json")))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Failure(f"malformed certificate evidence: {exc}") from exc


def certificates():
    proofs, _ = reports()
    result = {}
    for project in read_lock():
        name = project.name
        row = proofs[name]
        blob = f"{project.url}/blob/{project.revision}/"
        dep = row["dependency"]
        step, control = CONTROLS[name], row["control"]
        result[name] = dict(**asdict(SCOPES[name]), **dep, commands=row["commands"],
                            fault=dict(en=step.en, zh=step.zh, edit=step.edit.replace("@", control["target"])),
                            theorems=row["proof"]["theorems"],
                            inputs=[dict(path=i["path"], url=blob + i["path"]) for i in row["inputs"]],
                            proofUrl=f"{blob}{dep['file']}#L{dep['line']}")
    return result


def validate_sources(root: Path):
    proofs, captures = reports()
    count = 0
    for name, row in proofs.items():
        folder, dep = root / name, row["dependency"]
        module = dep["file"].removesuffix(".lean").replace("/", ".")
        require(status(dep, **declaration(folder, module, ANCHORS[name])), name)
        def read(path):
            file = folder / path
            require(not file.is_symlink() and file.is_file() and file.resolve().is_relative_to(folder.resolve())
                    and ".." not in Path(path).parts and not Path(path).is_absolute(), name)
            command(folder, "git", "ls-files", "--error-unmatch", "--", path)
            return file.read_bytes()
        for item in row["inputs"]:
            raw = read(item["path"])
            require(sha(raw) == item["sha256"] and
                    sha(alternate(Path(item["path"]), raw)) == item["alternateSHA256"], name)
            count += 1
        for path, expected in captures[name]["compared"].items():
            require(sha(read(path)) == expected, name + "/" + path)
    print(f"Verified {len(proofs)} certificate rules, {count} inputs and {len(captures)} capture manifests")
