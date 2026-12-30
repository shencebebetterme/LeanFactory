"""Run stock vLLM CPU engines with a local BF16 Llama and two frozen releases."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.trees import directory, inventory, read_document
from factory.projects import HERE, Failure
from integrations.pretrained.common import checkpoint, fingerprint, geometry
from integrations.pretrained.run import projection_digests
from integrations.vllm.policy import fields, ids, plan
from integrations.vllm.run import inputs

BASE = Path(__file__).resolve().parent
CASES = ("reset", "stale", "drift")
DEFAULT = dict(model="local/llama-64-bf16", versions=[41, 42],
               cold=[*range(3, 38), 80], warm=[*range(3, 38), 81])


def prepare(args):
    """Establish intent from owner input, independently of all engine observations."""
    job = {}
    if args.base or args.candidate or args.projections or args.requests:
        require(args.base and (args.candidate or args.projections) and args.requests,
                "supply --base, --requests and either --candidate or --projections")
        for key in (("base", "candidate") if args.candidate else ("base",)):
            path = getattr(args, key)
            with directory(path):
                require(args.out is None or not args.out.resolve().is_relative_to(path.resolve()),
                        "out overlaps checkpoint")
                job[key] = dict(directory=str(path.resolve()), files=checkpoint(path, False))
                dims = geometry(path, 1)
                require(job.setdefault("geometry", dims) == dims, "different model architectures")
        if args.projections:
            with directory(args.projections.parent):
                job["projections"] = dict(path=str(args.projections.absolute()), **fingerprint(args.projections))
        intent = read_document(args.requests, 1 << 16)
    else:
        intent = DEFAULT
        dims = dict(hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                    num_attention_heads=1, num_key_value_heads=1, vocab_size=128, max_position_embeddings=128)
        job["geometry"] = dims
    fields(intent, "model", "versions", "cold", "warm")
    require(dims["max_position_embeddings"] >= 64 and 2 <= dims["num_hidden_layers"] <= 32
            and dims["hidden_size"] // dims["num_attention_heads"] in (64, 128)
            and dims["hidden_size"] <= 1024 and dims["intermediate_size"] % 32 == 0
            and 2 <= dims["vocab_size"] <= 65536, "unsupported CPU Llama dimensions")
    versions = intent["versions"]
    ids(versions, 2, 2)
    require(versions[0] < versions[1], "expected two increasing publication versions")
    job["versions"] = versions
    cold, warm = intent["cold"], intent["warm"]
    for seq in cold, warm:
        ids(seq, 33, 62)
        require(max(seq) < dims["vocab_size"], "prompt ID outside vocabulary")
    require(cold != warm and cold[:32] == warm[:32], "need distinct prompts sharing a full 32-token block")
    requests = [dict(request=2*i+j, version=v, tokens=list(tokens), past=j*32)
                for i, v in enumerate(versions) for j, tokens in enumerate((cold, warm))]
    job["order"] = plan(dict(schema="vllm-prefix-order-v1", model=intent["model"], blockSize=32,
                             numBlocks=12, manifestSHA256="0"*64, requests=requests))
    return job


def original_projections(job, work):
    """Also read the original byte slices independently of the model loader."""
    if "base" not in job:
        return
    for i, role in enumerate(("base", "candidate")):
        if role in job:
            info = job[role]
            path = Path(info["directory"])
            files = [path / k for k in info["files"] if k.endswith(".safetensors")]
            require(checkpoint(path, False) == info["files"], "checkpoint changed")
        else:
            info = job["projections"]
            path = Path(info["path"])
            require(fingerprint(path)["sha256"] == info["sha256"], "candidate projections changed")
            files = [path]
        version = job["order"]["requests"][2*i]["version"]
        target = work / "planned/weights" / f"trainer-{version}.safetensors"
        require(projection_digests(files, job["geometry"]) == projection_digests([target], job["geometry"]),
                "source projections changed during materialization")


def invoke(repo, scratch, script, *params):
    env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "LD_LIBRARY_PATH") if k in os.environ}
    env.update(HOME=str(scratch), TMPDIR=str(scratch), XDG_CACHE_HOME=str(scratch / "cache"),
               TORCHINDUCTOR_CACHE_DIR=str(scratch / "torch"), TRITON_CACHE_DIR=str(scratch / "triton"),
               VLLM_CACHE_ROOT=str(scratch / "vllm-cache"), VLLM_RPC_BASE_PATH=str(scratch),
               HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1", VLLM_NO_USAGE_STATS="1",
               VLLM_LOGGING_LEVEL="ERROR", VLLM_HOST_IP="127.0.0.1", GLOO_SOCKET_IFNAME="lo",
               VLLM_CPU_OMP_THREADS_BIND="nobind", VLLM_ENABLE_V1_MULTIPROCESSING="0",
               MKL_NUM_THREADS="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    result = subprocess.run([repo / ".venv/bin/python", "-IB", BASE / script, repo, *params],
                            cwd=scratch, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=1200)
    if result.returncode:
        # vLLM emits the worker's exception on stdout and its driver's traceback on stderr.
        stage = f"{script} {params[0]}" if params else script
        detail = b"\n".join((result.stdout[-6000:], result.stderr[-4000:])).decode("utf-8", errors="replace")
        raise Failure(f"{stage} failed ({result.returncode})\n{detail}")


def capture(args):
    repo = args.root.resolve() / "lean-weight-sync"
    require(not repo.is_symlink() and (repo / ".venv/bin/python").is_file(), "missing vLLM CPU environment")
    require(args.out is not None or args.case == "plan", "provide --out NEW")
    require(args.out is None or not os.path.lexists(args.out), "use a new output directory")
    job = prepare(args)
    cases = CASES if args.case == "all" else (args.case,)
    with TemporaryDirectory(prefix="lf-cpu-", dir="/tmp") as tmp:
        work = Path(tmp)
        (work / "job.json").write_bytes(encoded(job))
        invoke(repo, work, "prepare.py")
        original_projections(job, work)
        original, order, _ = inputs(work / "planned")
        pin = original["vllm.json"]["sha256"]
        require(args.expect_order is None or digest(args.expect_order) == pin, "unexpected approval digest")
        if args.case == "plan":
            if args.out is not None:
                args.out.mkdir(mode=0o700)
                (args.out / "scheduler").mkdir(mode=0o700)
                (args.out / "scheduler/vllm.json").write_bytes(encoded(order))
            return dict(order=order, orderSHA256=pin)
        # Each cold version starts from its own checkpoint in a separate OS process.
        for run in ("first", "second", *cases):
            invoke(repo, work, "native.py", run)
        cold, second = (read_document(work / (p + ".json")) for p in ("first", "second"))
        first_runs, second_runs = cold.pop("runs"), second.pop("runs")
        require(cold == second == dict(schema="vllm-generation-v1", prefixCaching=False, model=order["model"],
                                       orderSHA256=pin, vocabulary=job["geometry"]["vocab_size"]),
                "inconsistent cold reference configuration")
        cold["runs"] = first_runs + second_runs
        payload = encoded(cold)
        for mode in cases:
            folder = work / mode
            (folder / "cold.json").write_bytes(payload)
            observed, _, _ = inputs(folder / "scheduler")
            require(observed.keys() == original.keys() | {"schedule.json"} and
                    all(observed[k] == v for k, v in original.items()),
                    "the worker's complete BF16 basis response differed from the approved projection")
        target = args.out.resolve()
        with TemporaryDirectory(prefix=".generation-", dir=target.parent) as staging:
            stage = Path(staging) / "evidence"
            if args.case == "all":
                stage.mkdir()
                for mode in cases:
                    inventory(work / mode, stage / mode, limit=1 << 30)
            else:
                inventory(work / args.case, stage, limit=1 << 30)
            require(not os.path.lexists(target), "output appeared during capture")
            stage.rename(target)
    return dict(captured=list(cases), orderSHA256=pin, coldSHA256=sha(payload))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, help="fresh directory under an existing parent. A plan writes scheduler/vllm.json")
    cli.add_argument("--case", default="reset", choices=(*CASES, "all", "plan"))
    cli.add_argument("--base", type=Path)
    branch = cli.add_mutually_exclusive_group()
    branch.add_argument("--candidate", type=Path, help="second complete Llama checkpoint")
    branch.add_argument("--projections", type=Path, help="second version's complete split trainer gate/up Safetensors")
    cli.add_argument("--requests", type=Path, help="JSON with model, versions, cold and warm")
    cli.add_argument("--expect-order", help="SHA-256 printed by an independent plan run")
    args = cli.parse_args()
    try:
        sys.stdout.buffer.write(encoded(capture(args)))
        return 0
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError, RuntimeError,
            subprocess.TimeoutExpired) as exc:
        print(f"generation capture failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
