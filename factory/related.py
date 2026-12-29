"""Replay the other recordings for a command. Refusal and falsity are separate facts."""
from dataclasses import replace
import os
import re

from .certificates import audit_source, clean_terms, invoke, sha
from .observations import OBSERVATIONS
from .paired import bound_file, expect_values, replay_grid, wrap_certificate
from .projects import HERE, Failure, command, parse_json


def related_paths(label, spec):
    # The physical Parquet file and the six Anvil ranges use different readers.
    return () if label in ("groups", "wallet-delivery") else spec.captures


def survives(label, path):
    """These two refusals violate routing but preserve per-request event streams."""
    return label == "kv-decode" and path in ("examples/kv/skipped.json", "examples/kv/wrong.json")


def signed_cases(label, spec):
    for i, path in enumerate(related_paths(label, spec), 1):
        item = OBSERVATIONS[label, path]
        yield "Related" + str(i), path, item, item.status == 0 or survives(label, path)


def proof_tactic(label, path, ns, spec):
    if survives(label, path):
        return f"exact ObservedEvents.stream_of_all {ns}.KVReplay.sameEvents"
    if label == "kv-decode":
        i = 0 if path == "examples/kv/hole.json" else 1
        return f"exact fun h => {ns}.KVReplay.discrepancy (h {i} _ rfl)"
    if label == "workers":
        return "exact fun h => absurd h.1 (by decide +kernel)"
    if label == "vnni" and path == "examples/vnni-swap.json":
        # The sampled scalar still matches. An independently captured probe
        # supplies a legal row on which the universal deployment guarantee fails.
        return """intro h
  have wrong := h.every Related2.VNNIReplay.sample.x (by decide +kernel) (by decide +kernel)
  exact absurd wrong (by decide +kernel)"""
    return spec.deny.replace("FactoryFault.", ns + ".")


def template(name, spec):
    text = (HERE / "factory" / (name + ".lean.in")).read_text()
    for field in ("record", "witness", "result", "rule"):
        text = text.replace(field.upper() + "_NAME", getattr(spec.anchor, field))
    return text


def related_source(label, spec, proofs):
    """Combine exactly the verified sources, with no user-provided tactics or names."""
    imports = ["import Lean", "import FactoryReplay"]
    blocks, claims = [], []
    if label == "kv-decode":
        blocks.append((HERE / "factory/events.lean.in").read_text())
    for (ns, path, item, holds), raw in zip(signed_cases(label, spec), proofs, strict=True):
        modules, block = wrap_certificate(ns, raw)
        imports.extend(modules)
        blocks.append(block)
        if item.status:
            sign = "" if holds else "¬"
            claims.append(f"""theorem {ns}.checkFails : ¬observedCheck {ns} := by
  {spec.refusal}

theorem {ns}.outcome : {sign}observedResult {ns} := by
  {proof_tactic(label, path, ns, spec)}""")
    return "\n\n".join(["\n".join(dict.fromkeys(imports)), *blocks,
                        template("related", spec), *claims]) + "\n"


def related_audit(label, spec):
    cases = ", ".join(f"(`{ns}, {str(item.status == 0).lower()}, {str(holds).lower()})"
                      for ns, _, item, holds in signed_cases(label, spec))
    inspect = template("related_check", spec).replace("RELATED_CASES", cases)
    return audit_source("FactoryRelated", clean_terms() + inspect)


def compile_related(folder, work, label, spec, proofs):
    source = related_source(label, spec, proofs).encode()
    module = work / "FactoryRelated.lean"
    module.write_bytes(source)
    paths = command(folder, "lake", "env", "printenv", "LEAN_PATH").strip()
    env = ["lake", "env", "env", "LEAN_PATH=" + str(work) + os.pathsep + paths]
    lean = [*env, "lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={work}"]
    invoke(folder, [*lean, "-o", str(module.with_suffix(".olean")), str(module)])
    audit = work / "RelatedAudit.lean"
    audit.write_text(related_audit(label, spec))
    log = invoke(folder, [*lean, str(audit)])
    counts = re.findall(rb"^LEANFACTORY_AUDIT 1 ([0-9]+)$", log, re.M)
    stamp = f"LEANFACTORY_RELATED {len(proofs)}".encode()
    if len(counts) != 1 or int(counts[0]) < 2 * len(proofs) or log.splitlines().count(stamp) != 1:
        raise Failure(f"{label} incomplete related proof audit: {log[-500:]}")
    invoke(folder, env + ["leanchecker", "FactoryRelated"])
    return dict(sha256=sha(source), theorems=int(counts[0]), leanchecker=True)


def check_related(folder, work, label, spec, original):
    rows = [(spec.first, bound_file(folder, spec.first), spec.case, spec.expect)]
    proofs, items = [], []
    for ns, path, item, holds in signed_cases(label, spec):
        case = replace(spec.case, files=(path,), emit_status=item.status, verify_status=item.status)
        raw = bound_file(folder, path)
        target = work / (ns + ".lean")
        reply = invoke(folder, case.argv(case.emit, [folder / path], target), item.status)
        expect_values(parse_json(reply, path), item.fields)
        if not target.is_file() or target.is_symlink() or not target.stat().st_size:
            raise Failure(f"missing proof for {path}")
        code = target.read_bytes()
        verified = invoke(folder, case.argv(case.verify, [folder / path], target), item.status)
        expect_values(parse_json(verified, path), item.fields)
        if (bound_file(folder, path) != raw or target.is_symlink() or target.read_bytes() != code):
            raise Failure(f"changed proof or input for {path}")
        rows.append((path, raw, case, item.fields))
        proofs.append(code)
        items.append(dict(path=path, sha256=sha(raw), proofSHA256=sha(code), proof=target.name,
                          issued=item.status, verified=item.status, observation=item.fields,
                          resultHolds=holds, routingRefuted=survives(label, path)))
    grid = replay_grid(folder, work / "related", rows, (original.read_bytes(), *proofs))
    audit = compile_related(folder, work, label, spec, proofs)
    return dict(items=items, replays=grid, audit=audit)
