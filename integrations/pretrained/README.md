# Replay a 30-layer pretrained Llama handoff

[中文](README.zh-CN.md) · [Measured results](measured.json) · [Fleet theorem](../fleet/Fleet.lean) · [Small word-by-word case](../rollout/README.md)

[Add a vLLM V1 schedule to this physical replay](../serving/README.md)

The same model can pass both local checks yet load a different projection in serving. This capture runs the [public SmolLM2-135M checkpoint](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/tree/93efa2f097d58c2a74874c7e644dbc9b0cee75a2) on CPU. It covers all 30 layers, two releases and three actual Gloo processes with vLLM MLP tensor parallelism. It hands their **resident fused parameters** to an independent Transformers process running full-model paged inference.

| Captured packet | TP delivery | Serving monitor | Joint outcome |
|---|---|---|---|
| `good` | Pass | Pass | Accept all 60 layer/version identities |
| `misroute` | Pass | Pass | Reject the version 42 layer 29 `up` digest at mount |
| `worker` | Fail | Pass | Reject rank 2's final fused BF16 word |

The controlled errors independently flip the same low bit, from `15996` to `15997` at `up[1535,575]`, fused row 1023. Both erroneous deployments returned the same top token as the good one on all four calls. The last-position logits differed in 5,169 entries for request 103. The warm request 104 showed no difference. The two local proofs for `misroute` are present alongside the joint refutation in `proofs/Joint.lean`.

The `rollout-fleet-v2` order also pins all input token IDs. The tests keep both recordings unchanged and substitute one ID in the order for request 104. One control changes the newly computed suffix at index 7, another changes the reused prefix at index 0. Both still request ten tokens with four reused. Both local checks pass in each case and the joint proof rejects both mismatches. The recorded results are in `sameLengthControls` in [measured.json](measured.json).

## Reproduce locally

Run in the LeanFactory checkout with the [pinned siblings](../../projects.json) and [Lean toolchain](../../lean-toolchain). Use each sibling's own `.venv` following the [vLLM CPU setup](https://github.com/shencebebetterme/lean-weight-sync#recapture-locally) and [Transformers setup](https://github.com/shencebebetterme/lean-kv-cache#record-a-new-run). The reference run used Linux x86-64, CPython 3.13, CPU BF16 support, loopback Gloo and shared memory. Allow space for a 269 MB checkpoint and 425 MB per case plus build and temporary files.

```sh
d=$(mktemp -d)
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root .. \
  --controls --out "$d/capture"
python3 -BS -m factory.acceptance rollout "$d/capture/good" --root .. --out "$d/accepted"
python3 -BS -m factory.acceptance rollout "$d/capture/misroute" --root .. --out "$d/rejected"
# Expected exit 1 for misroute. The worker case also returns 1.
```

[The downloader](download.py) fetches only `config.json` and `model.safetensors` from revision `93efa2f097d58c2a74874c7e644dbc9b0cee75a2` of HuggingFaceTB/SmolLM2-135M. It checks size and SHA-256 against [the pins](common.py). With local files, use `download --check DIR` in place of `download --out DIR`. The capture runs offline. Omitting `--controls` creates only `good/` and `summary.json`. Use a fresh output directory. Keep captures private, as they include the actual training and worker matrices, token IDs and physical observations.

To rerun every Lean check on the three saved packets without PyTorch, use the first command below. The second also repeats training and capture, then checks an independent pair of tiny sharded Llama checkpoints under a different model name, two ranks and versions 101 and 317. Add `--exact` to compare [the recorded CPU results](measured.json) byte for byte. BF16 outputs and updates can depend on hardware and library revisions.

```sh
python3 -BS -m integrations.pretrained.tests --root .. --capture "$d/capture" --out "$d/recheck"
python3 -BS -m integrations.pretrained.tests --root .. --checkpoint "$d/model" --out "$d/live"
```

The tests invoke `integrations.fleet.run` directly, so supply trusted sibling revisions. The `factory.acceptance` entry point additionally enforces the checkout lock. Each case directory is an independent input. The adjacent summary is explanatory and supplies no premise to the verifier. The tests save the two additional token mismatch proofs in `wrong-suffix/` and `wrong-prefix/`.

The live suite also [injects faults at actual model calls](live_faults.py). A pre-hook changes the last ID on the fourth paged call, including a local regression where 11 becomes 12. Other controls substitute a cache, position or embedding index, bypass an up projection or change its weight only during the linear operation. Each must abort capture before an audit or binding file is issued.

## Supply a local Llama branch

```sh
python3 -BS -m integrations.pretrained.run --root .. --model example/branch-a \
  --checkpoint /models/base --candidate /models/next --first-version 240 --second-version 317 --world 2 \
  --prompts integrations/replicas/tp-prompts.json --out "$d/local"
python3 -BS -m factory.acceptance rollout "$d/local/good" --root .. --out "$d/local-proof"
```

Use immutable, regular local files. The example uses [the TP request file](../replicas/tp-prompts.json). Replace its token lists with your own vocabulary IDs. Versions must satisfy `0 ≤ first < second < 2³¹`. Omitting `--second-version` selects the first version plus one, preserving the defaults of 41 and 42. A file bearing a `weight_sync` stamp must match its input version and have a null trainer rank. To test just a small sharded branch, nonconsecutive versions and live fault controls, run `python3 -BS -m integrations.pretrained.tests --root .. --local --out "$d/local-tests"`.

Each model directory contains `config.json` and either a single `model.safetensors` or `model.safetensors.index.json` with flat shard names. The loader constructs the installed Transformers `LlamaForCausalLM` class explicitly. It never imports code from a model directory. The default model ID enforces the public pins. Use a distinct stable ID for custom checkpoints, training inputs or candidates.

* This CPU path supports plain bias-free SiLU Llama, BF16, full attention, default unscaled RoPE and up to 64 layers. The MLP intermediate size must divide evenly among 1–8 ranks. Use at most 1 GiB per checkpoint and per two-release packet, with at most 24 MiB per fused layer/rank. Larger deployments can attach the monitors directly and submit the resulting files to the fleet verifier.
* With `--candidate`, only gate/up projections may differ between branches. Geometry and every other parameter are compared. Without it, a local SGD step updates only gate/up, leaving the source files untouched.
* `--prompts` is a JSON object containing `train`, `cold` and `warm` integer token lists. Use your own vocabulary. The two serving prompts must share exactly one initial four-token page. Length limits are 2–128 for training and 5–20 for each serving call, bounded by model context. A small valid example follows.

```json
{"train":[0,1,2,3],"cold":[6,7,8,9,10],"warm":[6,7,8,9,11]}
```

## How the evidence is obtained

1. The public labels 41 and 42 are local experiment versions. Version 41 uses the unmodified 134,515,008-parameter checkpoint. For version 42 a causal next-token loss trains all 53,084,160 gate/up words in one SGD step. At learning rate 0.001, loss on that same short sequence moved from 5.389476 to 5.231313. The step changed 30,642 BF16 words across all 30 layers. Independent raw file reads compare every monitored source projection with the trainer snapshot.
2. [The producer](producer.py) uses Gloo broadcast, vLLM's `LlamaModel.load_weights`, `LlamaMLP` and its row-parallel reduction. It checks 360 actual `aten.copy_` source and destination offsets. All 180 rank-local MLP executions use real hidden activations from a dense forward. The exporter snapshots resident gate/up weights into named, versioned safetensors. The Lean weight checker scans 106,168,320 BF16 words over both releases.
3. [The consumer](consumer.py) reconstructs from those worker files, mounts them into a full BF16 model and executes Transformers paged attention with actual ATen gathers and stores. The independent request plan in [common.py](common.py) uses the [pinned tokenizer](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/blob/93efa2f097d58c2a74874c7e644dbc9b0cee75a2/tokenizer.json) IDs for “The new model is ready for the first request.” and the variant with “next”. Each release computes 10 fresh tokens followed by 6 fresh and 4 reused tokens. The planned half-open intervals are `[0,16)` and `[16,32)`.
4. The ATen trace contains 2,400 reads and 1,920 writes in K/V row units across 60 lanes. Requests 101 and 102 shared block 13, generation 1. After reset, requests 103 and 104 used block 13, generation 7. All four last-position outputs matched an uncached evaluation of the same mounted model in the recorded run.
5. Each case supplies `weights/release.json` with `probes=null`, its 14 referenced safetensors, `fleet.json`, `audit.json` and `bindings.json`. Before serving, the controller fixes the manifest hash and independently copies the original prompts into each `fleet.json` request. Each `tokens` list includes the entire prefix and suffix, has length `total`, and contains integers in [0, 2³¹). The fleet proof checks both local policies, the exact request inputs, per-version token ranges and matching layer and shard identities at installation and every measured forward. To replace a v1 order, obtain the original approved prompts. Copying observed IDs from the audit would remove the independent check.

[The eager call monitor](observed.py) compares each model and decoder input against the planned suffix `tokens[past:]`, the actual cache object and positions from `past` through `total - 1`. It checks rotary positions, the indices consumed by `aten.embedding`, every decoder layer's completion and the weight bytes consumed by `aten.linear` for each gate and up. This independently matches 32 fresh token IDs and 240 projection calls against the module-level readings. The remaining eight token positions are covered by prefix lookup and cache history. Hooks are removed before each uncached reference call. Compiled graphs and alternative kernels need different instrumentation.

The proof assumes faithful capture, ordered and complete events, source approval and correct binary parsing and hashing. In a deployment, retain the independent release approval and bind the reviewed input tree to it. The CPU run uses a single serialized HF cache pool. Three-way vLLM TP covers the MLPs. Attention runs in the full HF model. The monitored matrices are gate/up only. SGD correctness, logits, device arithmetic, unrelated parameters, GPU concurrency and model quality are outside the Lean claim. Replaying private checkpoints tests this canary, while evidence for a live service must come from that service.
