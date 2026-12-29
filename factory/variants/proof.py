"""Replay outcome and witness polarities on the actual terms of eight fresh certificates."""

from dataclasses import asdict
import os
from pathlib import Path
import re
from textwrap import indent

from ..certificates import audit_source, clean_terms, invoke, sha
from ..paired import wrap_certificate
from ..projects import Failure, HERE
from ..related import template
from .statements import direction


def outcome(label, spec, row):
    if row.status == 0:
        return True, True, ""
    holds, tactic = direction(label, row.tag, spec)
    return label == "continuation", holds, tactic


def combined(label, spec, changes, sources):
    imports = ["import Lean", "import FactoryReplay"]
    blocks, facts, entries = [], [], []
    if label == "kv-decode":
        blocks.append((HERE / "factory/events.lean.in").read_text())
    blocks.append(template("related", spec))
    extra = "unless accepted == witness do throwError \"unexpected witness polarity\""
    if label == "continuation":
        blocks.append("""elab "observedHistory" ns:ident : term =>
  observedType ns.getId `ContinuationReplay.observed""")
        extra = """check `ContinuationReplay.observed
      (if accepted then `ContinuationReplay.observed else `historyFails) accepted"""
    for i, (row, source) in enumerate(zip(changes, sources, strict=True), 1):
        namespace = f"Change{i}"
        modules, body = wrap_certificate(namespace, source)
        imports.extend(modules)
        blocks.append(body)
        witness, holds, tactic = outcome(label, spec, row)
        signs = ", ".join(str(v).lower() for v in (row.status == 0, witness, holds))
        entries.append(f"(`{namespace}, {signs})")
        if not row.status:
            continue
        if witness:
            facts.append(f"""theorem {namespace}.{spec.anchor.witness} : observedCheck {namespace} := by
  decide +kernel

theorem {namespace}.historyFails : ¬observedHistory {namespace} := by
  intro h
  rw [{namespace}.ContinuationReplay.rejected] at h
  contradiction""")
        else:
            facts.append(f"""theorem {namespace}.failedPremise : ¬observedCheck {namespace} := by
  decide +kernel""")
        sign = "" if holds else "¬"
        name = spec.anchor.result if witness else "outcome"
        body = indent(tactic.replace("Variant.", namespace + "."), "  ")
        facts.append(f"theorem {namespace}.{name} : {sign}observedResult {namespace} := by\n{body}")
    module = "\n\n".join(["\n".join(dict.fromkeys(imports)), *blocks, *facts]) + "\n"
    check = Path(__file__).with_name("probe.lean.in").read_text()
    for field, value in asdict(spec.anchor).items():
        check = check.replace(field.upper() + "_NAME", value)
    check = check.replace("VARIANT_CASES", ", ".join(entries)).replace("-- MEASUREMENT", extra)
    return module, audit_source("FactoryChanges", clean_terms() + check)


def prove(folder, scratch, label, spec, changes, sources):
    code, audit = combined(label, spec, changes, sources)
    paths = invoke(folder, ["env", "-u", "LEAN_PATH", "lake", "env", "printenv", "LEAN_PATH"])
    env = ["lake", "env", "env", "LEAN_PATH=" + str(scratch) + os.pathsep + paths.decode().strip()]
    lean = env + ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={scratch}"]
    module = scratch / "FactoryChanges.lean"
    module.write_text(code)
    invoke(folder, lean + ["-o", str(module.with_suffix(".olean")), str(module)])
    probe = scratch / "Inspect.lean"
    probe.write_text(audit)
    log = invoke(folder, lean + [str(probe)])
    counts = re.findall(rb"^LEANFACTORY_AUDIT 1 ([0-9]+)$", log, re.M)
    if (len(counts) != 1 or int(counts[0]) < 2 * len(changes) or
            log.splitlines().count(f"LEANFACTORY_VARIANTS {len(changes)}".encode()) != 1):
        raise Failure(f"incomplete joint audit for {label}")
    invoke(folder, env + ["leanchecker", "FactoryChanges"])
    return dict(theorems=int(counts[0]), moduleSHA256=sha(code.encode()), auditSHA256=sha(audit.encode()))
