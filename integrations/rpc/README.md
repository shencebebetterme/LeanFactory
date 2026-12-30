# Reconcile two read-only EVM providers with merchant books

[中文](README.zh-CN.md) · [Credit rules](../credit/README.md) · [PostgreSQL](../postgres/README.md) · [Circle Iris](../iris/README.md) · [Cross-batch history](../REGISTRY.md) · [Two independent observations](../corroborate/README.md) · [Anvil exercise](../anvil/README.md)

`integrations.rpc.reconcile` joins a separately approved transaction selection, observations from two nodes, merchant orders and actual postings. Supply either an approved deployment with order bindings or the Iris archive for plain burns. The collector reads existing chain data. It uses no signing key, submits no transactions and never updates the merchant ledger.

## Try it without a service

Run from the hub and point `root` to the parent of the two [pinned checkouts](../../projects.json). This exercise separates archived provider responses from accounting files, then runs the same collection code as an online read. In a deployment, obtain `books` from an independent accounting source or a read-only database snapshot.

```sh
set -eu
root=..
work=$(mktemp -d)
sample=integrations/credit/sample
python3 -BS -m integrations.rpc plan "$sample" --out "$work/request"
mkdir -p "$work/books/bridge"
cp "$work/request/bridge/journal.json" "$work/books/bridge/"
cp -R "$work/request/merchant" "$work/books/"
python3 -BS -m integrations.rpc.reconcile --root "$root" --books "$work/books" \
  --transactions "$work/request/transactions.json" --deployment "$work/request/bridge/deployment.json" \
  --recorded "$sample" --canonical --bulk --out "$work/settlement"
python3 -BS -m factory.acceptance batch "$work/settlement/plan.json" --root "$root" \
  --verify "$work/settlement/review"
python3 -BS -m integrations.rpc.check --root "$root"
```

`collection.json` records the transport, selection and intent digests, stage and decision. Once credit verification runs, retain `inputs/credit` and `plan.json` to replay the review offline. Open `review/report.html` to inspect orders, gross burns, fees, net mints, postings for each order and exact log, and confirmation counts. Only an accepted `review/cases/credit/result.json` includes `credits`. Check both nonce and transfer reuse against [recorded history](../REGISTRY.md) before relying on a new batch.

## Extract a transaction list from a recording

Use `selection` for an [Iris case](../credit/sample-iris) or an existing RPC archive. The command writes **only** `transactions.json` into a new directory. It reports `selectionOnly`, whether an `iris/` folder was present, `inputSHA256` for the source inventory and `selectionSHA256` for the generated file. Retain the original archive, independent approvals and books. Extraction checks the input layout and yields a candidate list. It does not run Lean, approve orders or verify Iris. The `plan` and `capture` commands reject Iris folders so they cannot silently drop the archive.

```sh
set -eu
work=$(mktemp -d)
sample=integrations/credit/sample-iris
python3 -BS -m integrations.rpc selection "$sample" --out "$work/selection"
mkdir -p "$work/books/bridge" "$work/books/merchant"
cp "$sample/bridge/journal.json" "$work/books/bridge/"
cp "$sample/merchant/policy.json" "$sample/merchant/journal.csv" \
  "$sample/merchant/balances.csv" "$work/books/merchant/"
python3 -BS -m integrations.rpc.reconcile --root .. --books "$work/books" \
  --transactions "$work/selection/transactions.json" --iris "$sample/iris" \
  --recorded "$sample" --canonical --bulk --out "$work/plain"
```

For your own batch use [the four files exported by PostgreSQL](../postgres/README.md) as `--books`. Independently check the hashes against your order register and approve the selection. Supply `--iris` to replay the original registration, orders and response bodies, including any earlier polls. With a Hook deployment use `--deployment`. You can supply the same approved list to `integrations.postgres.reconcile` to re-read a single committed SQL cut.

`selection` accepts a full single-cut credit case or just `bridge/source.json` and `bridge/destination.json` with optional `merchant/views.json`. Use the [branch format](../credit/README.md) with raw RPC results. For busy blocks include all merchant receipts. The optional merchant file must describe the same anchor and blocks. Use the bare object or a wrapper whose only key is `views` and whose array contains exactly one such object. Keep multiple cuts and reversals together via [PostgreSQL `--evidence`](../postgres/README.md). Run `python3 -BS -m unittest integrations.rpc.test_selection` for the offline regressions.

## Connect your own system

| Input | Source |
|---|---|
| `--books DIR` | Exactly `bridge/journal.json`, `merchant/policy.json`, `merchant/journal.csv` and `merchant/balances.csv`. Export from one [merchant snapshot](../postgres/README.md) and preserve real discrepancies. |
| `--transactions FILE` | Independent transaction registration. See the generated `transactions.json` above. Use `schema=1`, two hash arrays `source` and `destination`, optionally `sourceAnchor` with integer `height` and 32-byte `hash`, and integer cut heights `sourceTip` and `destinationTip`. Choose 1–16 distinct transactions on each side. Downstream bounds also apply. |
| `--deployment FILE` | Approved [deployment and order bindings](../credit/sample/bridge/deployment.json). Define both chains, assets, contracts and confirmation rules before capture. |
| `--iris DIR` | Alternative to `--deployment` for plain burns. Supply [registration, source orders and original responses](../credit/sample-iris/iris). The derived nonce mapping is published only after Lean checks the message and attestation bytes against the actual receive transaction. |
| `--expect-intent HEX` and `--expect-selection HEX` | The first comes from an independently approved [one-case plan](../ACCEPTANCE.md) with ID `credit`. The second is SHA-256 over the original transaction-selection file. Both are checked before contacting either node. |

The two optional tips specify **inclusive heights**. Without one, collection stops at the last selected transaction plus the required successors for that chain. A tip before the last selected transaction is invalid. Too few successors or an unavailable tip is pending. When the source window exceeds the minimum, extraction retains its final height so a second observer includes every confirmation block. With a registered deployment at minimum depth, the original schema-1 bytes and digest stay unchanged. An archive without the registered depth records an explicit `sourceTip`.

Set `LF_SOURCE_RPC` and `LF_DESTINATION_RPC` in the operator-controlled environment. Only HTTPS or loopback HTTP is allowed, without user information or redirects. Keep service URLs and access parameters outside the plan, command line and evidence. Supply your approved paths and digests for the following invocation.

```sh
python3 -BS -m integrations.rpc.reconcile --root "$root" --books "$books" \
  --transactions "$selection" --iris "$iris" --live --canonical --bulk \
  --expect-intent "$owner_sha" --expect-selection "$tx_sha" --out "$work/reviewed"
```

The [provider](provider.py) permits chain IDs, blocks by number, transactions and receipts by hash, block receipts and historical `eth_call`. Token calls are limited to [ERC-20](https://eips.ethereum.org/EIPS/eip-20) `balanceOf` and `decimals`. Use nodes with historical state. `--canonical` requests [EIP-1898](https://eips.ethereum.org/EIPS/eip-1898) block hashes with `requireCanonical=true` for token reads. An unsupported method stops the run. Omitting this flag selects height-based reads. `--bulk` requests `eth_getBlockReceipts` for nonempty destination blocks. Otherwise the collector requests individual receipts. See the [Ethereum JSON-RPC API](https://ethereum.org/en/developers/docs/apis/json-rpc/).

The [collector](capture.py) reads a continuous branch on each chain, all destination receipts, selected transactions and deposit balances from the anchor through the cut. It then re-reads headers and selected receipts on both chains. The source budget is 64 blocks with 4,096 transactions, the destination budget is 32 blocks with 2,048 transactions, excluding anchors. Each RPC response is limited to 8 MiB. Bridge depth counts successors and merchant confirmations include the mint block. Choose a short window that covers the merchant cut and both depth requirements. For multiple observations and reversals use the [merchant view import](../credit/README.md).

## Investigating a failure

* Exit 1 provides a refutation. For `stage=iris` retain `iris-proof/Proof.lean` and `unmatched/`. No credit report can be issued without the order mapping.
* Exit 3 requests more evidence. An absent transaction or receipt, including a `null` result in either array, insufficient successors or missing final Iris response at acquisition leaves no partial case. If review started, consult `collection.json` for available results.
* Exit 2 indicates an input, provider or verification failure. Recheck the selected chain, block consistency, receipt positions and approval digests. Duplicate rows, malformed objects and conflicting shared observations still block replay when other records are missing. Retry with a new output path.

After installing the [local contract test environment](https://github.com/shencebebetterme/lean-cctp), run `python3 -BS -m integrations.rpc.check --root .. --live`. It starts isolated Ganache chains for hook and plain FiatToken paths. Each measured exercise used 52 read-only HTTP calls with height-based reads. File replay and unit tests cover block hashes and bulk receipts. Iris replies are synthetic. No mainnet, hosted Circle service or real merchant data was used.

Proofs concern the supplied branches and accounting snapshots. Authenticity and completeness of providers, consensus, atomicity across systems, signature validity and completeness of the transaction selection remain external. The tool performs no payments.
