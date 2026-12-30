"""Package a complete local replay or compare its ZIP without executing submitted proofs."""
import argparse
import base64
import io
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import branch, joins
from .anchors import ANCHORS
from .certificates import audit_source, dependency_check, invoke, sha
from .controls import CONTROLS, intervention_check
from .profile_controls import control
from .profiles import PROFILES, LABS
from .json_forms import FORMS
from .pair_cases import PAIRS
from .observations import OBSERVATIONS
from .related import related_source, related_audit
from .crosscheck import recordings
from .paired import contrast_source, contrast_audit
from .projects import HERE, Failure, check_revision, command, read_lock
from .scan import SOURCES, assemble
from .scorecard import additional, certificates, check_json_sources, reports


READER = HERE / "reader"
RECORDS = ("coverage", "examples", "certificates", "profiles", "handoff", "gallery",
           "settlement", "exchange", "scan", "branch", "reorg", "implementation", "rollout", "credit")


def relative(path: str):
    if not Path(path).parts or Path(path).as_posix() != path or Path(path).is_absolute() or ".." in Path(path).parts or "\\" in path:
        raise Failure(f"invalid relative path {path!r}")


def checked(root: Path, path: str, digest: str) -> bytes:
    relative(path)
    file = root / path
    if not file.is_file() or file.resolve() != root.resolve() / path:
        raise Failure(f"expected a regular file at {file}")
    raw = file.read_bytes()
    if sha(raw) != digest:
        raise Failure(f"bytes differ at {file}")
    return raw


def modules(name, label, evidence):
    if label == "primary":
        anchor, step = ANCHORS[name], CONTROLS[name]
        digest = evidence["proof"]["sha256"]
    else:
        anchor, step = PROFILES[label].anchor, control(label)[0]
        digest = evidence["proofSHA256"]
    yield "FactoryReplay.lean", digest
    yield "FactoryControl.lean", evidence["control"]["sha256"]
    yield "Audit.lean", sha(audit_source("FactoryReplay", dependency_check(anchor)).encode())
    yield "ControlAudit.lean", sha(audit_source("FactoryControl", intervention_check(step, anchor)).encode())
    if evidence.get("rejection"):
        yield "Rejected.lean", evidence["rejection"]["proofSHA256"]
    if label in PAIRS:
        pair = evidence["pair"]
        yield "Peer.lean", pair["proofSHA256"]
        yield "Formatted.lean", evidence["inputs"][0]["alternateProofSHA256"]
        yield "Refused.lean", pair["fault"]["proofSHA256"]
        yield "FactoryContrast.lean", pair["contrast"]["sha256"]
        yield "ContrastAudit.lean", sha(contrast_audit(PAIRS[label]).encode())
        for style, i in zip(FORMS, (4, 8), strict=True):
            yield style + ".lean", pair["encodings"]["replays"][i]["proofSHA256"]
        if related := pair.get("related"):
            for item in related["items"]:
                yield item["proof"], item["proofSHA256"]
            yield "FactoryRelated.lean", related["audit"]["sha256"]
            yield "RelatedAudit.lean", sha(related_audit(label, PAIRS[label]).encode())


def companion_assets(label, group, payload):
    """Rebuild each signed comparison from the individual certificates going into the ZIP."""
    spec = PAIRS[label]
    items, sources = [], []
    for row in group["items"]:
        path = row["path"]
        d = OBSERVATIONS[label, path]
        proof = f"proofs/{label}/" + row["proof"]
        raw = f"inputs/{spec.project}/{path}"
        if sha(payload[raw]) != row["sha256"] or sha(payload[proof]) != row["proofSHA256"]:
            raise Failure(f"{label} mismatched companion {path}")
        sources.append(payload[proof])
        items.append(dict(input=raw, proof=proof, en=d.en, zh=d.zh, exit=row["verified"],
                          resultHolds=row["resultHolds"], routingRefuted=row["routingRefuted"],
                          observation=row["observation"]))
    source = f"proofs/{label}/FactoryRelated.lean"
    if related_source(label, spec, sources).encode() != payload[source]:
        raise Failure(f"{label} companion module differs from its packaged proofs")
    return dict(items=items, replays=group["replays"], source=source,
                audit=f"proofs/{label}/RelatedAudit.lean")


def scan_assets(root, payload, entries):
    """Tie the two-project theorem to the same six replays shown by the reader."""
    record = json.loads(payload["evidence/scan.json"])
    projects = {p.name: p.revision for p in read_lock()}
    ids = {profile: PAIRS[profile].project for profile in SOURCES}
    pins = {name: projects[name] for name in ids.values()}
    if pins != record["revisions"]:
        raise Failure("scan revisions differ from the project lock")
    proofs = {}
    for key, (prefix, _) in SOURCES.items():
        for suffix, filename in (("Good", "FactoryReplay"), ("Alt", "Peer"), ("Fault", "Refused")):
            label = prefix + suffix
            proof = payload[f"proofs/{key}/{filename}.lean"]
            meta = record["inputs"][label]
            raw = payload[f"inputs/{ids[key]}/{meta['source']}"]
            if (ids[key] != meta["project"] or sha(proof) != meta["proofSHA256"] or
                    sha(raw) != meta["inputSHA256"] or json.loads(raw)["source"]["sha256"] != record["parquetSHA256"]):
                raise Failure(f"scan inputs or certificates differ for {label}")
            proofs[label] = proof
    cases = assemble(proofs)
    if sha(cases) != record["moduleSHA256"]:
        raise Failure("scan module differs from its recorded proof")
    source, proof = "proofs/scan/ScanCases.lean", "proofs/scan/Scan.lean"
    payload[source] = cases
    payload[proof] = checked(HERE, "examples/Scan.lean", record["proofSourceSHA256"])
    folder, path = root / ids["groups"], "examples/groups.parquet"
    parquet = checked(folder, path, record["parquetSHA256"])
    if parquet != invoke(folder, ["git", "show", pins[ids["groups"]] + ":" + path]):
        raise Failure("Parquet file differs from its pinned Git object")
    file = f"inputs/{ids['groups']}/{path}"
    payload[file] = parquet
    for item in entries:
        if item["key"] in SOURCES:
            item["scan"] = dict(cases=source, proof=proof, file=file)


def forwarding_assets(record, payload):
    extra = record["forwarding"]
    if (set(extra["files"]) != set(joins.ARCHIVE) or
            set(extra["proofs"]) != {"Merchant" + suffix for suffix in joins.PAYMENTS}):
        raise Failure("incomplete merchant evidence")
    files = {}
    for file, expected in extra["files"].items():
        path = "inputs/forwarding/" + file
        payload[path] = checked(joins.FORWARD, "records/" + file, expected)
        files[file] = path
    proofs = {}
    for alias, source in extra["proofs"].items():
        path = f"proofs/credit/{alias}.lean"
        body = source.encode()
        row = record["inputs"][alias]
        if (row["source"] != "LeanFactory" or row["proofSHA256"] != sha(body) or
                not body.startswith(f"-- input-sha256 {row['inputSHA256']}\n".encode())):
            raise Failure(f"changed joint certificate at {alias}")
        payload[path] = body
        proofs[alias] = path
    return dict(files=files, proofs=proofs)


def joint_assets(payload, entries):
    """Rebuild each shared module from the paired proofs already in the archive."""
    pins = {p.name: p.revision for p in read_lock()}
    for name, domains in joins.JOINS.items():
        folder = name.lower()
        record = json.loads(payload[f"evidence/{folder}.json"])
        projects = {key: PAIRS[key].project for key in domains.values()}
        if record["revisions"] != {p: pins[p] for p in projects.values()}:
            raise Failure(f"{name} revisions differ from the project lock")
        sources = {}
        forwarding = forwarding_assets(record, payload) if name == "Credit" else None
        for domain, label in domains.items():
            for suffix, case in joins.cases(label):
                alias = domain + suffix
                relative, = case.files
                project = projects[label]
                meta = dict(project=project, path=relative, exit=case.emit_status)
                if suffix in joins.PAYMENTS:
                    data = payload[forwarding["files"][joins.PAYMENTS[suffix]]]
                    body = payload[forwarding["proofs"][alias]]
                    meta["source"] = "LeanFactory"
                else:
                    data = payload[f"inputs/{project}/{relative}"]
                    filename, = [ns for ns, path, _, _ in recordings(label, PAIRS[label]) if path == relative]
                    body = payload[f"proofs/{label}/{filename}.lean"]
                if record["inputs"][alias] != dict(meta, inputSHA256=sha(data), proofSHA256=sha(body)):
                    raise Failure(f"joint input differs at {name}/{alias}")
                sources[alias] = body
        combined = joins.assemble(name, sources).encode()
        if sources.keys() != record["inputs"].keys() or sha(combined) != record["audit"]["recordsSHA256"]:
            raise Failure(f"joint record module differs at {name}")
        records = f"proofs/{folder}/{name}Records.lean"
        proof = f"proofs/{folder}/{name}.lean"
        payload[records] = combined
        payload[proof] = checked(HERE, f"examples/{name}.lean", record["audit"]["proofSHA256"])
        for item in entries:
            key = item["key"]
            if key in projects:
                other, = projects.keys() - {key}
                item["joint"] = dict(name=name, other=projects[other], proof=proof,
                                     cases=records, count=len(sources), forwarding=forwarding)


def branch_assets(run, root, payload, entries):
    """Combine the packaged wallet proofs with the eight freshly checked range proofs."""
    record = json.loads(payload["evidence/branch.json"])
    pins = {p.name: p.revision for p in read_lock()}
    wallet, indexer = branch.WALLET.project, branch.RANGE.project
    if {k: pins[k] for k in (wallet, indexer)} != record["revisions"]:
        raise Failure("branch revisions differ from the project lock")
    folder = root / wallet
    proofs, files = {}, {}
    for (tag, _), name in zip(branch.FORKS, branch.WALLET_PROOFS, strict=True):
        label = tag + "Wallet"
        meta = record["inputs"][label]
        proof = payload[f"proofs/wallet-delivery/{name}.lean"]
        raw = payload[f"inputs/{wallet}/{meta['source']}"]
        if meta["issuer"] != wallet or sha(proof) != meta["proofSHA256"] or sha(raw) != meta["inputSHA256"]:
            raise Failure(f"branch wallet inputs or certificates differ for {label}")
        proofs[label] = proof
    for label in branch.LABELS:
        if label in proofs:
            continue
        meta = record["inputs"][label]
        if meta["issuer"] != indexer:
            raise Failure(f"unexpected issuer of {label}")
        proofs[label] = checked(run, f"branch/{label}.lean", meta["proofSHA256"])
        path = meta["source"]
        if label in ("Stale", "Short"):
            target = f"inputs/derived/{label.lower()}.json"
            raw = branch.derived(label, payload[files["SameBefore"]], payload[files["SameAfter"]])
            if "inputs/" + path != target or sha(raw) != meta["inputSHA256"]:
                raise Failure(f"derived {label} observation differs from its recorded input")
        else:
            target = f"inputs/{wallet}/{path}"
            raw = checked(folder, path, meta["inputSHA256"])
            if raw != invoke(folder, ["git", "show", pins[wallet] + ":" + path]):
                raise Failure("branch window differs from its pinned Git object")
        widths = [len(bytes.fromhex(e["data"][2:])) for e in json.loads(raw)["observed"]]
        if widths != meta["dataBytes"]:
            raise Failure(f"logged byte widths differ for {label}")
        files[label] = target
        payload[target] = raw
    cases = branch.assemble(proofs)
    if sha(cases) != record["moduleSHA256"]:
        raise Failure("branch module differs from its recorded proof")
    source, proof = "proofs/branch/BranchCases.lean", "proofs/branch/Branch.lean"
    payload[source] = cases
    payload[proof] = checked(HERE, "examples/Branch.lean", record["proofSourceSHA256"])
    for item in entries:
        if item["key"] in ("wallet-delivery", "receipt-window"):
            item["branch"] = dict(cases=source, proof=proof, files=files)


def render(revision, entries, payload):
    files = {path: dict(sha=sha(raw), size=len(raw), data=base64.b64encode(raw).decode())
             for path, raw in payload.items() if path.startswith(("inputs/", "proofs/"))}
    data = json.dumps(dict(rev=revision, entries=entries, files=files), separators=(",", ":"), ensure_ascii=False)
    page = (READER / "page.html").read_text()
    for slot, text in (("CSS", (READER / "reader.css").read_text()), ("JS", (READER / "reader.js").read_text()),
                       ("DATA", data.replace("<", "\\u003c"))):
        token = "@@" + slot + "@@"
        if page.count(token) != 1 or "</script" in text.lower() or "</style" in text.lower():
            raise Failure(f"unsafe template substitution for {slot}")
        page = page.replace(token, text)
    return page.encode()


def collect(run: Path, root: Path, revision: str) -> dict[str, bytes]:
    payload = {}
    for name in RECORDS:
        path = name + ".json"
        payload["evidence/" + path] = checked(run, path, sha((HERE / "evidence" / path).read_bytes()))
    for path in ("projects.json", "lean-toolchain", "LICENSE", "evidence/recapture.json"):
        payload[path] = (HERE / path).read_bytes()
    primary, live = reports()
    more = additional(live)
    cards = certificates()
    entries = []
    # All names, digests, URLs and commands come from this hub revision.
    # The supplied run contributes only byte-checked data and Lean text.
    for project in read_lock():
        name = project.name
        folder = root / name
        check_revision(folder, project)
        for detail in (cards[name], *cards[name]["profiles"]):
            label = detail.get("label", "primary")
            first = label == "primary"
            key = name if first else label
            evidence = primary[name] if first else more[label]
            prefix = "certificates" if first else "profiles"
            sources, inputs = [], []
            for filename, digest in modules(name, label, evidence):
                src = f"{prefix}/{key}/{filename}"
                target = f"proofs/{key}/{filename}"
                payload[target] = checked(run, src, digest)
                sources.append(target)
            related = None
            samples = list(evidence["inputs"])
            if evidence.get("rejection"):
                samples.append(evidence["rejection"])
            if label in PAIRS:
                pair = evidence["pair"]
                samples.extend([*pair["inputs"], pair["fault"]])
                if "related" in pair:
                    samples.extend(pair["related"]["items"])
                peer, formatted, refusal, comparison = (payload[f"proofs/{key}/{f}.lean"] for f in
                    ["Peer", "Formatted", "Refused", "FactoryContrast"])
                variants = {style: payload[f"proofs/{key}/{style}.lean"] for style in FORMS}
                expected = contrast_source(PAIRS[label], peer, formatted, refusal, variants)
                if comparison != expected.encode():
                    raise Failure(f"{label} comparison differs from its packaged observations")
            for sample in samples:
                path = sample["path"]
                raw = checked(folder, path, sample["sha256"])
                if raw != invoke(folder, ["git", "show", project.revision + ":" + path]):
                    raise Failure(f"input differs from its pinned Git object at {name}/{path}")
                target = f"inputs/{name}/{path}"
                payload[target] = raw
                inputs.append(target)
            forms = None
            if label in PAIRS:
                form_inputs = [inputs[0]]
                form_proofs = [sources[0]]
                for style, raw in check_json_sources(pair, payload[inputs[0]]).items():
                    target = f"inputs/derived/{key}/{style}.json"
                    payload[target] = raw
                    form_inputs.append(target)
                    form_proofs.append(f"proofs/{key}/{style}.lean")
                forms = dict(inputs=form_inputs, proofs=form_proofs, **pair["encodings"])
                if "related" in pair:
                    related = companion_assets(label, pair["related"], payload)
            entries.append(dict(key=key, label=label, name=name, revision=project.revision, modules=sources,
                                inputs=inputs, dep=evidence["dependency"], url=detail["proofUrl"],
                                en=detail["en"], zh=detail["zh"], change=detail["fault"],
                                verify=evidence["verified"], issue=evidence.get("issued", 0),
                                commands=detail["commands"], pair=detail.get("pair"), forms=forms, related=related,
                                replays=evidence["pair"]["replays"] if label in PAIRS else []))
    counts = (len(entries), sum(x.startswith("proofs/") for x in payload), sum(x.startswith("inputs/") for x in payload))
    paths = len(primary) + len(more)
    files = 4 * paths + len(LABS) + (5 + len(FORMS)) * len(PAIRS)
    files += len(OBSERVATIONS) + 2 * len({k for k, path in OBSERVATIONS})
    samples = len({(item["name"], file) for item in entries for file in item["inputs"]})
    samples += len(FORMS) * len(PAIRS)
    if counts != (paths, files, samples) or len({r["key"] for r in entries}) != paths:
        raise Failure(f"inconsistent archive contents: {counts}")
    scan_assets(root, payload, entries)
    branch_assets(run, root, payload, entries)
    joint_assets(payload, entries)
    readme = (READER / "README.md.in").read_text()
    for key, value in {"HUBREV": revision, "NPATH": paths, "NREPO": len(primary),
                       "NLEAN": sum(x.startswith("proofs/") for x in payload),
                       "NPAIR": len(PAIRS), "NDATA": sum(x.startswith("inputs/") for x in payload), "NDERIVED": len(FORMS) * len(PAIRS) + 2}.items():
        readme = readme.replace(key, str(value))
    payload["README.md"] = readme.encode()
    payload["index.html"] = render(revision, entries, payload)
    payload["SHA256SUMS"] = "".join(f"{sha(payload[p])}  {p}\n" for p in sorted(payload)).encode()
    return payload


def archive(payload: dict[str, bytes]) -> bytes:
    # Stable DOS epoch, permissions and order. No machine paths or local timestamps.
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as zf:
        for name in sorted(payload):
            relative(name)
            info = ZipInfo("lean-proofs/" + name)
            info.external_attr = 0o100644 << 16
            zf.writestr(info, payload[name], compress_type=ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def write(out: Path, payload: dict[str, bytes]):
    data = archive(payload)
    out.mkdir()
    for path, raw in payload.items():
        target = out / "lean-proofs" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as file:
            file.write(raw)
    with (out / "lean-proofs.zip").open("xb") as file:
        file.write(data)
    with (out / "lean-proofs.zip.sha256").open("x") as file:
        file.write(f"{sha(data)}  lean-proofs.zip\n")


def verify_zip(candidate: Path, payload: dict[str, bytes]) -> bool:
    """Compare with the local build without parsing the candidate or its checksum file."""
    if candidate.is_symlink() or not candidate.is_file():
        raise Failure(f"expected a regular archive at {candidate}")
    expected = archive(payload)
    with candidate.open("rb") as handle:
        return handle.read(len(expected) + 1) == expected


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", type=Path, required=True, help="complete output of scripts/reproduce.sh")
    cli.add_argument("--root", type=Path, help="parent of the pinned checkouts, default RUN/work")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="fresh directory for the reader and ZIP")
    mode.add_argument("--verify", type=Path, metavar="ZIP", help="compare exact bytes with a trusted replay")
    args = cli.parse_args(argv)
    if args.out and (args.out.exists() or args.out.is_symlink()):
        cli.error("choose a fresh output directory")
    try:
        if not (HERE / ".git").exists() or command(HERE, "git", "status", "--porcelain"):
            raise Failure("use a clean LeanFactory checkout to pin the reader's source links")
        revision = command(HERE, "git", "rev-parse", "--verify", "HEAD").strip()
        payload = collect(args.run.resolve(), (args.root or args.run / "work").resolve(), revision)
        if args.verify:
            if not verify_zip(args.verify, payload):
                print(f"ZIP differs from the local replay at {revision}", file=sys.stderr)
                return 1
            print(f"ZIP matches {len(payload)} files rebuilt at {revision}")
        else:
            write(args.out, payload)
            print(f"Open {args.out}/lean-proofs/index.html or share {args.out}/lean-proofs.zip")
        return 0
    except (Failure, OSError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2 if args.verify else 1


if __name__ == "__main__":
    sys.exit(main())
