"""Record real V1 scheduler metadata on CPU. Keep the owner order independent."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import digest, encoded, require
from factory.acceptance.trees import inventory, read_document
from factory.projects import HERE, Failure
from .check import delivery
from .demo import BASE, NATIVE, stage
from .policy import validate
from .run import inputs


def live(python, argv, cwd, work):
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "LD_LIBRARY_PATH")}
    env.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1", VLLM_NO_USAGE_STATS="1",
               VLLM_LOGGING_LEVEL="ERROR", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               VLLM_CACHE_ROOT=str(work / "vllm-cache"), XDG_CACHE_HOME=str(work / "cache"),
               VLLM_HOST_IP="127.0.0.1", GLOO_SOCKET_IFNAME="lo")
    # Keep sockets and rendezvous files on the host even for a long, shared output path.
    with TemporaryDirectory(dir="/tmp", prefix="v1-") as scratch:
        env.update(TMPDIR=scratch, VLLM_RPC_BASE_PATH=scratch)
        result = subprocess.run([python, "-EBs", *argv], stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=1200, cwd=cwd, env=env)
    if result.returncode:
        note = (result.stderr or result.stdout)[-5000:].decode("utf-8", errors="replace")
        raise Failure(f"live recorder failed with {result.returncode}: {note}")


def capture(args):
    root = args.root.resolve()
    repo = root / "lean-weight-sync"
    python = repo / ".venv/bin/python"
    require(python.is_file() and not repo.is_symlink(), "expected the trusted vLLM CPU environment")
    require(not os.path.lexists(args.out), "use a new output directory")
    if args.input:
        require(not args.input.is_symlink() and not args.out.resolve().is_relative_to(args.input.resolve()),
                "use disjoint input and output directories")
    modes = NATIVE if args.case == "all" else (args.case,)
    parent = args.out.parent.resolve(strict=True)
    with TemporaryDirectory(prefix=".vllm-", dir=parent) as tmp:
        work = Path(tmp)
        if args.input:
            base = work / "approved"
            inventory(args.input, base, limit=1 << 40)
        else:
            # The example order pins both real worker files and trainer files.
            pinned = (BASE / "recordings/order.json").read_bytes()
            raw = work / "trainer"
            live(python, ["scripts/capture_release.py", raw], repo, work)
            base = work / "approved"
            base.mkdir()
            stage(raw, base)
            require((base / "vllm.json").read_bytes() == pinned, "example order changed")
        original, order, manifest = inputs(base)
        require("schedule.json" not in original, "supply unscheduled inputs only")
        pin = original["vllm.json"]["sha256"]
        require(args.expect_order is None or digest(args.expect_order) == pin, "order pin mismatch")
        require(order["manifestSHA256"] == original["weights/release.json"]["sha256"],
                "manifest was not approved")
        require([u["version"] for u in manifest["releases"]] ==
                list(dict.fromkeys(r["version"] for r in order["requests"])), "unmatched release groups")
        report, _ = delivery(root, base, work)
        require(report["accepted"], "handoff failed. Check the worker files before scheduling")
        target = work / "collected"
        target.mkdir()
        for mode in modes:
            case = target / mode
            require(inventory(base, case, limit=1 << 40) == original, "approved inputs changed")
        live(python, [BASE / "native.py", *(target / m for m in modes)], work, work)
        for mode in modes:
            case = target / mode
            observed = inventory(case, limit=1 << 40)
            require(observed.keys() == original.keys() | {"schedule.json"} and
                    all(observed[k] == v for k, v in original.items()), "recorder changed approved inputs")
            validate(read_document(case / "schedule.json", 4 << 20))
        args.out.mkdir(mode=0o700)
        selected = target if args.case == "all" else target / modes[0]
        for child in sorted(selected.iterdir(), key=lambda p: p.name == "schedule.json"):
            child.rename(args.out / child.name)
    return dict(captured=list(modes), scope="scheduler only", orderSHA256=pin)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--input", type=Path, help="approved vllm.json and weights directory, without a schedule")
    cli.add_argument("--expect-order", help="independent SHA-256 of the order bytes")
    cli.add_argument("--case", choices=(*NATIVE, "all"), default="all")
    args = cli.parse_args()
    try:
        sys.stdout.buffer.write(encoded(capture(args)))
    except (Failure, OSError, ValueError, TypeError, LookupError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
