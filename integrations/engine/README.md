# Complete a vLLM CPU rollout and verify its cache hits

[中文](README.zh-CN.md) · [Lean contract](Engine.lean) · [Small CPU recording](sample) · [30-layer measurements](recordings/smollm2.json) · [V1 prefix policy](../vllm/README.md) · [Acceptance and JUnit](../ACCEPTANCE.md) · [Cross-backend coverage](../replicas/README.md)

A scheduler can reuse the right block address with the wrong bytes. A worker can acknowledge the right weights and roll them back before its next forward. This check exercises both failures with stock vLLM `LLM.generate`, the V1 scheduler, CPU model runner and `reload_weights`. Each experiment keeps one driver and the **same persistent worker process** across both versions. Two separate engines load the corresponding checkpoints directly with prefix caching disabled, one process per version.

The example uses a seeded two-layer BF16 Llama with 128 vocabulary entries. Each request finishes by generating two greedy token IDs. The first prompt in each version is intended to start cold. The second prompt shares its first 32 tokens.

| Live experiment | Cached tokens for requests 0–3 | What the verifier found |
|---|---|---|
| `reset` | 0, 32, 0, 32 | All 8 complete logit rows and both layers' prefix KV bytes matched the cold references. |
| `stale` | 0, 32, 32, 32 | No reset. Request 2 on version 42 read block 1 left by request 0 on version 41. The output changed from `[18, 89]` to `[18, 25]`. |
| `drift` | 0, 32, 0, 32 | Reset and reload 42, snapshot the correct receiver, then reload 41. The entire scheduler and handoff directory is byte-identical to `reset`. Forward-time projection checks reject request 2. |

For request 3 in `stale`, both engines emitted `[38, 68]`. The two logit rows still differed at 126 and 127 of 128 positions. The verifier compares every finite BF16 word.

## Replay without PyTorch

Run in the LeanFactory checkout with its [toolchain](../../lean-toolchain) and the trusted [lean-weight-sync sibling](../../projects.json). The replay uses the Python standard library, Lake, Lean and `leanchecker`. The example contains measured projection files of about 66 KB each and raw serial traces. No model download is needed.

```sh
d=$(mktemp -d)
python3 -BS -m integrations.engine.run --input integrations/engine/sample --root .. --out "$d/pass"
python3 -BS -m integrations.engine.demo --case stale --out "$d/stale"
python3 -BS -m integrations.engine.run --input "$d/stale" --root .. --out "$d/reject"
# Expected exit 1. Replace stale with drift to check the other live failure.
python3 -BS -m integrations.engine.tests --root ..
```

Each output directory must be new. Exit 0 means accepted, 1 means a counterexample, 2 indicates invalid input or a verification error, and 3 indicates a missing generation or scheduling file. Only accepted results publish layer/version identities. Inspect `result.json` for the first failure, writer links, token counts, changed KV layers, logit-difference counts and outputs. Both decisions 0 and 1 produce fresh Lean proofs with trust level zero, axiom checks and `leanchecker` replay. The tests also alter the prompt suffix, physical slot, incoming KV digest, completion, decode input and one non-winning logit individually.

## Run the live recorder

Use the pinned Linux CPU environment in `../lean-weight-sync/.venv`. Tested on x86-64 with AVX-512 BF16, Python 3.13.2, vLLM 0.21.0+cpu, PyTorch 2.11.0+cpu, Transformers 4.57.3 and Safetensors 0.8.0. The worker uses local Gloo, shared memory and eager CPU attention. Run the deliberate failures only in isolated staging.

```sh
python3 -BS -m integrations.engine.capture --case plan --root ..
python3 -BS -m integrations.engine.capture --case all --root .. --out "$d/cpu" \
  --expect-order 1809f8815e7431e89916ec374fdfed1f3ad1aa7ad7b1c7b77157f3b2ec8a9839
python3 -BS -m integrations.engine.tests --compare "$d/cpu" --root ..
```

`--case reset` is the default and writes one directly reviewable directory. `--case all` produces `reset/`, `stale/` and `drift/`. `tests --live` captures all three and checks the recording bytes and decisions in one invocation. The seeded checkpoint comes from Transformers with seed 166. The second version multiplies layer 0 gate weights by −2 and up weights by 2. The failure traces come from the actual model and scheduler.

### Use your own Llama

Provide local `config.json` and a complete BF16 Safetensors checkpoint, single-file or sharded. The candidate may change only MLP gate/up weights. Alternatively, use `--projections trainer-v317.safetensors` in place of `--candidate` with exactly one split `model.layers.I.mlp.gate_proj.weight` and `up_proj.weight` per layer. The controller reads restricted configuration fields, checks tensor byte ranges independently and serializes fresh checkpoints. It skips tokenization and remote code.

Use [native-requests.json](../replicas/native-requests.json) for a short, editable request example or [smol-prompts.json](smol-prompts.json) for the public recording. Supply your service label, two increasing 31-bit nonnegative version numbers and two distinct integer token lists. Each list contains 33–62 in-vocabulary IDs and shares the first 32 IDs with the other. The recorder replays both prompts at each version with local request IDs 0–3. It does not import arbitrary service request IDs. The [TP collector](../replicas/README.md#run-your-own-two-checkpoints) has its own short prompts.

Use a plain bias-free SiLU Llama with default RoPE, 2–32 layers, width up to 1024, head size 64 or 128, intermediate size divisible by 32, at least 64 positions and at most 65,536 vocabulary entries. The [checkpoint size limits](../pretrained/common.py) also apply. Untagged Safetensors remain supported. A `weight_sync` stamp must identify the approved version and a full trainer input with `rank=null`. The producer world must be positive and can differ from the single-rank receiver. Do not supply a worker shard.

Set the two paths below. Inspect the planned order independently before using its digest. With `--case plan --out DIR`, the file is `DIR/scheduler/vllm.json`, matching the final evidence layout. When freezing [batch intent](../ACCEPTANCE.md), put this file at `inputs/CASE/scheduler/vllm.json` and keep the same case ID and file location through collection.

```sh
d=$(mktemp -d)
base=/models/base
next=/models/next
order=integrations/replicas/native-requests.json
python3 -BS -m integrations.engine.capture --case plan --base "$base" --candidate "$next" \
  --requests "$order" --out "$d/approved"
pin=$(sha256sum "$d/approved/scheduler/vllm.json" | cut -d' ' -f1)
python3 -BS -m integrations.engine.capture --base "$base" --candidate "$next" --requests "$order" \
  --expect-order "$pin" --out "$d/owned"
python3 -BS -m integrations.engine.run --input "$d/owned" --expect-order "$pin" --out "$d/review"
```

The order commits to the token sequences, versions and expected gate/up handoff. Use `--expect-cold` at review time with an independently retained SHA-256 of `cold.json` to pin the reference observations too. Keep private weights, prompts, output proof files and logits local. Treat all token IDs as sensitive.

To check only the source formats and approval layout, run `python3 -BS -m integrations.engine.tests --plans --root ..`. This uses the capture environment without starting a generation engine.

### Repeat with the 30-layer SmolLM2-135M release

Use the [pinned checkpoint and training recipe](../pretrained/README.md). The second input below is the recorded trainer projection file after the update. The CPU engine loads all layers on one rank. The earlier handoff used three tensor-parallel ranks. Their 60 logical layer/version identities agree. Allow several GB for private temporary files under `/tmp` and about 430 MB per captured case.

```sh
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root .. --out "$d/trained"
python3 -BS -m integrations.fleet.run --input "$d/trained/good" --root .. --out "$d/fleet"
python3 -BS -m integrations.engine.capture --case all --root .. --base "$d/model" \
  --projections "$d/trained/good/weights/trainer-v42.safetensors" \
  --requests integrations/engine/smol-prompts.json --out "$d/smol" \
  --expect-order 2b8acbc499587a98497c5c3ebdd088b3201e8f7b92a3b26a7b95c0aa4c2f8442
python3 -BS -m integrations.engine.tests --smol "$d/smol" --training-report "$d/fleet/result.json" --root ..
```

The measured reset case compared 106,168,320 BF16 words and 8 × 49,152 logit values. It scheduled 104 fresh prefill positions, reused 64 positions and ran four additional decode positions. In the stale case, the version 42 outputs still agreed with the cold token IDs, but blocks in layers 1–29 differed. The first version 42 prefill logit row changed at 47,919 positions. The rollback also left all generated token IDs unchanged while 20,474 scores changed in that row. Exact comparisons are intentionally strict. Kernel, hardware or software changes can require a newly reviewed baseline.

## Evidence and limits

- `scheduler/vllm.json` is the owner order. The recorder fixes it before execution. `scheduler/weights/` holds full split source and fused receiver projections. vLLM can pack or discard the original CPU parameter. The receiver measures the **effective linear map** with all unit vectors, also probing each actual gate/up module during prefill and decode. This measures its BF16 coordinate responses. It does not expose private packed storage. Signed-zero normalization or lossy kernels can fail the byte check.
- `scheduler/schedule.json` records the real lookup, allocation, store/removal events, table, free queue and reference counts. The release state is taken after `generate` returns. Both `FINISHED_LENGTH_CAPPED` and API finish reason `length` are required. Release start/stop intervals count fresh prefill positions, with decode counted separately.
- `live.json` and `cold.json` contain the two model calls per request. Hooks read actual input IDs, positions, CPU attention tables and slots, each layer's physical K/V block bytes before reuse, after attention and after completion, and complete little-endian BF16 logits before sampling. The adapter hashes full values and recomputes stable greedy argmax from finite words. The independent engines each number requests 0 and 1.
- [Verified.each and Verified.hit](Engine.lean) connect every declared update and prior writer to the observed runs, physical addresses, digests, prompt suffixes, decode feedback, completions and reference equality. The imported release proof covers gate/up. The recorder, native numerical operations, byte scanner, digest computation and mapping to typed facts are trusted. Lean proves properties of those supplied facts. It cannot attest to their origin, all model parameters, numerical correctness of attention or a deployment outside this capture.
- This profile covers one CPU rank, one full-attention group, two sequential versions, one shared block per warm request and two greedy tokens. It neither exercises GPU execution nor certifies concurrent scheduling, adapters, sliding windows, quantized models or throughput. Basis probes and synchronous full-block reads are expensive. Use this as a staging check.
