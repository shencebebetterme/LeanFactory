# Verify prefix reuse across a release with the vLLM V1 scheduler

[中文](README.zh-CN.md) · [Joint serving check](../serving/README.md) · [Review plans](../ACCEPTANCE.md) · [Lean claims](Prefix.lean)

The same prompt returns after a weight change. Can the scheduler still hit a block from the previous version? Each of versions 7 and 8 should schedule nine fresh positions, then reuse eight and compute one. That gives 20 fresh and 16 reused positions. Omitting both invalidation mechanisms produces 12 fresh and 24 reused positions. The extra eight belong to the old version.

## Find the first stale block offline

Run from the hub with both [pinned checkouts](../../projects.json) under `root`. Only the Lean toolchain and standard Python library are needed.

```sh
root=..
d=$(mktemp -d)
python3 -BS -m integrations.vllm.demo --root "$root" --case stale --out "$d/evidence"
code=0
python3 -BS -m factory.acceptance rollout "$d/evidence" --root "$root" --out "$d/report" || code=$?
test "$code" -eq 1
cat "$d/report/cases/rollout/result.json"
python3 -BS -m integrations.vllm.tests --root "$root"
```

The [recording](recordings/stale.json) has a consistent free list, reference counts and KV events. The `first` field still identifies request 102 hitting block 1 from request 100 on version 7. In the generated `proofs/Joint.lean`, `earlierOwner` traces that entry to an earlier scheduler step and `stale` identifies the version mismatch. The `reset` and `salt` cases avoid it by clearing the pool or setting a per-version `cache_salt`. The `handoff` case contains a wrong tensor shard. The `receipt` case changes one recorded digest and `pending` omits the schedule.

## Record your own release

Install vLLM 0.21.0+cpu in the [weight project's CPU environment](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.md#recapture-locally). The commands prepare an input without observations and run the native scheduler under three independent strategies. For a deployment, replace `$d/order` and obtain the order digest from the release owner.

```sh
python3 -BS -m integrations.vllm.demo --root "$root" --case pending --out "$d/order"
pin=72922412534130fbc9c2195821abf13389fe591e1fcee39c4a467135cd3fc811
python3 -BS -m integrations.vllm.capture --root "$root" --input "$d/order" \
  --expect-order "$pin" --case all --out "$d/v1"
python3 -BS -m factory.acceptance rollout "$d/v1/reset" --root "$root" --out "$d/reset"
python3 -BS -m factory.acceptance rollout "$d/v1/salt" --root "$root" --out "$d/salt"
python3 -BS -m integrations.vllm.tests --root "$root" --live
```

* Supply `weights/` as in the [physical handoff](../fleet/README.md), with `probes=null`. The worker files need version, rank and world in their `weight_sync` metadata. The recorder reads the gate and up matrices from the actual worker files in the declared fusion order and hashes each shard.
* Follow the [vllm.json example](recordings/order.json). Fix the model label, raw manifest SHA-256, block size, number of blocks including reserved block 0 and expected schedule. Choose 4, 8, 16, 32, 64 or 128 tokens per block and 2–128 blocks. Use 2–16 ordered versions and 4–64 distinct requests in total. Each version starts cold and includes at least one hit. Supply all 1–256 tokens per request. `past` must be a whole number of blocks with at least one fresh token left. Only fresh positions count toward each release window.
* Record `schedule.json` using the [scheduler adapter](native.py) or emit the [same fields](recordings/reset.json) from your own instrumentation. Retain independent digests of both `intent` and `plan` as described in the [acceptance guide](../ACCEPTANCE.md). Run the verifier after capture.

## Scope

This CPU experiment uses one full-attention group, one serial request at a time, an initially empty pool, a minimal control configuration and `sha256_cbor`. It observes the return values of `get_computed_blocks` and `allocate_slots`, the dispatch from `schedule()`, KV events, pool index and reference counts. It releases each scheduled request using `finish_requests(FINISHED_ABORTED)` without submitting a model output. Lean traces each hit to its original scheduler producer, complete prefix, version and cache namespace. It checks invalidation, recycling, receipt alignment and release windows. File decoding, hashing and trace collection are external.

Use the [joint check](../serving/README.md) to add observations of physical forwards and page use. This scheduling experiment alone makes no claim about device writes, concurrent requests, chunked prefill, sliding windows, remote cache or GPU kernels.
