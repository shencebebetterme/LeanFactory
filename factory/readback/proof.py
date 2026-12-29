"""Join fresh certificates in separate namespaces and prove their input equalities."""

from itertools import combinations
import os
from pathlib import Path
import re

from ..certificates import invoke
from ..paired import wrap_certificate
from ..projects import AUDIT, Failure, parse_json
from .literal import distinguish, literal


def template(stem):
    return Path(__file__).with_name(stem + ".lean.in").read_text(encoding="utf-8")


def modules(label, anchor, samples, *, extra_names=(), attached=(), observe=distinguish):
    """Each sample has a fresh verified Lean source and a value computed separately from the input."""
    imports, bodies, records = [], [], []
    claims, probes, equations = [], [], []
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", k) for k in (*extra_names, anchor.record)):
        raise Failure("invalid record name")
    if extra_names and len(attached) != len(samples):
        raise Failure("missing context for the certificate inputs")
    for i, (source, expected) in enumerate(samples, 1):
        names, code = wrap_certificate(f"R{i}", source)
        imports.extend(names)
        bodies.append(code)
        record = f"R{i}.{anchor.record}"
        records.append(record)
        inputs = [record, *(f"R{i}.{k}" for k in extra_names)]
        values = [expected, *(attached[i - 1] if extra_names else ())]
        for j, (lhs, value) in enumerate(zip(inputs, values, strict=True)):
            name = f"aligned{i}" + (f"_{j}" if j else "")
            equations.append(f"(`{name}, `{lhs})")
            claims.append(f"theorem {name} : {lhs} =\n  {literal(value)} := rfl")
        probes.append(f"#eval IO.println ((exportRecord {' '.join(inputs)}).compress)")
    for i, j in combinations(range(len(records)), 2):
        x, y = records[i], records[j]
        projection = observe(samples[i][1], samples[j][1])
        claims.append(f"theorem apart{i+1}_{j+1} : {x} ≠ {y} :=\n"
                      f"  distinguish {x} {y} ({projection}) (by decide +kernel)")
    header = "\n".join(dict.fromkeys(imports))
    audit = AUDIT.replace("-- IMPORTS", "import Alignment").replace("-- MODULES", "`Samples, `Alignment")
    names = ", ".join("`" + name for name in records)
    return {
        "Samples": header + "\n\n" + "\n\n".join(bodies) + "\n",
        "Alignment": template("alignment") + "\n" + "\n\n".join(claims) + "\n",
        "Inspect": (audit + "\n" + template("inspect").replace("RECORD_NAMES", names)
                    .replace("EQUATIONS", ", ".join(equations))),
        "Readback": ("import Lean\nimport Samples\n\n" + template(label.replace("-", "_")) + "\n" +
                     "\n".join(probes) + "\n"),
    }


def check(folder, scratch, code, count, extras=0):
    """Compile only trusted, freshly produced source. Readback runs outside the equality proofs."""
    if os.pathsep in str(scratch):
        raise Failure("temporary path contains a Lean path separator")
    paths = invoke(folder, ["env", "-u", "LEAN_PATH", "lake", "env", "printenv", "LEAN_PATH"])
    env = ["lake", "env", "env", "LEAN_PATH=" + str(scratch) + os.pathsep + paths.decode().strip()]
    lean = env + ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={scratch}"]
    for name, text in code.items():
        (scratch / (name + ".lean")).write_bytes(text.encode())
    for name in ("Samples", "Alignment"):
        src = scratch / (name + ".lean")
        invoke(folder, lean + ["-o", str(src.with_suffix(".olean")), str(src)])
        invoke(folder, env + ["leanchecker", name])
    log = invoke(folder, lean + [str(scratch / "Inspect.lean")])
    num = count * (count - 1) // 2
    equations = count * (1 + extras)
    marker = f"LEANFACTORY_READBACK {equations} {num}".encode()
    declarations = re.findall(rb"^LEANFACTORY_AUDIT 2 ([0-9]+)$", log, re.M)
    if len(declarations) != 1 or int(declarations[0]) < equations + num or log.splitlines().count(marker) != 1:
        raise Failure("missing or incomplete compiled readback audit")
    rows = invoke(folder, lean + [str(scratch / "Readback.lean")]).splitlines()
    if len(rows) != count:
        raise Failure("wrong number of exported records")
    for name, text in code.items():
        path = scratch / (name + ".lean")
        if path.is_symlink() or path.read_bytes() != text.encode():
            raise Failure(f"{name} changed while compiling")
    details = {}
    for line in re.findall(rb"^LEANFACTORY_INPUT (.+)$", log, re.M):
        name, (original, used) = parse_json(line, "readback axiom dependencies")
        if name in details or not set(used) <= set(original) <= {"propext", "Quot.sound", "Classical.choice"}:
            raise Failure("unexpected equality dependency")
        details[name] = sorted(used)
    names = {f"aligned{i}" + (f"_{j}" if j else "") for i in range(1, count + 1) for j in range(1 + extras)}
    if set(details) != names:
        raise Failure("missing or unexpected equality theorem names")
    return [parse_json(line, f"record {i}") for i, line in enumerate(rows, 1)], details
