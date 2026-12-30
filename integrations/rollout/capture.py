"""Run real TP publication, then transfer its resident BF16 words into a paged Llama."""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import os
import stat
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

from .policy import check_plan, decode, digest, encode, from_frame, identity, installed, require
from .run import FILES, LIMIT, command, projects

CASES = ("good", "misroute", "pending", "bad", "stale", "alias", "aba", "evict")


def demo_plan():
    """Predict the two expected SGD steps independently of either recording."""
    def words(start, step):
        result = []
        for i in range(32):
            # Unit input in column 1, squared loss on row 4. SGD at learning
            # rate 1/4 halves that one entry. The rest of each ramp is fixed.
            divisor = 64 * (2**step if i == 17 else 1)
            bits = pack(">f", (start + i) / divisor)
            require(bits[2:] == bytes(2), "inexact BF16 demonstration value")
            result.append(int.from_bytes(bits[:2], "big"))
        return result

    v0, v1 = 7, 8

    def call(request, version, tokens, past):
        return dict(request=request, version=version, adapter=0, tokens=tokens, past=past)

    plan = dict(schema="rollout-release-v1", model="demo/llama-cpu", layer=0,
                world=2, rows=8, cols=4, page=4, vocabSize=12,
                approved=[dict(version=v, gate=words(1, step), up=words(33, step))
                          for step, v in enumerate((v0, v1), 1)],
                requests=[call(10, v0, [1, 2, 3, 4, 5], 0), call(11, v0, [1, 2, 3, 4, 5, 6], 5),
                          call(12, v1, [1, 2, 3, 4, 7], 0), call(13, v1, [1, 2, 3, 4, 6], 4)])
    check_plan(plan)
    return plan


def _file(path):
    require(path.is_file() and not path.is_symlink(), "expected a regular JSON file")
    with path.open("rb") as handle:
        require(stat.S_ISREG(os.fstat(handle.fileno()).st_mode), "expected a regular JSON file")
        data = handle.read(LIMIT + 1)
    require(len(data) <= LIMIT, "JSON file too large")
    return data


def _train(dirs, tmp):
    """Capture the real trainer and fused rank files before extracting the typed trace."""
    trainer, _ = dirs
    raw, accepted = tmp / "producer", tmp / "verified"
    command(trainer, [trainer / ".venv/bin/python", "scripts/capture_release.py", raw], timeout=600)
    command(trainer, [sys.executable, "-BS", "scripts/accept.py", raw / "good.json", "--write", accepted],
            timeout=600)
    data = _file(accepted / "weights.json")
    report = decode(_file(accepted / "report.json"))
    sent = installed(decode(data))
    layout = dict(model="demo/llama-cpu", layer=0, rows=sent["projectionRows"], cols=sent["projectionCols"])
    for item, version in zip(report["coverage"], sent["releases"], strict=True):
        require(item["layer"] == 0 and item["version"] == version["version"] and
                item["digest"] == item["workerDigest"] == identity(layout, version)["weightsSHA256"],
                "safetensors content identity disagrees with the physical TP handoff")
    return data


def _transfer(cache, tmp, sent, case):
    """Load the receiver from measured worker rows. Never substitute the trainer's source."""
    changed = case == "misroute"
    if changed:
        # Staging fault after successful TP publication. Both consumer
        # readbacks and the cold reference will now see the wrong packet.
        sent = deepcopy(sent)
        before, after = sent["releases"]
        require(before["up"][17] != after["up"][17], "misroute requires a changed up[4,1]")
        after["up"][17] = before["up"][17]
    document = tmp / (case + ".json")
    destination = tmp / ("observed-" + case)
    document.write_bytes(encode(sent))
    command(cache, [cache / ".venv/bin/python", "scripts/capture_external.py",
                    "--releases", document, "--out", destination, "--case", "good" if changed else case],
            timeout=600)
    return destination


def _check_observer(captured, stamps):
    """Independently reconstruct the CPU canary's hook digests from raw BF16 readbacks."""
    layout = captured["layout"]
    rows, cols = layout["projectionRows"], layout["projectionCols"]
    shape = dict(model="canary", layer=0, rows=rows, cols=cols)

    def hashes(release, start, end):
        return {k + "Sha256": digest(pack(f"<{end - start}H", *release[k][start:end])) for k in ("gate", "up")}

    def measured(release):
        # The CPU receiver also reports two logical partitions of its dense
        # layer. Physical ranks are independently observed on the producer.
        half = rows * cols // 2
        shards = [dict(rank=i, **hashes(release, i * half, (i + 1) * half)) for i in range(2)]
        layer = dict(layer=0, width=cols, intermediate=rows, dtype="BF16", shards=shards,
                     digest=identity(shape, release)["weightsSHA256"], **hashes(release, 0, rows * cols))
        return dict(version=release["version"], layers=[layer])

    mounted = [measured(r) for r in captured["releases"]]
    calls = [dict(request=f["request"], **measured(from_frame(f))) for f in captured["events"] if f["op"] == "run"]
    require(stamps == dict(schema="hf-mount-v1", mounts=mounted, forwards=calls),
            "independent consumer hook stamps disagree with the installation or forward readbacks")


def capture(args):
    require(not os.path.lexists(args.out), "output must be a new directory")
    dirs = projects(args.root.resolve(strict=True))
    trainer, cache = dirs
    with TemporaryDirectory(prefix="lf-capture-") as tmp:
        work = Path(tmp).resolve()
        order = _file(args.plan) if args.plan else encode(demo_plan())
        check_plan(decode(order))
        command(trainer, ["lake", "build"])
        raw = _file(args.weights) if args.weights else _train(dirs, work)
        weights = decode(raw)
        require(weights.get("format") == "weight-sync-v1", "expected weight-sync-v1")
        snapshot = work / "weights.json"
        snapshot.write_bytes(raw)
        command(trainer, [sys.executable, "-BS", "scripts/verify.py", snapshot])
        require(len(weights["frames"]) == 2, "canary requires exactly two releases")
        sent = installed(weights)
        require((sent["projectionRows"], sent["projectionCols"]) == (8, 4), "canary requires 8 × 4 projections")
        observed = _transfer(cache, work, sent, args.case)
        cases = [args.case] if args.case != "all" else CASES
        wrong = _transfer(cache, work, sent, "misroute") if args.case == "all" else None
        outputs = {}
        for case in cases:
            directory = observed
            if args.case == "all":
                directory = wrong if case == "misroute" else observed / case
            files = {"release.json": order, "weights.json": raw}
            files.update({name: _file(directory / name) for name in ("cache.json", "audit.json")})
            _check_observer(decode(files["cache.json"]), decode(_file(directory / "bindings.json")))
            outputs[case] = files
        args.out.mkdir(mode=0o700)
        for case, files in outputs.items():
            destination = args.out
            if args.case == "all":
                destination = destination / case
                destination.mkdir(mode=0o700)
            for name in FILES:
                with (destination / name).open("xb") as handle:
                    handle.write(files[name])


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, required=True, help="trusted workspace with the pinned CPU environments")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--case", choices=(*CASES, "all"), default="good")
    cli.add_argument("--weights", type=Path, help="existing verified TP recording, requires --plan")
    cli.add_argument("--plan", type=Path, help="independently approved release.json")
    args = cli.parse_args()
    if args.weights and not args.plan:
        cli.error("supply the independent --plan when using your own --weights")
    try:
        capture(args)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
