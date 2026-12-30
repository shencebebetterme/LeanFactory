# Check a bridge credit with two providers

[中文](README.zh-CN.md) · [Single credit review](../credit/README.md) · [Read-only RPC](../rpc/README.md) · [Deduplication across batches](../REGISTRY.md) · [Anvil exercise](../anvil/README.md)

Use two independent exports of the same transactions, cut, order book and merchant postings. Each side must first pass its own CCTP V2, receipt, confirmation, fee and posting checks. [Agreement.lean](Agreement.lean) then requires equality of the modeled observations. One list of nonces and transfer positions is counted on success. The tool never writes transactions or ledger entries.

## Try a branch disagreement

Prepare the pinned `lean-cctp` and `lean-stablecoin-ledger` projects as in the [acceptance guide](../ACCEPTANCE.md). Run from LeanFactory with `root=..` for sibling checkouts.

```sh
set -eu
root=..
work=$(mktemp -d)
python3 -BS -m integrations.corroborate.demo --case agree --out "$work/good"
python3 -BS -m factory.acceptance credit "$work/good" --root "$root" --out "$work/pass"
python3 -BS -m integrations.corroborate.demo --case fork --out "$work/fork"
rc=0
python3 -BS -m factory.acceptance credit "$work/fork" --root "$root" --out "$work/stop" || rc=$?
test "$rc" -eq 1
printf '%s\n' "$work/stop/report.html"
```

The [Ganache exercise](fork.mjs) mines two different blocks at height 15 from the same parent after both burns. Both standalone reviews pass and the proposed credit lists match. See `both` and `sameClaims` in `cases/credit/CreditRelease.lean`. The theorems `primaryBlock` and `peerBlock` bind the two block hashes. The theorem `refuted` rules out every proposed release list. In the passing example `everyCredit` links each row to the same observed burn and mint on both sides. JSON formatting and unused RPC metadata may differ.

## Bring your exports

1. Collect [merchant books and read-only RPC data](../rpc/README.md) with a fixed source anchor, destination cut and transaction selection. Have the second team use its own providers for this cut. An existing merchant can use the [PostgreSQL exporter](../postgres/README.md) to obtain consistent books.
2. Approve distinct logical observer IDs in the [nodes.json format](nodes.json). Keep credentials and URLs out. Independently retain the raw file SHA-256 (`nodes_sha`) and the `inputSHA256` of the primary case from its approved single-case review plan (`primary_sha`).
3. Point `primary` and `peer` at the two credit inputs. Only `bridge/source.json`, `bridge/destination.json` and optional `merchant/views.json` can differ. Use exactly the same bytes for everything else including any Iris archive. Providing only `nodes.json` and `primary/` as the review input yields pending.

```sh
python3 -BS -m integrations.corroborate.pack --nodes "$nodes" \
  --expect-nodes "$nodes_sha" --expect-primary "$primary_sha" \
  --primary "$primary" --peer "$peer" --out "$work/pair"
python3 -BS -m factory.acceptance credit "$work/pair" --root "$root" --out "$work/review"
python3 -BS -m factory.acceptance credit "$work/pair" --root "$root" --verify "$work/review"
```

For an existing single-cut credit packet, `integrations.corroborate.pack --live` reconstructs the [transaction selection](../rpc/README.md) from the primary. It retains the actual source and destination tip heights even when extra source confirmation blocks were archived. The peer supplies its own headers at those heights. A different hash at the same height is evidence of disagreement. Use `--peer` with two full exports for multiple accounting cuts. Keep any Iris archive identical on both sides.

Alternatively configure only the second provider's `LF_SOURCE_RPC` and `LF_DESTINATION_RPC` in the environment. Re-query the original transactions and cut. Choose `--bulk` for block receipts and `--canonical` for hash-addressed token state independently according to [provider capabilities](../rpc/README.md). Successful collection only stages inputs.

```sh
python3 -BS -m integrations.corroborate.pack --nodes "$nodes" \
  --expect-nodes "$nodes_sha" --expect-primary "$primary_sha" \
  --primary "$primary" --live --bulk --canonical --out "$work/recollected"
python3 -BS -m factory.acceptance credit "$work/recollected" --root "$root" --out "$work/live-review"
```

Use `factory.acceptance intent` to freeze observer IDs, primary registration and merchant policy. Use `seal` to pin both observations and supply the two independently retained digests per the [approval procedure](../ACCEPTANCE.md). Submit the approved pair as **one case** to the [registry](../REGISTRY.md).

| Exit | Treatment |
|---|---|
| 0 | Both local checks and the joint check passed. Consult the registry for prior consumption. |
| 1 | A local counterexample or a disagreement. Preserve the evidence and investigate branches and postings. |
| 2 | Malformed evidence, wrong pin, different books or checker error. Hold the batch. |
| 3 | A missing peer, missing receipt or incomplete observation. Preserve the order and complete the same cut. |

Provider independence, complete exports, anchor selection and the provenance of internal books remain the team's responsibility. Labels alone cannot establish independence. Two matching bad observations can pass. Unequal cuts may fail. The comparison covers only the modeled fields and uses one shared Iris archive. It neither establishes chain consensus nor verifies signatures or authorizes payment. For the live regression, install the Node dependencies of `lean-cctp`. This exercises both hook and plain burns on isolated loopback Ganache chains.

```sh
python3 -BS -m integrations.corroborate.check --root "$root" --live
```

The regression also replays a source window longer than the minimum confirmation depth. Burns are at heights 11 and 12. The test policy requires one successor. The first observation includes height 14, so the second node must retain height 14 as well. With `--out` pointing to a new directory, inspect the two credits and joint proof in `new-extra-confirmation/report.html`.
