"""One isolated vLLM engine. Observe actual scheduler calls and completed generation."""
from __future__ import annotations

import importlib.metadata
from pathlib import Path
import shutil
import sys

HUB = Path(__file__).resolve().parents[2]
sys.path[0:0] = [str(HUB), str(Path(sys.argv[1]) / "scripts")]

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import read_document
from integrations.vllm.native import (AllBlocksCleared, BlockRemoved, BlockStored, KVEventsConfig, RequestStatus,
                                      SamplingParams, free_ids, index, inspect_weights, observe)
from integrations.vllm.policy import VERSION, validate
from integrations.engine.worker import attach, finish, projections
from vllm import LLM


def record_events(row, events):
    for event in events:
        if isinstance(event, AllBlocksCleared):
            require(not row["cleared"], "duplicate reset")
            row["cleared"] = True
            continue
        require(event.group_idx == 0, "unexpected KV cache group")
        if isinstance(event, BlockRemoved):
            row["removed"].extend(h.hex() for h in event.block_hashes)
        else:
            require(isinstance(event, BlockStored) and not row["stored"] and event.block_size == 32,
                    "unexpected store event")
            row["stored"] = [h.hex() for h in event.block_hashes]
            row["storedTokens"] = list(event.token_ids)
            if event.parent_block_hash is not None:
                row["parent"] = event.parent_block_hash.hex()


def generate(llm, sched, worker, slot, reset):
    manager = sched.kv_cache_manager
    pool = manager.block_pool
    schedule = sched.schedule
    take_events = manager.take_events
    requests, events, counts = [], [], []
    row = dict(reset=reset, cleared=False, removed=[], stored=[], storedTokens=[], parent=None)

    def notices(*args, **kwargs):
        output = take_events(*args, **kwargs)
        events.extend(output)
        return output

    def dispatch(*args, **kwargs):
        if not counts:
            with observe(manager) as stats:
                batch = schedule(*args, **kwargs)
            new, = batch.scheduled_new_reqs
            table, = new.block_ids
            req = sched.requests[new.req_id]
            requests.append(req)
            require(new.num_computed_tokens == stats["past"] and manager.get_block_ids(new.req_id) == (table,),
                    "prefill disagrees with KV manager")
            row.update(request=int(new.req_id.split("-")[0]), tokens=list(new.prompt_token_ids), salt=req.cache_salt,
                       keys=[h.hex() for h in req.block_hashes], table=list(table), **stats,
                       scheduled=batch.num_scheduled_tokens[new.req_id], runningFree=free_ids(pool),
                       runningRefs=[pool.blocks[b].ref_cnt for b in table])
        else:
            batch = schedule(*args, **kwargs)
            req = requests[0]
            cached = batch.scheduled_cached_reqs
            require(not batch.scheduled_new_reqs and cached.req_ids == [req.request_id] and
                    cached.num_computed_tokens == [len(row["tokens"])] and cached.num_output_tokens == [1]
                    and manager.get_block_ids(req.request_id) == (row["table"],), "unexpected decode dispatch")
        require(list(batch.num_scheduled_tokens) == [req.request_id], "expected a single active request")
        counts.append(batch.num_scheduled_tokens[req.request_id])
        return batch

    require("schedule" not in vars(sched) and "take_events" not in vars(manager), "already instrumented")
    sched.schedule = dispatch
    manager.take_events = notices
    try:
        params = SamplingParams(max_tokens=2, temperature=0, detokenize=False, ignore_eos=True)
        result, = llm.generate([dict(prompt_token_ids=slot["tokens"].copy())], sampling_params=params, use_tqdm=False)
    finally:
        del sched.schedule, manager.take_events
    req, = requests
    output, = result.outputs
    require(not sched.requests and int(result.request_id) == row["request"] and len(counts) == 2
            and not result.metrics.is_corrupted, "missing or corrupt completion")
    record_events(row, events)
    row.update(releasedFree=free_ids(pool), releasedRefs=[pool.blocks[b].ref_cnt for b in row["table"]],
               indexed=index(pool))
    (pid, phases, final), = llm.collective_rpc(finish, args=(row["table"][0],))
    require(pid == worker and len(phases) == 2, "worker changed or missed a model invocation")
    run = dict(request=int(result.request_id), prompt=list(result.prompt_token_ids), version=slot["version"],
               cached=result.num_cached_tokens, schedule=counts, output=list(output.token_ids), table=row["table"],
               finished=result.finished, reason=output.finish_reason, capped=req.status == RequestStatus.FINISHED_LENGTH_CAPPED,
               prefill=phases[0], decode=phases[1], final=final)
    return row, run


def main(mode):
    require(importlib.metadata.version("vllm") == VERSION and sys.byteorder == "little",
            "use the pinned little-endian vLLM CPU environment")
    cfg = read_document(Path("job.json"))["geometry"]
    plan = Path("planned")
    order = read_document(plan / "vllm.json")
    manifest = read_document(plan / "weights/release.json")
    live = mode in ("reset", "stale", "drift")
    first = int(mode == "second")
    capacity = (cfg["num_hidden_layers"] * 2 * cfg["num_key_value_heads"] *
                (cfg["hidden_size"] // cfg["num_attention_heads"]) * 32 * 2 * order["numBlocks"])
    llm = LLM(model=str(Path(f"model{first}").resolve()), served_model_name=order["model"],
              skip_tokenizer_init=True, trust_remote_code=False, dtype="bfloat16", load_format="safetensors",
              enforce_eager=True, enable_prefix_caching=live, block_size=32, max_model_len=64,
              max_num_batched_tokens=64, max_num_seqs=2, kv_cache_memory_bytes=capacity,
              disable_log_stats=False, seed=99, prefix_caching_hash_algo="sha256_cbor",
              kv_events_config=KVEventsConfig(enable_kv_cache_events=live, publisher="null"))
    try:
        sched = llm.llm_engine.engine_core.engine_core.scheduler
        pool = sched.kv_cache_manager.block_pool
        model = sched.vllm_config.model_config.served_model_name
        require(pool.null_block.block_id == 0 and pool.enable_caching == live and pool.enable_kv_cache_events == live
                and model == order["model"] and sched.block_size == 32 and pool.num_gpu_blocks == order["numBlocks"],
                "unexpected scheduler configuration")
        pid, = llm.collective_rpc(attach)
        runs = []
        if live:
            folder = Path(mode) / "scheduler"
            weights = folder / "weights"
            weights.mkdir(parents=True)
            shutil.copyfile(plan / "vllm.json", folder / "vllm.json")
            shutil.copyfile(plan / "weights/release.json", weights / "release.json")
            audit = dict(schema="vllm-prefix-schedule-v1", engine=VERSION, model=model,
                         manifestSHA256=sha((weights / "release.json").read_bytes()), initialFree=free_ids(pool),
                         blockSize=sched.block_size, numBlocks=pool.num_gpu_blocks, windows=[])
        for i in range(2) if live else (first,):
            release = manifest["releases"][i]
            version = release["version"]
            reset = False
            if live and i:
                if mode in ("reset", "drift"):
                    reset = llm.reset_prefix_cache()
                    require(reset, "failed to invalidate the old prefix")
                llm.collective_rpc("reload_weights", kwargs={"weights_path": str(Path("model1").resolve())})
            if live:
                sent = f"trainer-{version}.safetensors"
                shutil.copyfile(plan / "weights" / sent, weights / sent)
                path = weights / f"tp0-{version}.safetensors"
                worker, = llm.collective_rpc(projections, args=(str(path.resolve()), version))
                require(worker == pid, "new worker at publication")
                shards = inspect_weights(weights, release, 1, manifest["layers"])
                calls = []
                if i and mode == "drift":
                    # Deliberately roll back *after* the measured handoff. The V1
                    # scheduler still gets a valid reset and a freshly allocated KV.
                    llm.collective_rpc("reload_weights", kwargs={"weights_path": str(Path("model0").resolve())})
            for j, request in enumerate(order["requests"][2*i:2*i+2]):
                row, run = generate(llm, sched, pid, request, reset and j == 0)
                runs.append(run)
                if live:
                    calls.append(row)
            if live:
                audit["windows"].append(dict(version=version, shards=shards, calls=calls))
        doc = dict(schema="vllm-generation-v1", prefixCaching=pool.enable_caching, model=model,
                   orderSHA256=sha((plan / "vllm.json").read_bytes()),
                   vocabulary=sched.vllm_config.model_config.get_vocab_size(), runs=runs)
        if live:
            (folder / "schedule.json").write_bytes(encoded(validate(audit)))
            (folder.parent / "live.json").write_bytes(encoded(doc))
        else:
            Path(mode + ".json").write_bytes(encoded(doc))
    finally:
        llm.llm_engine.engine_core.shutdown()


if __name__ == "__main__":
    main(sys.argv[2])
