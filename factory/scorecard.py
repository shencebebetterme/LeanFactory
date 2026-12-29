"""Validate the checked-in certificate and recapture reports before publishing a scope."""
from dataclasses import asdict, replace
from pathlib import Path
import re

from . import peft
from .anchors import ANCHORS
from .certificates import CASES, alternate, declaration, sha
from .controls import CONTROLS, RESULT_PROOFS, control_source, template
from .projects import HERE, TOOLCHAIN, Failure, command, equal_json, read_lock, read_json
from .json_forms import FORMS, INVALID, encodings, malformed
from .pair_cases import PAIRS
from .observations import OBSERVATIONS
from .related import related_paths, signed_cases, survives
from .recapture import FILES, NAMES
from .profile_controls import control as profile_change, include_observation
from .profiles import LABS, PROFILES
from .scopes import EXTRA_SCOPES, PAIR_LIMITS, SCOPES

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
    return all(k in row and equal_json(row[k], v) for k, v in expected.items())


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
        if name == "lean-lora":
            files = {Path(i["path"]).name: i["sha256"] for i in items}
            require(status(control, oneBit=peft.describe(files)), name + "/oneBit")
            require(status(captures[name], peftGrid=peft.reference()[0]), name + "/peftGrid")
        cap = captures[name]
        require(cap["revision"] == project.revision and cap["dependency"] == dep and
                positive(cap["theorems"]) and digest(cap["proofSHA256"]) and
                cap["compared"].keys() == set(FILES[name]) and
                all(digest(d) for d in cap["compared"].values()), name)
        expected = {k for k, p in PAIRS.items() if p.project == name}
        require(cap.get("pairs", {}).keys() == expected and ("pairs" in cap) == bool(expected), name)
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
            if label in PAIRS:
                files.extend([PAIRS[label].second, PAIRS[label].bad])
            effect = profile_change(label)[0]
            paths.append(dict(fault=dict(en=effect.en, zh=effect.zh), label=label,
                              **asdict(EXTRA_SCOPES[label]), **pair_card(label, item), commands=item["commands"],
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
        peers = [r["pair"] for r in entries if "pair" in r]
        for item in (i for r in entries + peers for i in r["inputs"]):
            raw = read(item["path"])
            require(sha(raw) == item["sha256"] and
                    sha(alternate(Path(item["path"]), raw)) == item["alternateSHA256"], name)
            count += 1
        refusals = [r["rejection"] for r in entries[1:] if r["rejection"]]
        for rejection in refusals + [peer["fault"] for peer in peers]:
            item, = rejection["inputs"]
            raw = read(item["path"])
            require(sha(raw) == item["sha256"] and
                    sha(alternate(Path(item["path"]), raw)) == item["alternateSHA256"], name)
            faulty += 1
        for r in entries:
            if "pair" in r:
                check_json_sources(r["pair"], read(r["inputs"][0]["path"]))
        for path, expected in captures[name]["compared"].items():
            require(sha(read(path)) == expected, name + "/" + path)
    n = sum(len(x.get("standalone", {})) for x in extra.values())
    print(f"Verified {len(proofs) + len(extra)} certificate paths, {count} input bindings, "
          f"{faulty} original refusals, {len(OBSERVATIONS)} companion recordings, "
          f"{n} standalone replays and {len(captures)} capture manifests")


def check_json_sources(pair, raw):
    """Regenerate accepted and malformed variants from the actual Git input."""
    record = pair["encodings"]
    rows = record["replays"]
    blobs = encodings(raw)
    for style, i in zip(FORMS, (4, 8), strict=True):
        require(sha(blobs[style]) == rows[i]["inputSHA256"], "derived JSON " + style)
    for label, data in malformed(raw).items():
        require(sha(data) == record["malformed"][label]["sha256"], "invalid JSON " + label)
    return blobs


def validate_encodings(label, row, sources, inputs):
    record = row["pair"]["encodings"]
    rs = record["replays"]
    require(len(rs) == 9, label + " JSON comparisons")
    names = ("Original", *FORMS)
    # The diagonal binds A, compact A and reordered A to three independent proofs.
    diagonal = [rs[i] for i in (0, 4, 8)]
    require(status(diagonal[0], inputSHA256=row["inputs"][0]["sha256"], proofSHA256=row["proofSHA256"]),
            label + " encoding baseline")
    for d in diagonal[1:]:
        require(digest(d["inputSHA256"]) and digest(d["proofSHA256"]), label + " encoding digest")
        inputs.add(d["inputSHA256"])
        sources.add(d["proofSHA256"])
    require(len(inputs) == 8 and len(sources) == 9, label + " duplicate encoding")
    expected = [dict(input=src, proofFor=dst, exit=0 if i == j else 2,
                     inputSHA256=diagonal[i]["inputSHA256"], proofSHA256=diagonal[j]["proofSHA256"])
                for i, src in enumerate(names) for j, dst in enumerate(names)]
    require(equal_json(rs, expected), label + " encoding comparisons")
    bad = record["malformed"]
    require(set(bad) == set(INVALID), label + " malformed input list")
    for key, item in bad.items():
        require(digest(item["sha256"]) and item["sha256"] not in inputs
                and status(item, issue=2, verify=2, emitted=False), label + " malformed " + key)
        inputs.add(item["sha256"])


def validate_related(label, row, cap):
    spec, pair = PAIRS[label], row["pair"]
    cases = list(signed_cases(label, spec))
    require(("related" in pair) == bool(cases), label + " related recordings")
    if not cases:
        return []
    related = pair["related"]
    items = related["items"]
    require(len(items) == len(cases), label + " related recording count")
    audit = related["audit"]
    require(status(audit, leanchecker=True) and digest(audit["sha256"]) and
            positive(audit["theorems"]) and audit["theorems"] >= 2 * len(items), label + " related audit")
    names = [spec.first]
    hashes = [row["proofSHA256"]]
    verdicts = [0]
    captures = []
    for item, (ns, path, expected, holds) in zip(items, cases, strict=True):
        code = expected.status
        evidence = dict(path=path, sha256=cap[path], proofSHA256=item["proofSHA256"],
                        issued=code, verified=code, observation=expected.fields)
        require(digest(item["proofSHA256"]) and equal_json(item, dict(
            **evidence, proof=ns + ".lean", resultHolds=holds, routingRefuted=survives(label, path))),
            label + " mismatched companion " + path)
        names.append(path)
        hashes.append(item["proofSHA256"])
        verdicts.append(code)
        captures.append(evidence)
    count = len(names)
    require(len(set(hashes + [audit["sha256"], pair["proofSHA256"], pair["fault"]["proofSHA256"],
                              pair["contrast"]["sha256"]])) == count + 4 and
            len({cap[p] for p in [*names, spec.second, spec.bad]}) == count + 2, label + " reused capture")
    grid = [dict(input=a, proofFor=b, inputSHA256=cap[a], proofSHA256=hashes[j],
                 exit=verdicts[i] if i == j else 2)
            for i, a in enumerate(names) for j, b in enumerate(names)]
    require(equal_json(related["replays"], grid), label + " related cross-checks")
    return captures


def validate_standalone(label, row):
    expected = {}
    if label in LABS:
        expected["Rejected.lean"] = row["rejection"]["proofSHA256"], False
    if label in PAIRS:
        pair = row["pair"]
        expected["Peer.lean"] = pair["proofSHA256"], True
        expected["Refused.lean"] = pair["fault"]["proofSHA256"], False
        expected["Formatted.lean"] = row["inputs"][0]["alternateProofSHA256"], True
        for name, i in zip(FORMS, (4, 8), strict=True):
            expected[name + ".lean"] = pair["encodings"]["replays"][i]["proofSHA256"], True
        for entry in pair.get("related", {}).get("items", []):
            expected[entry["proof"]] = entry["proofSHA256"], entry["issued"] == 0
    actual = row.get("standalone", {})
    require(actual.keys() == expected.keys() and bool(expected) == ("standalone" in row) and
            len({value[0] for value in expected.values()}) == len(expected), label + " standalone set")
    for key, (checksum, linked) in expected.items():
        entry = actual[key]
        require(status(entry, sha256=checksum, dependencyChecked=linked, leanchecker=True)
                and positive(entry["theorems"]), label + " standalone " + key)
        if key == "Peer.lean":
            require(entry["theorems"] == row["pair"]["theorems"], label + " peer count")
        if key in ("Formatted.lean", "Compact.lean", "Reordered.lean"):
            require(entry["theorems"] == row["theorems"], label + " re-encoding count")


def validate_pair(label, row, capture):
    spec = PAIRS[label]
    pair = row["pair"]
    fault, contrast = pair["fault"], pair["contrast"]
    live = capture["pairs"][label]
    cap = capture["compared"]
    require(status(pair, leanchecker=True, originalOnPeer=2, peerOnOriginal=2,
                   truncated=2, appendedSource=2, issued=0, verified=0, commands=spec.second_case.commands())
            and positive(pair["theorems"]) and equal_json(pair["observation"], spec.other), label)
    validate_dependency(label, pair["dependency"], spec.anchor)
    require(equal_json(row["dependency"], pair["dependency"]), label + " same specialization")
    require(spec.refusal and status(contrast, leanchecker=True, record=spec.anchor.record,
                                   distinct=True, sameValue=True, compactValue=True, reorderedValue=True,
                                   rejection=True, resultRefuted=True)
            and positive(contrast["theorems"]) and contrast["theorems"] >= 10
            and digest(contrast["sha256"]), label + " contrast")
    expected = dict(path=spec.bad, command=spec.fault_command, commands=spec.negative.commands(), exit=1,
                    diagnostic=spec.diagnostic,
                    observation=spec.failure, sha256=cap[spec.bad], proofSHA256=fault["proofSHA256"])
    base = row["inputs"][0]
    formats = dict(Formatted=dict(inputSHA256=base["alternateSHA256"],
                                  proofSHA256=base["alternateProofSHA256"]))
    data = pair["encodings"]["replays"]
    require(len(data) == 9, label + " encoding count")
    for name, i in zip(FORMS, (4, 8), strict=True):
        formats[name] = {key: data[i][key] for key in ("inputSHA256", "proofSHA256")}
    captured = dict(first=row["proofSHA256"], second=pair["proofSHA256"], fault=expected,
                    contrastSHA256=contrast["sha256"], formats=formats)
    if other := validate_related(label, row, cap):
        captured["related"] = other
        captured["relatedSHA256"] = pair["related"]["audit"]["sha256"]
    require(equal_json(live, captured), label + " live inputs, certificates or comparison modules")
    require(status(fault, **expected, verified=1, issued=1, wrongOnGood=2, goodOnFault=2,
                   truncated=2, appendedSource=2), label + " refusal")
    sources, inputs = {contrast["sha256"]}, set()
    for evidence, case in [(row, spec.case), (pair, spec.second_case), (fault, spec.negative)]:
        validate_pairs(label, case, evidence["proofSHA256"], evidence["inputs"])
        item, = evidence["inputs"]
        require(digest(evidence["proofSHA256"]) and item["sha256"] == cap[item["path"]], label)
        sources.update([evidence["proofSHA256"], item["alternateProofSHA256"]])
        inputs.update([item["sha256"], item["alternateSHA256"]])
    require(len(sources) == 7 and len(inputs) == 6, label + " repeated digest")
    validate_encodings(label, row, sources, inputs)
    proofs = [row, pair, fault]
    names = [spec.first, spec.second, spec.bad]
    grid = [dict(input=src, proofFor=issuer, exit=(int(src == spec.bad) if src == issuer else 2),
                 inputSHA256=cap[src], proofSHA256=evidence["proofSHA256"])
            for src in names for issuer, evidence in zip(names, proofs, strict=True)]
    require(equal_json(pair.get("replays"), grid), label + " input and proof combinations")


def pair_card(label, row):
    """Pass only checked fields to the reader and catalog."""
    if label not in PAIRS:
        return {}
    spec, pair = PAIRS[label], row["pair"]
    return dict(pair=dict(peer=pair["commands"], fault=spec.negative.commands(), limits=asdict(PAIR_LIMITS[label]),
                          diagnostic=spec.diagnostic, observations=[
                              row["observation"], pair["observation"], pair["fault"]["observation"]]))


def evaluate_profiles(report, captures):
    """Bind every additional profile to the pinned source comparison and expected policy."""
    pins = {p.name: p for p in read_lock()}
    require(EXTRA_SCOPES.keys() == PROFILES.keys(), "profile captions")
    require(PAIR_LIMITS.keys() == PAIRS.keys(), "paired proof boundaries")
    require(set(OBSERVATIONS) == {(k, p) for k, spec in PAIRS.items() for p in related_paths(k, spec)}
            and all(type(v.status) is int and v.status in (0, 1) and v.fields and v.zh and v.en
                    for v in OBSERVATIONS.values()), "related input registry")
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
        require(("pair" in row) == (label in PAIRS), label)
        if label in PAIRS:
            validate_pair(label, row, captures[name])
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
        validate_standalone(label, row)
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
