# Check the weight handoff, vLLM dispatch and physical KV access together

[中文](README.zh-CN.md) · [Acceptance guide](../ACCEPTANCE.md) · [Physical monitor](../fleet/README.md) · [vLLM V1](../vllm/README.md) · [Joint theorem](Serving.lean) · [Full vLLM generation](../engine/README.md) · [Cross-backend coverage](../replicas/README.md)

**After a weight update, which request produced each reused prefix, and under which parameters?** Compare trainer tensors and every TP rank with the mounted and live projections, physical page history and an independent vLLM scheduling replay of the release. Allocator IDs may differ. Each hit must trace back to the same original writer, position, full prefix and version. The physical writer and reader must share the same page and allocation generation.

## Check the integration first

Run from the hub. Point `root` to the parent of the two [pinned projects](../../projects.json) using the [setup instructions](../ACCEPTANCE.md). Offline replay needs neither vLLM nor PyTorch nor a network connection.

```sh
root=..
d=$(mktemp -d)
python3 -BS -m integrations.serving.demo --root "$root" --case reset --out "$d/good"
python3 -BS -m factory.acceptance rollout "$d/good" --root "$root" --out "$d/review"
python3 -BS -m factory.acceptance rollout "$d/good" --root "$root" --verify "$d/review"
python3 -BS -m integrations.serving.demo --root "$root" --case disagree --out "$d/mismatch"
rc=0
python3 -BS -m factory.acceptance rollout "$d/mismatch" --root "$root" --out "$d/stop" || rc=$?
test "$rc" -eq 1
cat "$d/stop/cases/rollout/proofs/Joint.lean"
```

Inspect the hit table in `review/report.html`. Both local proofs in `stop` pass. The two runs have the same order, lengths and hit counts. The fourth request ends with token 6 on the physical side and 9 in the separate scheduler replay. The proof provides `both` for the local successes, `location` for the mismatch and `refuted` for the joint rejection.

| `--case` | Exit | Where to look |
|---|---|---|
| `reset`, `salt` | 0 | Both versions have their own writers. The compact example reuses physical page 7 under generations 1 and 7. |
| `stale` | 1 | Request 102 on version 8 hits block 1 from request 100 on version 7. |
| `disagree` | 1 | The fourth request differs in `tokens`. |
| `handoff` | 1 | Version 8, rank 1 has a wrong up projection at zero-based source row 4, column 1. |
| `drift` | 1 | Request 103 used a different rank 1 shard from the mounted one. |
| `pending` | 3 | The schedule is absent. No acceptance proof is issued. |

## Connect your own collectors

For two local Llama checkpoints, follow the [paired request example](../replicas/README.md#run-your-own-two-checkpoints). The TP collector accepts a nonconsecutive candidate version via `--second-version`. Its short prompt file is separate from the native engine's 32-token-prefix example.

1. Follow the [physical handoff guide](../fleet/README.md) to supply a `device` directory containing `fleet.json`, `audit.json`, `bindings.json`, `weights/release.json` and all local safetensors. Retain the approved fleet file digest independently before the run.
2. If you have a separate [vLLM recording](../vllm/README.md), provide a `scheduler` directory with `vllm.json`, `schedule.json` and the same `weights/`. Both manifests and weight trees must match byte for byte. Pass the independently approved order digests as `--expect-fleet` and `--expect-order`.
3. Run `rollout` on the assembled directory with the [combined intent digest](../ACCEPTANCE.md) from your release system. Archive the inputs, approval and report together. The following variables refer to the approved inputs and digests.

```sh
python3 -BS -m integrations.serving.pack --device "$device" --scheduler "$scheduler" \
  --expect-fleet "$fleet_sha" --expect-order "$vllm_sha" --out "$d/case"
python3 -BS -m factory.acceptance rollout "$d/case" --root "$root" \
  --expect-intent "$approved" --out "$d/decision"
```

If you do not have a recorded schedule yet, schedule the approved physical requests on an isolated CPU instance. Set the block size to the physical page length. This example uses `capture/good` from the [30-layer SmolLM2 run](../pretrained/README.md). Install its two CPU environments first.

```sh
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root "$root" --out "$d/capture"
for mode in reset salt stale; do
  python3 -BS -m integrations.serving.pack --device "$d/capture/good" --root "$root" \
    --capture "$mode" --blocks 12 --block-size 4 --out "$d/$mode"
  rc=0
  python3 -BS -m factory.acceptance rollout "$d/$mode" --root "$root" --out "$d/review-$mode" || rc=$?
  if [ "$mode" = stale ]; then test "$rc" -eq 1; else test "$rc" -eq 0; fi
done
python3 -BS -m integrations.serving.tests --root "$root" --live
```

For a small live scheduler replay, start with the physical-only fleet demo. The earlier `$d/good` from `serving.demo` already contains a schedule and cannot serve as `--device`.

```sh
python3 -BS -m integrations.fleet.demo --root "$root" --case good --out "$d/device"
python3 -BS -m integrations.serving.pack --device "$d/device" --root "$root" \
  --capture reset --blocks 6 --block-size 4 --out "$d/rescheduled"
python3 -BS -m factory.acceptance rollout "$d/rescheduled" --root "$root" --out "$d/rescheduled-review"
```

The `stale` strategy deliberately omits invalidation inside the isolated local experiment. Keep production invalidation enabled. Allow several GiB for independent copies of the weights and working files. Handle tokens, addresses and tensor metadata as internal data.

## Measurement and scope

The 30-layer run covered three TP ranks and 106,168,320 BF16 words across two releases. ATen observations from Transformers include 2,400 row reads and 1,920 row writes. Both reset and version salt scheduled 32 fresh and eight reused positions. Request 102 hit scheduler block 1, corresponding to physical page 13, generation 1 written by 101. Request 104 hit scheduler block 6, corresponding to physical page 13, generation 7 written by 103. Omitting both invalidation strategies yielded 20 fresh and 20 reused positions. Request 103 was the first to hit the previous version.

[Serving.Certified.observed](Serving.lean) starts at any index of a scheduler hit list. It relates the scheduler producer to the physical writer and reader. Both forwards have matching layer records bound to the trainer and all rank deliveries. The generated `proofs/Joint.lean` instantiates the claim for the input. File decoding, the streamed comparison, digests, instrumentation and the fidelity of observations are external assumptions.

The result compares two independent executions of the same release and request plan. vLLM runs the native V1 scheduler and Transformers performs a separate physical forward. This does not observe writes inside a vLLM GPU runner. Scope is limited to the declared gate/up layers, the base adapter and serial full-attention requests in one cache group. Both the [physical](../fleet/README.md) and [scheduler](../vllm/README.md) bounds apply.
