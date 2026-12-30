"""Capture a fresh, local 2-release Llama deployment for the fleet verifier."""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from .common import (FLEET_SCHEMA, HUB, NAME, PROMPTS, REPO, REVISION, checkpoint, directory, encode, fingerprint,
                     geometry, need, parse, read, schedule, write)

HERE = Path(__file__).resolve().parent


def release_versions(first, second=None):
    if second is None:
        second = first + 1
    need(type(first) is int and type(second) is int and 0 <= first < second < 2**31,
         "expected two increasing 31-bit release versions")
    return [first, second]


def make_order(args):
    need(sys.platform == "linux", "the CPU capture uses Linux Gloo and abstract IPC sockets")
    need(1 <= args.world <= 8, "expected 1 to 8 ranks")
    ids = release_versions(args.first_version, args.second_version)
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@-]{0,127}", args.model), "invalid model ID")
    public = args.model == NAME
    need(not public or not (args.candidate or args.prompts), "provide a distinct model ID for alternate branches")
    base = directory(args.checkpoint)
    files = checkpoint(base, public)
    config = geometry(base, args.world)
    prompts = parse(read(args.prompts, 65536)) if args.prompts else PROMPTS
    calls = schedule(prompts, config, ids)
    order = dict(base=dict(directory=str(base), files=files), versions=ids, geometry=config, model=args.model,
                 world=args.world, requests=calls, prompts=prompts, controls=args.controls)
    if args.candidate:
        other = directory(args.candidate)
        need(geometry(other, args.world) == config, "incompatible checkpoint geometries")
        order["candidate"] = dict(directory=str(other), files=checkpoint(other, False))
    return order


def projection_digests(paths, config):
    """Read original BF16 slices independently of PyTorch names and the loader."""
    names = {f"model.layers.{i}.mlp.{p}_proj.weight" for p in ("gate", "up")
             for i in range(config["num_hidden_layers"])}
    rows, cols = config["intermediate_size"], config["hidden_size"]
    observed = {}
    for path in paths:
        with os.fdopen(os.open(path, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY), "rb") as f:
            size = int.from_bytes(f.read(8), "little")
            need(1 < size <= 16 << 20, "invalid Safetensors header")
            header = parse(f.read(size))
            for key in names.intersection(header):
                tensor = header[key]
                need(key not in observed and tensor["dtype"] == "BF16" and tensor["shape"] == [rows, cols],
                     "invalid or duplicate monitored matrix")
                start, stop = tensor["data_offsets"]
                need(type(start) is type(stop) is int and 0 <= start < stop and stop - start == rows * cols * 2,
                     "invalid projection offsets")
                f.seek(8 + size + start)
                data = f.read(stop - start)
                need(len(data) == stop - start, "truncated checkpoint projection")
                observed[key] = sha256(data).hexdigest()
    need(observed.keys() == names, "missing original layer projections")
    return observed


def bind_checkpoints(job, work):
    config = job["geometry"]
    matched = {}
    for role, version in zip(("base", "candidate"), job["versions"], strict=True):
        if role not in job:
            continue
        source = job[role]
        original = Path(source["directory"])
        refs = [original / name for name in source["files"] if name.endswith(".safetensors")]
        projected = work / "good" / "weights" / f"trainer-v{version}.safetensors"
        expected = projection_digests(refs, config)
        need(expected == projection_digests([projected], config), "checkpoint mismatch at the trainer snapshot")
        need(checkpoint(original, job["model"] == NAME) == source["files"], "checkpoint changed during capture")
        matched[role] = len(expected)
    return matched


def launch(root, repo, module, work):
    path = root / repo
    need(path.is_dir() and not path.is_symlink(), "expected a trusted sibling project")
    python = path / ".venv/bin/python"
    need(python.is_file(), f"missing pinned {repo} CPU environment")
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "LD_LIBRARY_PATH")}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", DO_NOT_TRACK="1", HF_HUB_DISABLE_TELEMETRY="1",
               VLLM_NO_USAGE_STATS="1", VLLM_LOGGING_LEVEL="ERROR", GLOO_SOCKET_IFNAME="lo",
               VLLM_HOST_IP="127.0.0.1", VLLM_RPC_BASE_PATH="@lf-pretrained",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(work), XDG_CACHE_HOME=str(work / "cache"),
               TORCHINDUCTOR_CACHE_DIR=str(work / "kernels"), TRITON_CACHE_DIR=str(work / "triton"))
    args = [python, "-IB", HERE / module, root, work]
    with (work / (module + ".log")).open("xb+") as log:
        with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=env, cwd=work,
                              start_new_session=True) as process:
            try:
                code = process.wait(timeout=1800)
            except (KeyboardInterrupt, subprocess.TimeoutExpired):
                os.killpg(process.pid, signal.SIGKILL)
                raise
        if code:
            log.seek(max(0, log.tell() - 3000))
            raise ValueError(f"{module} failed ({code})\n" + log.read().decode(errors="replace"))


def fault(work, job):
    """Check the actual changed bytes and the two independent fault deliveries."""
    good, worker, wrong = [work / x for x in ("good", "worker", "misroute")]
    expected, observed = good / "weights", worker / "weights"
    names = {x.name for x in expected.glob("*.safetensors")}
    need(names == {x.name for x in observed.glob("*.safetensors")}, "fault control file layout")
    changed = [n for n in names if fingerprint(expected / n) != fingerprint(observed / n)]
    need(len(changed) == 1 and read(expected / "release.json") == read(wrong / "weights/release.json"),
         "expected one altered worker file and one unaltered publication")
    layer = job["geometry"]["num_hidden_layers"] - 1
    rows = job["geometry"]["intermediate_size"]
    cols = job["geometry"]["hidden_size"]
    v, rank = job["versions"][-1], job["world"] - 1
    need(changed[0].startswith(f"rank-{rank}-v{v}-"), "wrong rank changed")
    raw, altered = (read(folder / changed[0], 32 << 20) for folder in (expected, observed))
    end = 8 + int.from_bytes(raw[:8], "little")
    tensor = parse(raw[8:end])[f"model.layers.{layer}.mlp.gate_up_proj.weight"]
    need(tensor["dtype"] == "BF16" and tensor["shape"] == [2 * rows // job["world"], cols],
         "unexpected fused fault shape")
    offset = end + tensor["data_offsets"][1] - 2
    need(raw[:offset] == altered[:offset] and raw[offset + 1:] == altered[offset + 1:]
         and raw[offset] ^ altered[offset] == 1, "expected exactly one low bit changed")
    need(read(good / "audit.json") == read(worker / "audit.json") == read(wrong / "audit.json") and
         read(worker / "bindings.json") == read(wrong / "bindings.json") != read(good / "bindings.json"),
         "independent controls did not isolate the same weight error")
    before, after = [struct.unpack_from("<H", data, offset)[0] for data in (raw, altered)]
    return dict(version=v, layer=layer, rank=rank, part="up", sourceRow=rows - 1, column=cols - 1,
                workerRow=2 * rows // job["world"] - 1, wanted=before, found=after)


def summarize(work, job, cases):
    g = job["geometry"]
    pub = parse(read(work / "training.json"))
    service = parse(read(work / "serving.json"))
    good = work / "good"
    runs = [s for s in parse(read(good / "audit.json"))["steps"] if s["event"]["op"] == "run"]
    calls = service["measurements"]["good"]["calls"]
    cold = [x["lastLogitsSHA256"] for x in calls[::2]]
    source = [x["denseLastLogitsSHA256"] for x in pub["probes"]]
    files = {s: {n: fingerprint(work / s / n)["sha256"]
                 for n in ("fleet.json", "weights/release.json", "audit.json", "bindings.json")} for s in cases}
    details = dict(schema=1, fleetSchema=FLEET_SCHEMA, model=job["model"], checkpoint=job["base"]["files"],
                   workloadSHA256=sha256(encode(job["prompts"])).hexdigest(), versions=job["versions"],
                   world=job["world"], layers=g["num_hidden_layers"], width=g["hidden_size"],
                   intermediate=g["intermediate_size"], vocabSize=g["vocab_size"],
                   comparedWords=4 * g["num_hidden_layers"] * g["hidden_size"] * g["intermediate_size"],
                   freshTokens=sum(x["total"] - x["past"] for x in job["requests"]),
                   reusedTokens=sum(x["past"] for x in job["requests"]),
                   physicalReads=sum(len(lane["reads"]) for x in runs for lane in x["lanes"]),
                   physicalWrites=sum(len(lane["writes"]) for x in runs for lane in x["lanes"]),
                   coldMatchesTrainer=cold == source, producer=pub, consumer=service, inputs=files)
    if job["model"] == NAME:
        details["source"] = dict(repo=REPO, revision=REVISION)
    if "candidate" in job:
        details["candidate"] = job["candidate"]["files"]
    if job["controls"]:
        details["fault"] = fault(work, job)
    return details


def capture(args):
    root = directory(args.root)
    need(not os.path.lexists(args.out), "choose a new output directory")
    parent = directory(args.out.parent)
    job = make_order(args)
    for role in ("base", "candidate"):
        if role in job:
            need(not parent.is_relative_to(job[role]["directory"]), "keep outputs outside model directories")
    cases = ("good", "misroute", "worker") if args.controls else ("good",)
    with TemporaryDirectory(dir=parent, prefix=".llama-") as tmp:
        work = Path(tmp)
        write(work / "job.json", job)
        for case in cases:
            if case != "misroute":
                (work / case / "weights").mkdir(parents=True)
        launch(root, "lean-weight-sync", "producer.py", work)
        matched = bind_checkpoints(job, work)
        # Freeze the manifest pin and planned request slots before inference.
        for case in cases:
            manifest = work / case / "weights/release.json"
            write(work / case / "fleet.json", dict(schema=FLEET_SCHEMA, model=job["model"],
                  manifestSHA256=fingerprint(manifest)["sha256"], requests=job["requests"]))
        launch(root, "lean-kv-cache", "consumer.py", work)
        summary = summarize(work, job, cases)
        summary["checkedCheckpointMatrices"] = matched
        args.out.mkdir(mode=0o700)
        for case in cases:
            (work / case).rename(args.out / case)
        write(args.out / "summary.json", summary)
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HUB.parent, help="trusted parent of both sibling projects")
    cli.add_argument("--checkpoint", type=Path, required=True, help="local Llama model and config")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--controls", action="store_true", help="also record a loader fault and a worker fault")
    cli.add_argument("--model", default=NAME, help="release ID. The default enforces the public model pins")
    cli.add_argument("--world", type=int, default=3, help="number of vLLM MLP TP processes")
    cli.add_argument("--first-version", type=int, default=41, help="base version (default 41)")
    cli.add_argument("--second-version", type=int, help="candidate version (default first version plus one)")
    cli.add_argument("--prompts", type=Path, help="JSON file with train, cold, warm integer token lists")
    cli.add_argument("--candidate", type=Path, help="alternate local checkpoint in place of a CPU SGD step")
    args = cli.parse_args()
    try:
        report = capture(args)
        sys.stdout.buffer.write(encode(report))
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError,
            subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
