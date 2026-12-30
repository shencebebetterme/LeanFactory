"""Train the second publication and capture actual vLLM MLP TP buffers on Gloo."""
from __future__ import annotations

from contextlib import ExitStack
from datetime import timedelta
from hashlib import sha256
import importlib.metadata
import os
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import need, parse, read, write
from checkpoint import bytes_of, model_for, parts
import torch
from torch import distributed as dist
from torch.utils._python_dispatch import TorchDispatchMode


def loss(model, ids):
    x = torch.tensor([ids])
    logits = model(input_ids=x, use_cache=False).logits
    return torch.nn.functional.cross_entropy(logits[0, :-1].float(), x[0, 1:])


def update(model, job):
    """The only trainable parameters are the exported gate/up projections."""
    if job.get("candidate"):
        alternate = model_for(job, "candidate")
        candidate = alternate.state_dict()
        for name, src in model.state_dict().items():
            dst = candidate[name]
            if not name.endswith((".mlp.gate_proj.weight", ".mlp.up_proj.weight")):
                need(torch.equal(src.view(torch.uint8), dst.view(torch.uint8)), "untracked parameter change")
        return alternate, dict(mode="external")
    params = [p for pair in parts(model).values() for p in pair]
    for p in params:
        p.requires_grad_(True)
    optimizer = torch.optim.SGD(params, lr=0.001, foreach=False)
    optimizer.zero_grad(set_to_none=True)
    initial = loss(model, job["prompts"]["train"])
    initial.backward()
    need(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in params),
         "missing or non-finite gradient")
    optimizer.step()
    optimizer.zero_grad(set_to_none=True)
    model.requires_grad_(False)
    final = loss(model, job["prompts"]["train"])
    need(bool(torch.isfinite(initial) and torch.isfinite(final)), "non-finite training loss")
    return model, dict(mode="sgd", learningRate="0.001", parameters=sum(p.numel() for p in params),
                       beforeLossMicros=round(initial.item() * 1e6), afterLossMicros=round(final.item() * 1e6))


@torch.no_grad()
def features(model, tokens):
    """One real language-model activation and its dense result per layer."""
    captured = {}
    with ExitStack() as hooks:
        for i, block in enumerate(model.model.layers):
            def observed(module, xs, y, k=i):
                captured[k] = (xs[0][0, -1:].clone(), y[0, -1:].clone())
            hooks.callback(block.mlp.register_forward_hook(observed).remove)
        logits = model(input_ids=torch.tensor([tokens]), use_cache=False).logits[0, -1]
    need(bool(torch.isfinite(logits).all()) and len(captured) == len(model.model.layers), "incomplete dense forward")
    return captured, sha256(bytes_of(logits)).hexdigest()


def receiver(width, height, depth):
    from vllm.model_executor.models.llama import LlamaMLP, LlamaModel

    class Replica(torch.nn.Module):
        quant_config = None
        load_weights = LlamaModel.load_weights

    model = Replica()
    model.layers = torch.nn.ModuleList()
    prior = torch.get_default_dtype()
    try:
        torch.set_default_dtype(torch.bfloat16)
        for i in range(depth):
            block = torch.nn.Module()
            block.mlp = LlamaMLP(width, height, "silu", prefix=f"layers.{i}.mlp")
            model.layers.append(block)
    finally:
        torch.set_default_dtype(prior)
    return model.eval()


class Copies(TorchDispatchMode):
    """Measure raw storage offsets of the existing vLLM split-to-fused loader."""
    def __init__(self, parameter, buffers):
        super().__init__()
        self.dst = parameter.untyped_storage().data_ptr()
        self.src = {p.untyped_storage().data_ptr(): key for key, p in buffers.items()}
        self.rows = []
        self.width = parameter.shape[1]

    def __torch_dispatch__(self, func, types, args=(), kwargs=None):
        result = func(*args, **(kwargs or {}))
        if func == torch.ops.aten.copy_.default and args[0].untyped_storage().data_ptr() == self.dst:
            dst, src = args[:2]
            need(src.shape == dst.shape and src.ndim == 2 and src.shape[1] == self.width and
                 all(x.dtype == torch.bfloat16 and x.storage_offset() % self.width == 0 and x.is_contiguous()
                     for x in (src, dst)), "unexpected tensor copy")
            self.rows.append((self.src[src.untyped_storage().data_ptr()], src.storage_offset() // self.width,
                              dst.storage_offset() // self.width, src.shape[0]))
        return result


@torch.no_grad()
def deliver(actor, replica, rank, world, version, captured):
    from vllm.model_executor.layers.utils import dispatch_cpu_unquantized_gemm
    label = torch.tensor(version if rank == 0 else -1, dtype=torch.int64)
    dist.broadcast(label, src=0)
    need(label.item() == version, "incorrect version tag")
    residual = 0
    for i, block in enumerate(replica.layers):
        mlp = block.mlp
        fused = mlp.gate_up_proj.weight
        rows, width = fused.shape[0] // 2, fused.shape[1]
        buffers = {}
        for name in ("gate", "up", "down"):
            shape = (width, rows * world) if name == "down" else (rows * world, width)
            data = (getattr(actor.model.layers[i].mlp, name + "_proj").weight.detach().clone()
                    if rank == 0 else torch.empty(shape, dtype=torch.bfloat16))
            need(tuple(data.shape) == shape, "TP source shape")
            dist.broadcast(data, src=0)
            buffers[name] = data
        prefix = f"layers.{i}.mlp."
        with Copies(fused, buffers) as transfers:
            loaded = replica.load_weights((prefix + part + "_proj.weight", data) for part, data in buffers.items())
        need(loaded == {prefix + "gate_up_proj.weight", prefix + "down_proj.weight"}, "partial vLLM load")
        need(transfers.rows == [("gate", rank * rows, 0, rows), ("up", rank * rows, rows, rows)],
             "unexpected TP row transfer")
        for proj in (mlp.gate_up_proj, mlp.down_proj):
            dispatch_cpu_unquantized_gemm(proj, remove_weight=False)
        x = captured[i][0] if rank == 0 else torch.empty((1, width), dtype=torch.bfloat16)
        dist.broadcast(x, src=0)
        y = mlp(x)
        need(bool(torch.isfinite(y).all()), "nonfinite vLLM MLP output")
        if rank == 0:
            expected = captured[i][1].float()
            delta = (y.float() - expected).norm() / expected.norm().clamp_min(1e-12)
            residual = max(residual, round(float(delta) * 1e6))
    return label.item(), residual


def filenames(path, rank, version):
    return sorted(path.glob(f"rank-{rank}-v{version}-*.safetensors"))


def snapshot(folder, replica, version, rank, world):
    from export_weights import save_projection
    # Each receiver shard fits the bounded reader in capture_deployment.
    fused = [layer.mlp.gate_up_proj.weight for layer in replica.layers]
    per_file = (24 << 20) // (fused[0].numel() * 2)
    need(per_file > 0 and len(fused) <= 16 * per_file, "too many layers per receiver snapshot")
    for start in range(0, len(fused), per_file):
        tensors = dict(enumerate(fused[start:start + per_file], start))
        dest = folder / f"rank-{rank}-v{version}-{start:03}.safetensors"
        save_projection(dest, tensors, version=version, world=world, rank=rank, layout="gate_up")


def release(folder, job, tags):
    from export_weights import weights
    geometry = job["geometry"]
    world = job["world"]
    layers = [dict(id=i, width=geometry["hidden_size"], intermediate=geometry["intermediate_size"], dtype="BF16")
              for i in range(geometry["num_hidden_layers"])]
    updates, start = [], 0
    for version in job["versions"]:
        stop = start + sum(x["total"] - x["past"] for x in job["requests"] if x["version"] == version)
        trainer = weights(folder, "split", folder / f"trainer-v{version}.safetensors")
        workers = [dict(rank=r, ack=tags[version][r],
                        weights=weights(folder, "gate_up", *filenames(folder, r, version))) for r in range(world)]
        updates.append(dict(start=start, stop=stop, version=version, label=version, trainer=trainer, workers=workers))
        start = stop
    write(folder / "release.json", dict(format="weight-sync-release-v1", world=world, numTokens=start,
                                       layers=layers, releases=updates, probes=None))


def run(rank, job, directory):
    from export_weights import save_projection
    base = directory / "good" / "weights"
    negative = directory / "worker" / "weights"
    g, world = job["geometry"], job["world"]
    depth = g["num_hidden_layers"]
    replica = receiver(g["hidden_size"], g["intermediate_size"], depth)
    actor = model_for(job) if rank == 0 else None
    activations, tags, readings = None, {}, []
    for stage, version in enumerate(job["versions"]):
        if rank == 0:
            if stage:
                actor, stats = update(actor, job)
            else:
                before = {i: [p.detach().clone() for p in pair] for i, pair in parts(actor).items()}
            current = parts(actor)
            save_projection(base / f"trainer-v{version}.safetensors", current, version=version, world=world)
            activations, logits = features(actor, job["prompts"]["cold"])
        ack, residual = deliver(actor, replica, rank, world, version, activations)
        snapshot(base, replica, ack, rank, world)
        if stage == 1 and job["controls"] and rank == world - 1:
            # A single raw BF16 error in the final resident up row, after loading.
            word = replica.layers[-1].mlp.gate_up_proj.weight.detach().view(torch.int16)[-1, -1]
            word.bitwise_xor_(1)
            snapshot(negative, replica, ack, rank, world)
            word.bitwise_xor_(1)
        all_tags = [torch.empty(1, dtype=torch.int64) for _ in range(world)]
        dist.all_gather(all_tags, torch.tensor([ack], dtype=torch.int64))
        tags[version] = [int(x.item()) for x in all_tags]
        if rank == 0:
            readings.append(dict(version=version, denseLastLogitsSHA256=logits, maxMlpRelativeErrorPpm=residual))
    if rank != 0:
        return
    changed = [sum(int((x.view(torch.int16) != y.view(torch.int16)).sum())
                   for x, y in zip(before[i], pair, strict=True)) for i, pair in current.items()]
    need(sum(changed) > 0, "no BF16 weight changed")
    release(base, job, tags)
    if job["controls"]:
        for f in base.glob("*.safetensors"):
            if not (negative / f.name).exists():
                shutil.copyfile(f, negative / f.name)
        release(negative, job, tags)
        shutil.copytree(base, directory / "misroute" / "weights")
    stats.update(changedWords=sum(changed), changedLayers=sum(x > 0 for x in changed))
    write(directory / "training.json", dict(training=stats, probes=readings,
          copyCalls=2 * depth * world * 2, mlpCalls=depth * world * 2,
          packages={n: importlib.metadata.version(n) for n in ("vllm", "torch", "transformers", "safetensors")}))


def worker(rank, job, directory):
    world = job["world"]
    os.environ["VLLM_DIST_IDENT"] = f"llama-audit-{os.getpid()}"
    from vllm.config import ParallelConfig, VllmConfig, set_current_vllm_config
    from vllm import distributed as vd
    torch.set_num_threads(1)
    torch.manual_seed(883)
    torch.use_deterministic_algorithms(True)
    config = VllmConfig(parallel_config=ParallelConfig(tensor_parallel_size=world, distributed_executor_backend="mp"))
    with set_current_vllm_config(config):
        vd.init_distributed_environment(world, rank, (directory / "store").as_uri(),
                                        rank, "gloo", timeout=timedelta(seconds=300))
        try:
            vd.initialize_model_parallel(tensor_model_parallel_size=world, backend="gloo")
            need(vd.get_tensor_model_parallel_rank() == rank, "vLLM rank disagreement")
            run(rank, job, directory)
            dist.barrier()
        finally:
            vd.destroy_model_parallel()
            vd.destroy_distributed_environment()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    sys.path.insert(0, str(root / "lean-weight-sync" / "scripts"))
    work = Path(sys.argv[2])
    order = parse(read(work / "job.json"))
    torch.multiprocessing.spawn(worker, args=(order, work), nprocs=order["world"])
