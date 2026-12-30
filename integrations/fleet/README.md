# Check weight delivery against physical KV reuse

[简体中文](README.zh-CN.md) · [Review workflow](../ACCEPTANCE.md) · [SmolLM2 capture](../pretrained/README.md) · [Joint theorems](Fleet.lean)

[Add a vLLM V1 schedule to this physical replay](../serving/README.md)

The trainer supplies original projections and version intervals. Each tensor-parallel worker reads back its resident parameters after synchronization. The serving process records each mount, forward and physical cache operation. The release owner separately approves a stable model name, the exact delivery manifest and a request schedule.

## Reproduce a failure

Run from the hub on Linux with [Lean 4.35.0](../../lean-toolchain), Git, Python 3.11+ and a C compiler. Only setup needs network access. For existing pinned sibling repositories, use `root=..` and skip setup.

```sh
set -eu
work=$(mktemp -d)
root="$work/repos"
python3 -BS -m factory.acceptance setup rollout --root "$root"
python3 -BS -m integrations.fleet.demo --root "$root" --out "$work/good"
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" --out "$work/pass"
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" --verify "$work/pass"
python3 -BS -m integrations.fleet.demo --case boundary --root "$root" --out "$work/cut"
rc=0
python3 -BS -m factory.acceptance rollout "$work/cut" --root "$root" --out "$work/blocked" || rc=$?
test "$rc" -eq 1
cat "$work/blocked/cases/rollout/result.json"
```

Open `blocked/report.html`. Both local checks pass. Request 102 computes positions `[6,11)` while version 8 starts at 7. See `bothLocal`, `location` and `refuted` in `cases/rollout/proofs/Joint.lean`.

## Supply your own workload

One case covers one serialized pool and one tensor-parallel group. Use separate cases with the same model and version in a [batch](../ACCEPTANCE.md) to detect inconsistent replicas.

| Input | Producer and contract |
|---|---|
| `weights/release.json` | Use `snapshot_layers` or `pin_release.py` in the [delivery guide](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/docs/release.md). Use `weight-sync-release-v1`, `probes=null`, strictly ascending layer IDs and consecutive ranks starting at zero. |
| `weights/**/*.safetensors` | After quiescing writers and synchronizing transfers, read the trainer and each worker independently. Keep only referenced files. Use separate regular files. BF16, F16 and F32 are supported, with split tensors or either order of row fusion. |
| `fleet.json` | The owner supplies a stable name, a SHA-256 of the raw manifest bytes and an independently scheduled workload. |
| `audit.json` | Record `hf-pool-v1` using the [deployment monitor](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/DEPLOYMENT.md). Include addresses, allocation generations, grants, hits, copies and releases. |
| `bindings.json` | Use `Recorder` from the same guide to export `hf-mount-v1` including full per-layer and per-shard identities at installation and each forward. See the [operator-level observer](../pretrained/observed.py). |

The [schedule](requests.jsonl) has one JSON object per launch in issue order with `request`, `version`, `adapter`, `past` and complete `tokens`. Only positions after the reused prefix of length `past` count toward the half-open intervals in the manifest. Each version here computes five fresh tokens, then reuses four and computes one more. The interval is six positions long. Upgrading to `rollout-fleet-v2` requires the original prompt IDs. Inferring expected IDs from the observed log would lose the independent check.

The following example uses a separately saved schedule and manifest digest. For a real workload, substitute your own values and keep the approved intent digest in your release system. Supply the trusted digest to the verifier.

```sh
mkdir -p "$work/owner/inputs/rollout"
printf '%s\n' '{"schema":1,"cases":[{"id":"rollout","direction":"rollout"}]}' > "$work/owner/plan.json"
python3 -BS -m integrations.fleet.order --model demo/llama-cpu \
  --manifest-sha256 9e349b97b79e7b78c2ade7674474eff6773113dfa4f5774a73ab78691a50555f \
  --requests integrations/fleet/requests.jsonl --out "$work/owner/inputs/rollout/fleet.json"
python3 -BS -m factory.acceptance intent "$work/owner/plan.json" --out "$work/owner/intent.json"
approved=$(sha256sum "$work/owner/intent.json" | cut -d ' ' -f 1)
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" \
  --expect-intent "$approved" --out "$work/approved"
```

## Limits and controls

The default staging budget is 1 GiB per case. Use `--max-input-gib N` and provide enough scratch space for a snapshot. Each audit and binding file must fit in 4 MiB. Physical audits allow 64 steps including loads, resets and releases, up to 128 layers, 256 tokens per call and a total of 32,768 observed cells. Capture short windows covering cold and warm calls, recycling and publication. Start each window from a known empty pool and preserve the provenance of reused pages.

| `demo --case` | Expected outcome |
|---|---|
| `good`, `split` | 0 for two updates or a split two-layer F16 publication. |
| `handoff`, `bad`, `drift` | 1 for a wrong worker word, stale cache hit or post-installation forward drift. |
| `rank`, `boundary`, `owner`, `prompt` | 1 despite two local successes. The joint proof locates a shard, cut, request identity or same-length prompt mismatch. |
| `pending`, `invalid` | 3 while mount evidence is missing or 2 for a malformed scalar. |

Run `python3 -BS -m integrations.fleet.tests --root "$root"` for 14 checks. Add `--live --python /path/to/python` with the cache project's capture environment to repeat the four real Transformers CPU recordings and compare bytes.

`Ready.token` places every fresh token in a unique published update and keeps each launch within that update. `Ready.forward` and `Ready.layer` connect the observed projections and shards to published layers. `Ready.active` rules out an update with no consumption evidence. Physical reads must also satisfy `KVCache.Deployed`. The proof depends on faithful capture, digest computation and independent approval of the name and manifest. It covers selected gate/up projections and the declared cache window. Repartitioning trainer bytes locally cannot establish what workers received. CPU replay does not establish GPU concurrency properties. Protect recordings and generated Lean files as they can contain user tokens.
