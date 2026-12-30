"""Load measured vLLM buffers into a complete local Llama and record real ATen cache traffic."""
from __future__ import annotations

from hashlib import sha256
import importlib.metadata
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PAGE, need, parse, read, write
from checkpoint import bytes_of, model_for
from observed import measured_call
import torch


@torch.inference_mode()
def deploy(job, folder, case):
    from capture_deployment import ContinuousBatchingConfig, DistributedHelper, PagedAttentionCache, call, install
    from hf_monitor import Monitor
    from mount_observer import Recorder

    manifest = parse(read(folder / "weights" / "release.json"))
    model = model_for(job)
    mlps = {i: block.mlp for i, block in enumerate(model.model.layers)}
    need([l["id"] for l in manifest["layers"]] == list(mlps), "incomplete decoder layer assignment")
    observer = Recorder(mlps, job["world"])
    batch = ContinuousBatchingConfig(num_blocks=12, page_size=PAGE, max_batch_tokens=32,
                                     allow_block_sharing=True, max_memory_percent=0.1)
    cache = PagedAttentionCache(model.config, batch, torch.device("cpu"),
                                DistributedHelper(None, None), dtype=torch.bfloat16)
    measured, logits = [], []
    with Monitor(cache, manifest["releases"][0]["version"]) as monitor:
        for i, frame in enumerate(manifest["releases"]):
            if i:
                with monitor.capture():
                    cache.reset()
            version = frame["version"]
            install(folder / "weights", frame, mlps, manifest["world"])
            # The transfer fault happens after the TP handoff and clear/reset,
            # before installation completes. Both calls thus see one bad mount.
            if case == "misroute" and i == 1:
                mlps[len(mlps) - 1].up_proj.weight.view(torch.int16)[-1, -1].bitwise_xor_(1)
            observer.mounted(version)
            if i:
                monitor.loaded(version)
            for j, label in enumerate(("cold", "warm")):
                order = job["requests"][2 * i + j]
                tokens = job["prompts"][label]
                with measured_call(model, cache, order, observer) as (outputs, operators):
                    call(model, cache, monitor, observer, version, order["request"], tokens)
                cached = outputs[0]
                reference = model(input_ids=torch.tensor([tokens]), use_cache=False).logits[0, -1]
                need(torch.isfinite(reference).all(), "nonfinite uncached output")
                logits.append(cached)
                measured.append(dict(request=order["request"], version=version,
                                     checkedInputIds=operators.checked_ids, checkedProjections=len(operators.stamps),
                                     lastLogitsSHA256=sha256(bytes_of(cached)).hexdigest(),
                                     topToken=int(cached.argmax()),
                                     uncachedTopToken=int(reference.argmax()),
                                     uncachedWordDifferences=int((cached.view(torch.int16)
                                                                  != reference.view(torch.int16)).sum()),
                                     maxUncachedErrorMicros=round(float((cached.float() - reference.float())
                                                                         .abs().max()) * 1e6)))
            for item in job["requests"][2 * i:2 * i + 2]:
                with monitor.capture():
                    cache.free_blocks(str(item["request"]))
    audit, bindings = monitor.export(), observer.export()
    events = [s["event"] for s in audit["steps"] if s["event"]["op"] == "run"]
    for order, event in zip(job["requests"], events, strict=True):
        need({k: event[k] if k != "total" else len(event["tokens"]) for k in order} == order,
             "the monitored workload departed from the planned requests or complete input tokens")
    write(folder / "audit.json", audit)
    write(folder / "bindings.json", bindings)
    words = torch.stack(logits).view(torch.int16)
    return measured, words


def run(work):
    torch.set_num_threads(1)
    torch.manual_seed(904)
    torch.use_deterministic_algorithms(True)
    job = parse(read(work / "job.json"))
    reports = {}
    for case in (("good", "misroute", "worker") if job["controls"] else ("good",)):
        measured, words = deploy(job, work / case, case)
        if case == "good":
            original = words
        reports[case] = dict(calls=measured, logitsChangedFromGood=int((words != original).sum()))
    write(work / "serving.json", dict(measurements=reports,
          packages={n: importlib.metadata.version(n) for n in ("torch", "transformers", "safetensors")}))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "lean-kv-cache" / "scripts"))
    run(Path(sys.argv[2]))
