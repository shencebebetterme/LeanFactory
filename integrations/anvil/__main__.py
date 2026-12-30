"""Check two journal variants with archived data or two isolated fresh Anvil nodes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import signal
import subprocess
from tempfile import TemporaryDirectory
from threading import Event

from factory.acceptance.protocol import encoded
from factory.acceptance.runner import projects
from factory.acceptance.trees import publication, read_document
from factory.projects import HERE as HUB, Failure, check_revision

from .evidence import books, compile_plan, execute, replace
from .install import COMMIT, command, require
from .local import DESTINATION, SOURCE, clean_env, launch
from .reader import Reader
from .review import FIXTURE, invoke, pair, restore


def negatives(root, stage, readers, b, token, selection, anchor, snapshot):
    inputs = stage / "request"
    short = readers(drop=True)
    missing = invoke(root, inputs, stage / "incomplete", 2, short)
    require(short[1].injected and missing["reason"] == "block receipt count mismatch",
            "expected rejection of a missing background receipt")
    # Hold one actual eth_call, replace the chain using our private control
    # connection, then send the original hash to the same live node unchanged.
    ready, resume = Event(), Event()
    block_hash = b.header(int(anchor["number"], 16) + 1)["hash"]
    changing = readers(pause=(block_hash, ready, resume))
    with ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(invoke, root, inputs, stage / "reorg", 2, changing)
        try:
            require(ready.wait(20), "collector did not pin a balance read to the minted block")
            fork = replace(b, anchor, snapshot, token, selection["destination"][0])
        finally:
            resume.set()
        interrupted = running.result()
    require(changing[1].errors == [{"method": "eth_call", "code": -32001}]
            and "destination eth_call" in interrupted["reason"], "stale canonical read did not fail")
    lost = invoke(root, inputs, stage / "retry", 3, readers())
    require(lost["reason"] == "waiting for destination receipt " + selection["destination"][0],
            "expected pending receipt after the replacement branch")
    return dict(dropBackgroundReceipt=missing, duringReorg=interrupted, afterReorg=lost, replacement=fork)


def live(root, tools, stage):
    # Keep IPC paths short, private and independent of the requested output path.
    with TemporaryDirectory(prefix="lf-anvil-", dir="/tmp") as private:
        work = Path(private)
        argv = command(root, tools, clean_env(work))
        plan = compile_plan(root, work)
        route = plan["registration"]["route"]
        with launch(argv, work, SOURCE) as a, launch(argv, work, DESTINATION) as b:
            selection, anchor, snapshot, balances = execute(plan, a, b)
            inputs = stage / "request"
            books(root, work, inputs, plan, a, b, selection, anchor)

            def readers(**fault):
                return Reader(a, route["burnToken"]), Reader(b, route["mintToken"], **fault)

            summary = pair(root, inputs, stage, readers)
            summary.update(anvil=COMMIT, balances=balances,
                           controls=negatives(root, stage, readers, b, route["mintToken"],
                                              selection, anchor, snapshot))
            (stage / "deployed.json").write_bytes(encoded(dict(source=a.codes, destination=b.codes)))
        require(a.process.poll() is not None and b.process.poll() is not None, "Anvil cleanup failed")
        return summary


def run(root, out, use_nodes, tools=None):
    require(not out.resolve().is_relative_to(FIXTURE), "keep outputs outside the recording")
    selected = projects(["credit"])
    for p in selected:
        check_revision(root / p.name, p)
    with publication(out, None, marker="summary.json") as (_, stage):
        if use_nodes:
            summary = live(root, tools, stage)
        else:
            restore(stage / "request")
            summary = pair(root, stage / "request", stage)
        expected = read_document(FIXTURE / "expected-live.json")
        if use_nodes:
            require(summary == expected and (stage / "deployed.json").read_bytes() ==
                    (FIXTURE / "deployed.json").read_bytes(), "Anvil result differs from the reference run")
        else:
            for key in ("selectionSHA256", "intentSHA256", "decisions"):
                require(summary[key] == expected[key], "recorded decision differs from the live run")
        for p in selected:
            check_revision(root / p.name, p)
        (stage / "summary.json").write_bytes(encoded(summary))
    return summary


def stop(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HUB.parent, help="trusted pinned workspace")
    parser.add_argument("--tools", type=Path, help="directory created by integrations.anvil.install")
    parser.add_argument("--out", type=Path, required=True, help="new directory for both reviews")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="deploy on two private local test chains")
    mode.add_argument("--recorded", action="store_true", help="replay the included native Anvil recording")
    args = parser.parse_args()
    if args.tools and not args.live:
        parser.error("--tools is for --live only")
    signal.signal(signal.SIGTERM, stop)
    try:
        run(args.root.resolve(), args.out, args.live, args.tools.resolve() if args.tools else None)
    except (Failure, OSError, LookupError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print("Verified accepted and refuted reviews" + (" plus local RPC faults" if args.live else ""))


if __name__ == "__main__":
    main()
