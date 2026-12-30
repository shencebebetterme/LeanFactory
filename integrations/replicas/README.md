# Did every backend receive the same release?

[中文](README.zh-CN.md) · [Lean coverage theorem](Replicas.lean) · [Native generation](../engine/README.md) · [TP handoff and KV](../serving/README.md) · [Approval](../ACCEPTANCE.md)

Approve **one model, two versions and a complete range of layers**. Require the same gate/up identities on native vLLM CPU generation and each tensor-parallel deployment. An omitted layer blocks release even if every remaining digest agrees. The backends can have different preapproved prompts and cache policies.

## Three reproducible decisions

Run from LeanFactory with the pinned `lean-weight-sync` and `lean-kv-cache` checkouts as siblings. See [setup](../ACCEPTANCE.md) for a new installation. Offline replay needs the project tools without a model download.

```sh
set -eu
root=..
w=$(mktemp -d)
for k in matched collision gap; do
  python3 -BS -m integrations.replicas.demo --case "$k" --out "$w/$k"
  rc=0
  python3 -BS -m factory.acceptance rollout "$w/$k" --root "$root" --out "$w/$k-report" || rc=$?
  if [ "$k" = matched ]; then test "$rc" -eq 0; else test "$rc" -eq 1; fi
done
printf '%s\n' "$w/collision-report/report.html"
```

| Example | What ran | Result |
|---|---|---|
| `matched` | Run the same base and candidate on the complete native engine and two Gloo processes with handoff, forward, KV and scheduler observations. Each side checks 65,536 BF16 words. | Accept four identities across two layers and two versions. |
| `collision` | The TP backend runs an independent SGD step from the same initial model and calls it version 42. The native engine uses the original candidate. | Both pass locally. Layers 0 and 1 of version 42 have different digests across backends. |
| `gap` | Require three layers for the valid two-layer inputs. | Both local reviews and shared-key consistency pass. Layer 2 of version 41 is missing. |

Follow “Backend reviews” from `report.html` to see each release, physical page, hit and cold reference. All subreports are regenerated. The file `proofs/Match.lean` proves `everyLayer` and `everyBackend` on the fresh batch decision or proves `denied`. Each version and layer identity goes to the registry once.

## Bring your deployments

1. Obtain `native` using the [native generation recorder](../engine/README.md) and `tp_reset` plus optional `tp_salt` using the [TP handoff procedure](../serving/README.md). Keep every raw input. Use the same model ID, layer numbering and versions. Supply one to seven `--serving` pairs with distinct labels.
2. Supply the approved layer count and version pair. Replace the values below with your deployment's details. Independently review `runs/native/scheduler/vllm.json` and both `fleet.json` and `vllm.json` for each TP backend. The generated `replicas.json` binds these files by digest. Use `--expect-order` when you have a previously approved `replicas.json` digest.
3. For a batch, use `intent` and `seal` to freeze approvals and observations separately. Raise `--max-input-gib` for bundles over 1 GiB. Each child profile is bounded to 1 GiB. These three profiles together consume about 1.2 GiB.

```sh
python3 -BS -m integrations.replicas.pack --model HF/SmolLM2-135M --layers 30 --versions 41 42 \
  --native "$native" --serving tp-reset "$tp_reset" --serving tp-salt "$tp_salt" --out "$w/all"
python3 -BS -m factory.acceptance rollout "$w/all" --root "$root" --max-input-gib 2 --out "$w/review"
python3 -BS -m factory.acceptance rollout "$w/all" --root "$root" --max-input-gib 2 --verify "$w/review"
```

On the public 30-layer model, native generation, three-rank reset and three-rank version isolation each checked 106,168,320 BF16 words. All 60 version and layer identities agreed. Prompts, logits and block numbers may differ across platforms. Each profile must satisfy its own request and cache checks. The result covers the monitored projections and observations. Other parameters, trusted collectors and unobserved production requests are outside this conclusion. Labels do not establish machine independence.

Use `python3 -BS -m integrations.replicas.check --root ..` for the three decisions, missing observations and an edited order. Add `--live` to rerun native generation and both two-process captures from a fixed seed and compare their bytes with the stored recordings. This requires the [two CPU environments](../pretrained/README.md). Run deliberate faults in isolation.
