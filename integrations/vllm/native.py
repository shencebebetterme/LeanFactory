"""Live-only vLLM V1 scheduler instrument. No worker, engine RPC or model runner."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

# Run as an isolated script with the weight project's pinned CPU interpreter.
os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                  VLLM_NO_USAGE_STATS="1", VLLM_LOGGING_LEVEL="ERROR", PYTHONHASHSEED="0",
                  VLLM_KV_EVENTS_USE_INT_BLOCK_HASHES="0", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  OPENBLAS_NUM_THREADS="1")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import inventory, read_document
from integrations.vllm.policy import VERSION, plan, validate

from safetensors import safe_open
import torch
from transformers import LlamaConfig
from vllm.config import CacheConfig, ModelConfig, SchedulerConfig, VllmConfig
from vllm.config.kv_events import KVEventsConfig
from vllm.distributed.kv_events import AllBlocksCleared, BlockRemoved, BlockStored
from vllm.sampling_params import SamplingParams
from vllm.utils.hashing import sha256_cbor
from vllm.v1.core.kv_cache_utils import get_block_hash, get_group_id, get_request_block_hasher, init_none_hash
from vllm.v1.core.sched.scheduler import Scheduler
from vllm.v1.kv_cache_interface import FullAttentionSpec, KVCacheConfig, KVCacheGroupSpec
from vllm.v1.request import Request, RequestStatus
from vllm.v1.structured_output import StructuredOutputManager


def inspect_weights(folder, release, world, layers):
    """Reopen actual worker tensors through safetensors, independent of the Lean adapter's reader."""
    seen = {}
    for worker in release["workers"]:
        spec = worker["weights"]
        rank = worker["rank"]
        with ExitStack() as stack:
            slots = {}
            for ref in spec["files"]:
                f = stack.enter_context(safe_open(str(folder / ref["path"]), framework="pt", device="cpu"))
                stamp = json.loads((f.metadata() or {}).get("weight_sync", "null"))
                require(stamp == dict(version=release["version"], rank=rank, world=world),
                        "the scheduler recorder needs stamped worker files")
                for name in f.keys():
                    require(name not in slots, "duplicate tensor in the worker checkpoint")
                    slots[name] = f
            for layer in layers:
                idx = layer["id"]
                prefix = f"model.layers.{idx}.mlp."
                if spec["layout"] == "split":
                    names = [prefix + x + "_proj.weight" for x in ("gate", "up")]
                    matrices = [slots[k].get_tensor(k) for k in names]
                else:
                    require(spec["layout"] in ("gate_up", "up_gate"), "unsupported fusion order")
                    key = prefix + "gate_up_proj.weight"
                    matrices = slots[key].get_tensor(key).chunk(2, dim=0)
                    if spec["layout"] == "up_gate":
                        matrices = matrices[::-1]
                row = dict(rank=rank, layer=idx)
                for role, x in zip(("gate", "up"), matrices, strict=True):
                    dtype = {"BF16": torch.bfloat16, "F16": torch.float16, "F32": torch.float32}[layer["dtype"]]
                    require(x.dtype == dtype and x.is_contiguous() and
                            tuple(x.shape) == (layer["intermediate"] // world, layer["width"]),
                            "invalid physical worker projection")
                    row[role + "Sha256"] = sha256(memoryview(x.view(torch.uint8).numpy())).hexdigest()
                seen[idx, rank] = row
    return [seen[l["id"], rank] for l in layers for rank in range(world)]


@contextmanager
def scheduler(order, layers):
    """One full-attention group. The local config supplies control-plane metadata only."""
    bs, blocks = order["blockSize"], order["numBlocks"]
    with TemporaryDirectory() as tmp:
        LlamaConfig(hidden_size=4, intermediate_size=8, num_attention_heads=1, num_key_value_heads=1,
                    num_hidden_layers=len(layers), max_position_embeddings=512, vocab_size=32,
                    architectures=["LlamaForCausalLM"]).save_pretrained(tmp)
        model = ModelConfig(model=tmp, tokenizer=tmp, served_model_name=order["model"],
                            dtype="bfloat16", max_model_len=512, enforce_eager=True, skip_tokenizer_init=True)
        config = VllmConfig(
            model_config=model, scheduler_config=SchedulerConfig(
                max_model_len=512, is_encoder_decoder=False, max_num_batched_tokens=512, max_num_seqs=1),
            cache_config=CacheConfig(block_size=bs, enable_prefix_caching=True,
                                     prefix_caching_hash_algo="sha256_cbor"),
            kv_events_config=KVEventsConfig(enable_kv_cache_events=True, publisher="null"))
        config.cache_config.num_gpu_blocks = blocks  # vLLM uses this name for the ledger capacity.
        names = [f"model.layers.{l['id']}.self_attn" for l in layers]
        spec = FullAttentionSpec(block_size=bs, num_kv_heads=1, head_size=4, dtype=torch.bfloat16)
        kv = KVCacheConfig(blocks, [], [KVCacheGroupSpec(names, spec)])
        value = Scheduler(config, kv, StructuredOutputManager(config), block_size=bs)
        try:
            yield value
        finally:
            value.shutdown()


def free_ids(pool):
    return [b.block_id for b in pool.free_block_queue.get_all_free_blocks()]


def index(pool):
    row = []
    for block in pool.blocks[1:]:
        raw = block.block_hash
        require(raw is None or get_group_id(raw) == 0, "unexpected group")
        row.append(None if raw is None else get_block_hash(raw).hex())
    return row


@contextmanager
def observe(manager):
    """Record return values of the two unmodified KVCacheManager methods."""
    calls = {}
    lookup = manager.get_computed_blocks
    allocate = manager.allocate_slots

    def computed(*args, **kwargs):
        result = lookup(*args, **kwargs)
        require("hit" not in calls, "multiple lookups in a serial step")
        calls["hit"], = result[0].get_block_ids()
        calls["past"] = result[1]
        return result

    def allocated(*args, **kwargs):
        result = allocate(*args, **kwargs)
        require(result is not None and "allocated" not in calls, "preemption or multiple allocations")
        calls["allocated"], = result.get_block_ids()
        return result

    require("get_computed_blocks" not in vars(manager) and "allocate_slots" not in vars(manager),
            "scheduler methods already instrumented")
    manager.get_computed_blocks = computed
    manager.allocate_slots = allocated
    try:
        yield calls
    finally:
        del manager.allocate_slots, manager.get_computed_blocks


def call(engine, make_keys, item, reset, salt):
    manager = engine.kv_cache_manager
    pool = manager.block_pool
    did_reset = False
    if reset:
        did_reset = engine.reset_prefix_cache()
    notices = manager.take_events()
    require(notices == [] or len(notices) == 1 and isinstance(notices[0], AllBlocksCleared),
            "unexpected reset events")
    row = dict(reset=did_reset, cleared=bool(notices))
    req = Request(str(item["request"]), item["tokens"].copy(), SamplingParams(max_tokens=1), None,
                  cache_salt=salt, block_hasher=make_keys)
    engine.add_request(req)
    with observe(manager) as activity:
        out = engine.schedule()
    new, = out.scheduled_new_reqs
    table, = new.block_ids
    require(new.req_id == req.request_id and new.num_computed_tokens == activity["past"] and
            manager.get_block_ids(new.req_id) == (table,) and len(out.num_scheduled_tokens) == 1,
            "dispatch disagrees with the manager lookup or allocation")
    row.update(request=int(new.req_id), tokens=list(new.prompt_token_ids), salt=req.cache_salt,
               keys=[h.hex() for h in req.block_hashes], table=list(table), **activity,
               scheduled=out.num_scheduled_tokens[new.req_id], runningFree=free_ids(pool),
               runningRefs=[pool.blocks[b].ref_cnt for b in table])
    row.update(removed=[], stored=[], storedTokens=[], parent=None)
    for event in manager.take_events():
        require(event.group_idx == 0, "unexpected event group")
        if isinstance(event, BlockRemoved):
            row["removed"].extend(h.hex() for h in event.block_hashes)
        else:
            require(isinstance(event, BlockStored) and not row["stored"] and event.block_size == engine.block_size,
                    "unexpected cache event")
            row["stored"] = [h.hex() for h in event.block_hashes]
            row["storedTokens"] = list(event.token_ids)
            if event.parent_block_hash is not None:
                row["parent"] = event.parent_block_hash.hex()
    # Exercise the scheduler's real release path. Do not report a completed
    # prefill, provide a fictitious ModelRunnerOutput or simulate device data.
    aborted = engine.finish_requests(new.req_id, RequestStatus.FINISHED_ABORTED)
    require(aborted == [(new.req_id, 0)] and not engine.requests and not manager.take_events(),
            "request not released, or unexpected events at release")
    row.update(releasedFree=free_ids(pool), releasedRefs=[pool.blocks[b].ref_cnt for b in table],
               indexed=index(pool))
    return row


def record(folder, strategy):
    require(strategy in ("reset", "salt", "stale"), "unknown invalidation mode")
    order = plan(read_document(folder / "vllm.json", 1 << 20))
    weights = folder / "weights"
    manifest = weights / "release.json"
    doc = read_document(manifest, 4 << 20)
    files = inventory(weights, limit=1 << 40)
    for u in doc["releases"]:
        for w in u["workers"]:
            for ref in w["weights"]["files"]:
                require(files[ref["path"]]["sha256"] == ref["sha256"], "worker file changed")
    init_none_hash(sha256_cbor)
    with scheduler(order, doc["layers"]) as engine:
        pool = engine.kv_cache_manager.block_pool
        require(pool.null_block.block_id == 0 and pool.enable_caching and pool.enable_kv_cache_events,
                "unsupported cache manager configuration")
        observed = dict(schema="vllm-prefix-schedule-v1", engine=VERSION,
                        model=engine.vllm_config.model_config.served_model_name,
                        manifestSHA256=sha(manifest.read_bytes()), initialFree=free_ids(pool),
                        blockSize=engine.block_size, numBlocks=pool.num_gpu_blocks, windows=[])
        make_keys = get_request_block_hasher(engine.block_size, sha256_cbor)
        for i, update in enumerate(doc["releases"]):
            shards = inspect_weights(weights, update, doc["world"], doc["layers"])
            version = update["version"]
            salt = f"revision-{version}" if strategy == "salt" else None
            calls = []
            for request in order["requests"]:
                if request["version"] == version:
                    reset = strategy == "reset" and i > 0 and not calls
                    calls.append(call(engine, make_keys, request, reset, salt))
            observed["windows"].append(dict(version=version, shards=shards, calls=calls))
    return validate(observed)


if __name__ == "__main__":
    require(importlib.metadata.version("vllm") == VERSION and sys.byteorder == "little",
            "use the pinned little-endian vLLM CPU environment")
    for case in sys.argv[1:]:
        directory = Path(case)
        data = record(directory, directory.name)
        with (directory / "schedule.json").open("xb") as target:
            target.write(encoded(data))
