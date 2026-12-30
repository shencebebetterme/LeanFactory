"""Measure two Gloo ranks using the original native release or an independent SGD update."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require
from factory.acceptance.trees import inventory, publication
from factory.projects import HERE, Failure
from integrations.engine import capture as engine

PROMPTS = dict(train=[3, 12, 15, 16, 17, 45, 48, 33], cold=[3, 4, 5, 6, 80], warm=[3, 4, 5, 6, 81])


def call(operation, *arguments):
    p = subprocess.run([sys.executable, "-EBS", "-m", operation, *arguments], cwd=HERE,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=3600)
    require(p.returncode == 0, f"{operation} failed: {(p.stderr or p.stdout)[-1700:]!r}")


def capture(root, out):
    repo = root / "lean-weight-sync"
    with TemporaryDirectory(prefix="lf-replicas-", dir="/tmp") as tmp:
        work = Path(tmp)
        job = engine.prepare(argparse.Namespace(base=None, candidate=None, projections=None, requests=None))
        (work / "job.json").write_bytes(encoded(job))
        (work / "prompts.json").write_bytes(encoded(PROMPTS))
        engine.invoke(repo, work, "prepare.py")
        require(inventory(work / "planned/weights") == inventory(engine.BASE / "sample/scheduler/weights"),
                "the seed changed, check your runtime versions")
        with publication(out, None, marker="capture.json") as (_, stage):
            for scenario in ("matched", "collision"):
                target = work / scenario
                options = ["--candidate", work / "model1"] if scenario == "matched" else []
                call("integrations.pretrained.run", "--root", root, "--checkpoint", work / "model0",
                     "--prompts", work / "prompts.json", "--out", target, "--world", "2",
                     "--model", engine.DEFAULT["model"], *options)
                call("integrations.serving.pack", "--root", root, "--device", target / "good",
                     "--capture", "reset", "--blocks", "6", "--block-size", "4", "--out", stage / scenario)
            (stage / "capture.json").write_bytes(encoded(dict(model=engine.DEFAULT["model"],
                                                          versions=engine.DEFAULT["versions"],
                                                          world=2, prompts=PROMPTS)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        capture(args.root.resolve(), args.out)
    except (Failure, OSError, ValueError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
