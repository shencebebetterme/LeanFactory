"""Generate and independently replay the joint review decision."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from ..projects import AUDIT, HERE, Failure
from . import BASE
from .protocol import Observation, Requirement, natural, require, sha


def source(plan: list[Requirement], obs: list[Observation], status, conflicts):
    header = """import Gate
namespace SignOff
open Acceptance
set_option maxRecDepth 64000
set_option maxHeartbeats 80000000
"""
    block = header + "\ndef plan : List Requirement :=\n  [" + ",\n   ".join(p.lean() for p in plan)
    block += "]\n\ndef measurements : List Observation :=\n  ["
    block += ",\n   ".join(o.lean() for o in obs) + "]\n\n"
    if status == "accepted":
        return block + """theorem result : Safe plan measurements :=
  (allow_iff _ _).mp (by decide +kernel)

theorem coverage : (measurements.map (fun o => o.required.label)).Nodup :=
  exact_once ((allow_iff _ _).mpr result)
end SignOff
"""
    if status == "pending":
        return block + """theorem result : Waiting plan measurements :=
  waiting (by decide +kernel) (by decide +kernel)

theorem blocked : ¬ Safe plan measurements := result.1
end SignOff
"""
    require(status == "refuted", "unexpected decision")
    # Check one concrete offending pair per business key type. All of the
    # occurrences remain in measurements and the detailed conflict list.
    seen = set()
    for c in conflicts:
        if c["kind"] in seen:
            continue
        seen.add(c["kind"])
        i = natural(c["first"]["offset"])
        j = natural(c["again"]["offset"])
        block += f"theorem witness{len(seen)} : clash measurements {i} {j} := by decide +kernel\n"
    return block + """theorem result : Violation measurements :=
  (violation_iff _).mp (by decide +kernel)

theorem blocked : ¬ Safe plan measurements := violation_blocks result
end SignOff
"""


def prove(output: Path, code: str):
    return replay(output, {"Gate": (BASE / "Gate.lean").read_bytes(), "Decision": code.encode()})


def replay(output: Path, modules: dict[str, bytes], libraries=()):
    """Check freshly constructed modules only. Never load sources from input or previous reports."""
    require(all(re.fullmatch("[A-Z][a-zA-Z0-9]*", name) for name in modules),
            "invalid generated module name")
    audit = AUDIT.replace("-- IMPORTS", "import " + list(modules)[-1])
    audit = audit.replace("-- MODULES", ", ".join(chr(96) + name for name in modules))
    sources = {name + ".lean": body for name, body in modules.items()}
    sources["Audit.lean"] = audit.encode()
    with TemporaryDirectory(prefix="leanfactory-gate-") as tmp:
        work = Path(tmp).resolve()
        paths = [str(work), *(str(p / ".lake/build/lib/lean") for p in libraries)]
        require(all(os.pathsep not in p for p in paths), "path contains a search path separator")
        for name, body in sources.items():
            (work / name).write_bytes(body)

        def run(*args):
            proc = subprocess.run(args, env=dict(os.environ, LEAN_PATH=os.pathsep.join(paths)), cwd=HERE, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600,
                                  errors="replace")
            if proc.returncode:
                # The first line locates the declaration. A long rendered goal can
                # otherwise displace this line from the bounded CLI diagnostic.
                note = proc.stdout
                if len(note) > 1200:
                    note = note[:840] + "\n...\n" + note[-350:]
                raise Failure(f"batch proof verification failed\n{note}")
            return proc.stdout

        lean = ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={work}"]
        for module in modules:
            run(*lean, "-o", work / (module + ".olean"), work / (module + ".lean"))
        matches = re.findall(rf"^LEANFACTORY_AUDIT {len(modules)} (\d+)$", run(*lean, work / "Audit.lean"), re.M)
        require(len(matches) == 1 and int(matches[0]) >= 15, "incomplete decision audit")
        run("leanchecker", *modules)
    output.mkdir()
    for name, data in sources.items():
        (output / name).write_bytes(data)
    return {"leanchecker": True, "theorems": int(matches[0]),
            "sha256": {name: sha(data) for name, data in sources.items()}}
