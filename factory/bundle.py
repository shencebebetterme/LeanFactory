"""Package a complete local replay. Read only named evidence and never execute supplied proofs."""
import argparse
import base64
import io
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .anchors import ANCHORS
from .certificates import audit_source, dependency_check, invoke, sha
from .controls import CONTROLS, intervention_check
from .profile_controls import control
from .profiles import PROFILES, LABS
from .pair_cases import PAIRS
from .paired import contrast_source, contrast_audit
from .projects import HERE, Failure, check_revision, command, read_lock
from .scan import SOURCES, assemble
from .scorecard import additional, certificates, reports


READER = HERE / "reader"
RECORDS = ("coverage", "examples", "certificates", "profiles", "handoff", "gallery",
           "settlement", "exchange", "scan", "reorg", "implementation")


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
            samples = list(evidence["inputs"])
            if evidence.get("rejection"):
                samples.append(evidence["rejection"])
            if label in PAIRS:
                pair = evidence["pair"]
                samples.extend([*pair["inputs"], pair["fault"]])
                peer, formatted, refusal, comparison = (payload[f"proofs/{key}/{f}.lean"] for f in
                    ["Peer", "Formatted", "Refused", "FactoryContrast"])
                expected = contrast_source(PAIRS[label], peer, formatted, refusal)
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
            entries.append(dict(key=key, label=label, name=name, revision=project.revision, modules=sources,
                                inputs=inputs, dep=evidence["dependency"], url=detail["proofUrl"],
                                en=detail["en"], zh=detail["zh"], change=detail["fault"],
                                verify=evidence["verified"], issue=evidence.get("issued", 0),
                                commands=detail["commands"], pair=detail.get("pair"),
                                replays=evidence["pair"]["replays"] if label in PAIRS else []))
    counts = (len(entries), sum(x.startswith("proofs/") for x in payload), sum(x.startswith("inputs/") for x in payload))
    paths = len(primary) + len(more)
    files = 4 * paths + len(LABS) + 5 * len(PAIRS)
    samples = len({(item["name"], file) for item in entries for file in item["inputs"]})
    if counts != (paths, files, samples) or len({r["key"] for r in entries}) != paths:
        raise Failure(f"inconsistent archive contents: {counts}")
    scan_assets(root, payload, entries)
    readme = (READER / "README.md.in").read_text()
    for key, value in {"HUBREV": revision, "NPATH": paths, "NLEAN": files + 2,
                       "NPAIR": len(PAIRS), "NDATA": samples + 1}.items():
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


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", type=Path, required=True, help="complete output of scripts/reproduce.sh")
    cli.add_argument("--root", type=Path, help="parent of the 24 pinned checkouts, default RUN/work")
    cli.add_argument("--out", type=Path, required=True, help="fresh directory for the reader and ZIP")
    args = cli.parse_args()
    if args.out.exists() or args.out.is_symlink():
        cli.error("choose a fresh output directory")
    if not (HERE / ".git").exists() or command(HERE, "git", "status", "--porcelain"):
        raise Failure("use a clean LeanFactory checkout to pin the reader's source links")
    revision = command(HERE, "git", "rev-parse", "--verify", "HEAD").strip()
    payload = collect(args.run.resolve(), (args.root or args.run / "work").resolve(), revision)
    write(args.out, payload)
    print(f"Open {args.out}/lean-proofs/index.html or share {args.out}/lean-proofs.zip")


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, KeyError, ValueError) as exc:
        sys.exit(f"error: {exc}")
