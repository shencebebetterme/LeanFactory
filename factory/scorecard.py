"""Validate the checked-in certificate and recapture reports before publishing a scope."""
from dataclasses import asdict, replace
from pathlib import Path
import re

from .anchors import ANCHORS
from .certificates import CASES, alternate, declaration, sha
from .controls import CONTROLS, RESULT_PROOFS, control_source, template
from .projects import HERE, TOOLCHAIN, Failure, command, read_lock, read_json
from .recapture import FILES, NAMES
from .profile_controls import control as profile_change, include_observation
from .profiles import LABS, PROFILES
from .scopes import EXTRA_SCOPES, SCOPES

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


def validate_dependency(name, dep, anchor):
    require(status(dep, **asdict(anchor)) and positive(dep["line"]) and
            re.fullmatch(r"[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*\.lean", dep["file"]) and
            isinstance(dep["ruleType"], str) and dep["ruleType"].strip() and
            all(isinstance(dep[key], str) and anchor.record in dep[key]
                for key in ("resultType", "witnessType")), name)


def validate_control(name, control, dep, step, source):
    require(status(control, target=step.target or dep["record"], leanchecker=True,
                   refuted=dep["witness"], resultRefuted=dep["result"],
                   sha256=sha(source.encode())) and
            control["target"] in dep["witnessType"] and control["target"] in dep["resultType"] and
            positive(control["theorems"]) and
            control["theorems"] >= 3 + step.extra.count("theorem "), name)


def validate_pairs(name, case, proof_sha, items):
    require(tuple(i["path"] for i in items) == case.files and len(set(case.files)) == len(items) > 0, name)
    seen = {proof_sha}
    for item in items:
        mutation = "pad header" if item["path"].endswith(".safetensors") else "append LF"
        require(status(item, originalProofOnAlternate=case.mismatch, alternateProofOnOriginal=case.mismatch,
                       mutation=mutation) and all(digest(item[k]) for k in
                       ("sha256", "alternateSHA256", "alternateProofSHA256")) and
                item["sha256"] != item["alternateSHA256"] and item["alternateProofSHA256"] not in seen,
                name + "/" + item["path"])
        seen.add(item["alternateProofSHA256"])


def evaluate(certs, live):
    pins = {p.name: p for p in read_lock()}
    require(pins.keys() == CASES.keys() == SCOPES.keys() == CONTROLS.keys() == RESULT_PROOFS.keys() == ANCHORS.keys()
            == FILES.keys(), "registries")
    proofs = rows(certs, list(pins))
    captures = rows(live, list(NAMES))
    for name, project in pins.items():
        r, case = proofs[name], CASES[name]
        dep, proof, items = r["dependency"], r["proof"], r["inputs"]
        require(status(r, revision=project.revision, verified=0, relocated=0, rejected=1,
                       appendedSource=case.mismatch, truncated=case.mismatch, mismatch=case.reason,
                       diagnostic=case.fault, commands=case.commands()), name)
        validate_dependency(name, dep, ANCHORS[name])
        control, step = r["control"], CONTROLS[name]
        validate_control(name, control, dep, step, control_source(name))
        require(positive(proof["theorems"]) and positive(proof["bytes"]) and
                proof["leanchecker"] is True and digest(proof["sha256"]), name)
        validate_pairs(name, case, proof["sha256"], items)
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
    proofs, captures = reports()
    more = additional(captures)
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
        paths = []
        for label, item in more.items():
            if item["project"] != name:
                continue
            locator = item["dependency"]
            files = [i["path"] for i in item["inputs"]]
            if item["rejection"]:
                files.append(item["rejection"]["path"])
            effect = profile_change(label)[0]
            paths.append(dict(fault=dict(en=effect.en, zh=effect.zh), label=label,
                              **asdict(EXTRA_SCOPES[label]), commands=item["commands"],
                              issued=item["issued"], verified=item["verified"], **locator,
                              inputs=[dict(path=f, url=blob+f) for f in files],
                              proofUrl=f"{blob}{locator['file']}#L{locator['line']}"))
        result[name]["profiles"] = paths
    return result


def validate_sources(root: Path):
    proofs, captures = reports()
    extra = additional(captures)
    for label, entry in extra.items():
        dep, profile = entry["dependency"], PROFILES[label]
        module = dep["file"].removesuffix(".lean").replace("/", ".")
        require(status(dep, **declaration(root / profile.project, module, profile.anchor)), label)
    count, faulty = 0, 0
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
        entries = [row] + [r for r in extra.values() if r["project"] == name]
        for item in (i for r in entries for i in r["inputs"]):
            raw = read(item["path"])
            require(sha(raw) == item["sha256"] and
                    sha(alternate(Path(item["path"]), raw)) == item["alternateSHA256"], name)
            count += 1
        for rejection in (r["rejection"] for r in entries[1:] if r["rejection"]):
            item, = rejection["inputs"]
            raw = read(item["path"])
            require(sha(raw) == item["sha256"] and
                    sha(alternate(Path(item["path"]), raw)) == item["alternateSHA256"], name)
            faulty += 1
        for path, expected in captures[name]["compared"].items():
            require(sha(read(path)) == expected, name + "/" + path)
    print(f"Verified {len(proofs) + len(extra)} certificate paths, {count} input bindings, "
          f"{faulty} additional fault recordings and {len(captures)} capture manifests")


def evaluate_profiles(report, captures):
    """Bind every additional profile to the pinned source comparison and expected policy."""
    pins = {p.name: p for p in read_lock()}
    require(EXTRA_SCOPES.keys() == PROFILES.keys(), "profile captions")
    entries = report["profiles"]
    require(report["toolchain"] == TOOLCHAIN and [r["label"] for r in entries] == list(PROFILES),
            "additional profiles")
    result = {}
    for row in entries:
        label = row["label"]
        profile = PROFILES[label]
        name, case, link = profile.project, profile.case, profile.anchor
        cap = captures[name]["compared"]
        dep = row["dependency"]
        require(status(row, project=name, revision=pins[name].revision, issued=case.emit_status, verified=0,
                       stale=case.mismatch, truncated=case.mismatch, appendedSource=case.mismatch, leanchecker=True,
                       commands=case.commands()), label)
        require(status(row["observation"], **profile.expect) and row["observation"].keys() == profile.expect.keys()
                and positive(row["theorems"]) and digest(row["proofSHA256"]), label)
        validate_dependency(label, dep, link)
        validate_pairs(label, case, row["proofSHA256"], row["inputs"])
        require(all(i["sha256"] == cap[i["path"]] for i in row["inputs"]), label)
        rejection = row["rejection"]
        if label in LABS:
            path = case.files[0].removesuffix(".json") + "-bad.json"
            validate_pairs(label, replace(case, files=(path,)), rejection["proofSHA256"], rejection["inputs"])
            require(status(rejection, exit=1, verified=1, path=path, sha256=cap[path], differences=LABS[label][1],
                           wrongGoodProof=case.mismatch, wrongBadProof=case.mismatch,
                           appendedSource=case.mismatch, truncated=case.mismatch) and
                    rejection["inputs"][0]["sha256"] == cap[path] and
                    sha(rejection["source"].encode()) == rejection["proofSHA256"] and
                    "-- input-sha256 " + cap[path] in rejection["source"] and
                    rejection["proofSHA256"] != row["proofSHA256"], label)
        else:
            require(rejection is None, label)
        step, tactic = profile_change(label)
        # This is a string comparison only. Never compile source read from a manifest.
        source = include_observation(template(step, link, tactic),
                                     rejection["source"].encode() if rejection else None)
        validate_control(label, row["control"], dep, step, source)
        result[label] = row
    return result


def additional(captures):
    try:
        return evaluate_profiles(read_json(HERE / "evidence/profiles.json"), captures)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Failure(f"malformed additional profiles: {exc}") from exc
