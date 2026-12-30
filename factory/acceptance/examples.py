"""Materialize starter directories and the split-batch fault control as data."""
from __future__ import annotations

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from ..projects import HERE, check_revision
from . import INTEGRATIONS, PROJECTS
from .protocol import encoded, require
from .trees import publication


def alternative(kind: str, dest: Path):
    if kind == "credit":
        # Another settlement file claims the very same transfers.
        shutil.copytree(INTEGRATIONS / "credit/sample", dest)
    elif kind == "rollout":
        from integrations.rollout.demo import control, materialize
        materialize(control("reissue"), dest)
    else:
        # Simulate a corrupt second exporter which agrees with both of
        # its own readers but disagrees with the first physical inventory.
        from integrations.iceberg.formats import canonical, decode, digest, read, write
        from integrations.iceberg.pack import package
        orders = INTEGRATIONS / "iceberg/sample/orders"
        with TemporaryDirectory() as tmp:
            files = Path(tmp)
            ref = decode(read(orders / "snapshot.json"))
            ref["inventory"]["files"][2]["rows"][3][2] = "mango"
            ref["binding"]["inventorySha256"] = digest(canonical(ref["inventory"]))
            write(files / "snapshot.json", ref)
            for role in ("baseline", "candidate"):
                item = decode(read(orders / f"{role}.json"))
                item["binding"] = ref["binding"]
                item["rows"][item["rows"].index(["tea", 5, True])][0] = "mango"
                write(files / f"{role}.json", item)
            package(dest, [("orders", files / "snapshot.json", files / "baseline.json", files / "candidate.json")])


EXERCISES = {
    "cutover": {"rollout": "matched", "iceberg": "flink", "credit": "anvil"},
    "mismatch": {"rollout": "collision", "iceberg": "legacy", "credit": "amount-only"},
    "runtime": {"rollout": "generate", "iceberg": "ids", "credit": "agree"},
    "divergence": {"rollout": "stale", "iceberg": "names", "credit": "fork"},
    "physical": {"rollout": "reset", "iceberg": "equality", "credit": "iris"},
    "reject": {"rollout": "disagree", "iceberg": "equality-regression", "credit": "reassigned"},
    "waiting": {"rollout": "pending", "iceberg": "mixed-spec", "credit": "partial"},
}


def exercise(root, kind, case, dest):
    if kind == "rollout" and case in ("matched", "collision"):
        from integrations.replicas.demo import stage
        stage(case, dest)
    elif kind == "iceberg" and case == "mixed-spec":
        from integrations.iceberg.flink.mixed import stage
        stage(dest)
    elif kind == "iceberg" and case in ("flink", "legacy"):
        from integrations.iceberg.pack import package
        source = INTEGRATIONS / "iceberg/flink/sample"
        candidate = "legacy.json" if case == "legacy" else "duckdb.json"
        folders = [source / name for name in ("orders", "ledger")]
        package(dest, [(p.name, p / "snapshot.json", p / "flink.json", p / candidate) for p in folders])
    elif kind == "credit" and case in ("anvil", "amount-only"):
        src = INTEGRATIONS / "anvil/fixture"
        shutil.copytree(src / "credit", dest)
        if case == "amount-only":
            shutil.copyfile(src / "amount-only.csv", dest / "merchant/journal.csv")
    elif kind == "rollout" and case in ("generate", "stale"):
        from integrations.engine.demo import stage
        stage("reset" if case == "generate" else "stale", dest)
    elif kind == "iceberg" and case in ("ids", "names"):
        from .runner import projects
        from integrations.iceberg.columns import pack
        for repo in projects(["iceberg"]):
            check_revision(root / repo.name, repo)
        pack(root, INTEGRATIONS / "iceberg/evolution/sample", dest, control=case == "names")
    elif kind == "credit" and case in ("agree", "fork"):
        from integrations.corroborate.demo import stage
        dest.mkdir()
        stage(dest, case)
    elif kind == "rollout":
        from integrations.serving.demo import stage
        dest.mkdir()
        stage(root, case, dest)
    elif kind == "iceberg":
        from integrations.iceberg.demo import build
        build(INTEGRATIONS / "iceberg", case, dest)
    else:
        from .runner import projects
        from integrations.credit.capture import capture
        # The SQLite fixture runs code from the installed merchant project.
        for repo in projects(["credit"]):
            check_revision(root / repo.name, repo)
        with TemporaryDirectory() as tmp:
            saved = Path(tmp) / "cases"
            capture(root, saved, False)
            shutil.copytree(saved / case, dest)


def scaffold(out: Path, directions, scenario: str, root=HERE.parent):
    require(not out.resolve().is_relative_to(INTEGRATIONS), "choose a workspace outside integrations/")
    with publication(out, None, marker="plan.json") as (_, stage):
        work = stage / "inputs"
        work.mkdir()
        cases = []
        for name in PROJECTS:
            if directions and name not in directions:
                continue
            if scenario in EXERCISES:
                cases.append({"id": name, "direction": name})
                exercise(root, name, EXERCISES[scenario][name], work / name)
                continue
            if scenario != "alternate":
                cases.append({"id": name, "direction": name})
                shutil.copytree(INTEGRATIONS / name / "sample", work / name)
            if scenario != "sample":
                cases.append({"id": "second-" + name, "direction": name})
                alternative(name, work / ("second-" + name))
        (stage / "plan.json").write_bytes(encoded({"schema": 1, "cases": cases}))
    return {"cases": len(cases), "scenario": scenario}
