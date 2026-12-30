"""Exercise capture and verify the generated bundles in a fresh trusted CCTP build."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from factory.acceptance.protocol import encoded, require, sha
from factory.projects import Failure
from . import test_capture
from .collect import collect


def isolated(source, target, module="CCTP"):
    """Build a private copy, without changing the sibling checkout or using its cached proofs."""
    target.mkdir()
    for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json", module + ".lean"):
        shutil.copyfile(source / name, target / name)
    shutil.copytree(source / module, target / module)
    (target / "scripts").mkdir()
    for script in (source / "scripts").glob("*.py"):
        shutil.copyfile(script, target / "scripts" / script.name)
    return target


def command(project, argv, expected=0):
    env = {k:v for k, v in os.environ.items() if k not in
           ("LEAN_PATH", "LEAN_SRC_PATH", "ELAN_TOOLCHAIN", "PYTHONPATH", "PYTHONHOME")}
    env.setdefault("LEAN_NUM_THREADS", "4")
    result = subprocess.run(list(map(str, argv)), capture_output=True, env=env, cwd=project, timeout=240)
    require(result.returncode == expected, f"unexpected {argv[0]} status {result.returncode}")
    return result.stdout


def reconcile(project, case, rpc, bundle, expected=0):
    paths = [case / "registration.json", case / "orders.json",
             rpc / "source.json", rpc / "destination.json", rpc / "journal.json", case / "responses"]
    cmd = [sys.executable, "-BS", "scripts/iris.py", *paths]
    issued = command(project, [*cmd, "--write", bundle], expected)
    report = json.loads(issued)
    require(report["accepted"] is (expected == 0), "wrong joint verdict")
    if expected == 3:
        require(not bundle.exists() and report["pending"] and not report["verified"], "unexpected pending proof")
        return
    require(report["verified"] and (bundle / "Proof.lean").is_file(), "missing kernel replay")
    require(issued == command(project, [*cmd, "--verify", bundle], expected), "proof replay differed")
    require((bundle / "deployment.json").exists() == (expected == 0), "invalid deployment handoff")
    if expected == 1:
        require(not report["checks"]["consumed"] and all(report["rpcChecks"].values()),
                "attestation substitution was not isolated")


def credit(root, ledger, rpc, feeds):
    """Optional direct test of these exact collector outputs with the merchant SQLite fixture."""
    from integrations.credit.capture import inputs, sqlite_export

    repo = isolated(ledger.resolve(), root / "lean-stablecoin-ledger", "StablecoinLedger")
    original = root / "sql"
    inputs(rpc, original, [rpc / "destination.json"], sqlite_export(repo))
    statuses = []
    for i, (feed, status, code) in enumerate(zip(feeds, ("accepted", "refuted", "pending"), (0, 1, 3), strict=True)):
        case = shutil.copytree(original, root / f"input-{i}")
        shutil.copytree(feed, case / "iris")
        output = root / f"out-{i}"
        command(test_capture.HERE.parents[1], [sys.executable, "-BS", "-m", "integrations.credit.run",
                "--input", case, "--out", output, "--root", root], code)
        result = json.loads((output / "result.json").read_bytes())
        require(result["status"] == status and bool(result.get("credits")) == (code == 0),
                "incorrect merchant outcome")
        statuses.append(status)
    return statuses


def integration(cctp, ledger=None):
    sample = test_capture.SAMPLE
    source = cctp.resolve()
    for name in ("orders.json", "registration.json"):
        require((sample / name).read_bytes() == (source / "examples/iris" / name).read_bytes(),
                "merchant sample changed")
    rpc = source / "examples/rpc-plain"
    with TemporaryDirectory(prefix="iris-local-") as tmp:
        root = Path(tmp)
        project = isolated(source, root / "lean-cctp")
        command(project, ["lake", "--wfail", "build"])
        orders = sample / "orders.json"
        registration = sample / "registration.json"
        iris = root / "iris"
        report = collect(registration, orders, iris, archive=sample / "curl")
        require(report == collect(registration, orders, iris, archive=source / "examples/iris/responses", verify=True),
                "native manifest and curl pairs differ")
        bundle = root / "accepted"
        reconcile(project, iris, rpc, bundle)
        manifest = (bundle / "deployment.json").read_bytes()
        require(manifest == (rpc / "deployment.json").read_bytes(), "links differ from original plain exercise")
        bridge = root / "bridge"
        command(project, [sys.executable, "-BS", "scripts/rpc.py", bundle / "deployment.json",
                          rpc / "source.json", rpc / "destination.json", rpc / "journal.json", "--write", bridge])
        require((bundle / "Proof.lean").read_bytes().startswith((bridge / "Proof.lean").read_bytes()),
                "joint proof does not contain the original bridge proof")

        # Preserve real local bytes but attach the other payment's signature.
        # Capture validates their shape. Only the destination proof sees the substitution.
        swapped = shutil.copytree(sample / "curl", root / "swapped")
        standard, fast = (json.loads((swapped / name).read_bytes()) for name in ("002.body", "003.body"))
        fast["messages"][0]["attestation"] = standard["messages"][0]["attestation"]
        (swapped / "003.body").write_bytes(encoded(fast))
        altered = root / "altered"
        require(collect(registration, orders, altered, archive=swapped)["status"] == "complete",
                "expected well-formed archive")
        reconcile(project, altered, rpc, root / "rejected", 1)

        partial = root / "partial"
        partial.mkdir()
        for name in ("001.meta","001.body","002.meta","002.body"):
            shutil.copyfile(sample / "curl" / name, partial / name)
        waiting = root / "waiting"
        require(collect(registration, orders, waiting, archive=partial)["status"] == "pending",
                "waiting response was counted as complete")
        reconcile(project, waiting, rpc, root / "not-issued", 3)
        result = dict(deploymentSHA256=sha(manifest), accepted=True, rejectedSubstitution=True,
                      pendingWithheld=True, origin=report["origin"])
        if ledger:
            result["merchant"] = credit(root, ledger, rpc, (iris, altered, waiting))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--cctp", type=Path, default=Path(__file__).resolve().parents[3] / "lean-cctp",
                        help="trusted lean-cctp checkout")
    parser.add_argument("--ledger", type=Path, help="also exercise the joint merchant checker with this trusted checkout")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_capture)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        return 1
    try:
        sys.stdout.buffer.write(encoded(integration(args.cctp, args.ledger)))
    except (Failure, OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
