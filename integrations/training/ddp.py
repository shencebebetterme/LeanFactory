"""Run a second, two-rank window with a head assembled from rank-local DCP words."""
from contextlib import nullcontext
from datetime import timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cpu_capture import HEAD, NORM, VARIANTS, require, tiny_llama, torch
from safetensors.torch import save_file
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP

WORLD = 2


def assemble(folder, rank):
    rank_data = json.loads((folder / "restore.json").read_text())["ranks"][rank]

    def local(key):
        record = rank_data[key]
        require(record["dtype"] == "F32", "expected float32")
        [chunk] = record["chunks"]
        return torch.tensor(record["bits"], dtype=torch.uint32).view(torch.float32).reshape(chunk["sizes"])

    model = tiny_llama()
    part = local(HEAD)
    restored = torch.empty_like(model.lm_head.weight)
    dist.all_gather_into_tensor(restored, part)
    with torch.no_grad():
        model.lm_head.weight.copy_(restored)
        model.model.norm.weight.copy_(local(NORM))
    return model


def parameters(result, name, model, ref):
    for (key, p), (other, q) in zip(model.named_parameters(), ref.named_parameters(), strict=True):
        require(key == other and torch.equal(p, q), "unequal starting states")
        torch.testing.assert_close(p.grad, q.grad, atol=2e-6, rtol=0)
        result[f"{name}.ddp.{key}"] = p.grad.detach().contiguous()
        result[f"{name}.independent.{key}"] = q.grad.detach().contiguous()


def worker(rank, folder, directory, batch, window, pieces):
    from capture_sft import collate, first_keys
    from framework_sft import independent
    torch.set_num_threads(1)
    dist.init_process_group("gloo", init_method=(directory / "store").as_uri(),
                            rank=rank, world_size=WORLD, timeout=timedelta(seconds=120))
    try:
        micros = window["micros"][rank::WORLD]
        local = [collate([part]) for part in pieces[rank::WORLD]]
        n = torch.tensor(sum(int(b["labels"].ne(-100).sum()) for b in local))
        dist.all_reduce(n)
        require(int(n) == window["global_count"] == 9, "global denominator mismatch")
        values = {}
        for name in VARIANTS:
            ddp = DDP(assemble(folder / name, rank))
            ref = assemble(folder / name, rank)
            rows, terms = independent(ref, batch["samples"])
            mean = torch.stack(terms).mean()
            mean.backward()
            total = torch.zeros(())
            hidden = torch.zeros(len(batch["trace"]["shifted_labels"]), 4)
            for step, (obs, inputs) in enumerate(zip(micros, local, strict=True)):
                k = step * WORLD + rank
                with ddp.no_sync() if step == 0 else nullcontext():
                    start = sum(len(p["input_ids"]) for p in pieces[:k])
                    stop = start + inputs["labels"].numel()
                    for field in ("position_ids", "input_ids", "labels"):
                        require(inputs[field][0].tolist() == batch["batch"][field][0][start:stop],
                                f"packed {field} mismatch")
                    targets = inputs["labels"][0].tolist()[1:] + [-100]
                    expected = dict(step=step, rank=rank, numerator=WORLD, denominator=int(n),
                                    count=sum(y != -100 for y in targets), targets=targets,
                                    sync=ddp.require_backward_grad_sync)
                    require(obs == expected, "different microbatch, synchronization or scaling")
                    out = ddp(**inputs, num_items_in_batch=n, output_attentions=True,
                              output_hidden_states=True)
                    hidden[start:stop] = out.hidden_states[-1][0].detach()
                    visible = [start + p for p in first_keys(out.attentions)]
                    require(visible == batch["trace"]["first_key"][start:stop], "wrong attention")
                    split = torch.cat([rows[i] for i in batch["bins"][k]])
                    torch.testing.assert_close(out.logits[0], split, rtol=0, atol=2e-6)
                    total += out.loss.detach()
                    (out.loss * WORLD).backward()
            dist.all_reduce(total)
            dist.all_reduce(hidden)
            values[f"{name}.hidden"] = hidden
            torch.testing.assert_close(total, mean, atol=2e-6, rtol=0)
            parameters(values, name, ddp.module, ref)
            values[f"{name}.loss"] = torch.stack([total, mean.detach()])
        if rank == 0:
            save_file(values, folder / "ddp.safetensors")
            print("Gloo verified both restored heads and", (len(values)-4)//4, "parameter gradients per head")
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    root, folder = (Path(p).resolve() for p in sys.argv[1:])
    if (folder / "ddp.safetensors").exists():
        raise FileExistsError("choose a fresh capture directory")
    sys.path.insert(0, str(root / "lean-seq-packing/tests"))
    from framework_sft import EXAMPLES, pack, versions
    versions()
    batch = json.loads((EXAMPLES / "llama-batch.json").read_text())
    window = json.loads((EXAMPLES / "llama-window.json").read_text())
    bins, pieces = pack(batch["samples"], batch["max_length"])
    require(bins == batch["bins"] and len(pieces) == 4, "expected four bins")
    with TemporaryDirectory() as tmp:
        args = folder, Path(tmp).resolve(), batch, window, pieces
        torch.multiprocessing.spawn(worker, args=args, nprocs=WORLD)
