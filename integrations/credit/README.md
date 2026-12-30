# CCTP mint to merchant credit

[中文](README.zh-CN.md) · [Seven-file example](sample) · [Joint theorem](Binding.lean) · [Accounting](Contract.lean) · [Projection](Projection.lean) · [Two independent observations](../corroborate/README.md)

[Read-only EVM collectors](../rpc/README.md) · [PostgreSQL ledger](../postgres/README.md) · [History and retry](../REGISTRY.md)

For a posting failure, `details.local.merchant.journal` retains an excess or missing row in the first failing view. Compare chain, token, block, transaction and log index before signed base units and order ID. For an order-only discrepancy the theorem `wrongOrder` checks that witness. This is one diagnostic pair. Use the original books for a full review. See the [reordered equal payments exercise](../anvil/README.md).

**Can the checkout release both orders?** Order 4101 burns 1,000,027 base units, pays a fee of 27 under a cap of 40 and receives 1,000,000. Order 4102 burns 1,000,000 with no fee and arrives first. Both 32-byte nonces end in the same 64 bits. Swapping the merchant's address assignments preserves the deposits, per-order balances and total. The bridge and merchant each approve their own records. This check refuses the pair and identifies the affected orders.

The supported flow is one direct CCTP V2 mint per order to a dedicated, initially empty EVM address. All records belong to one reviewed route and one six-decimal token. The checker reads local files, never signs or broadcasts transactions, and never writes to a live book.

## Run from the LeanFactory root

Use Python 3.11+, Lean [4.35.0](../../lean-toolchain), Lake and a trusted workspace containing `lean-cctp` and `lean-stablecoin-ledger` beside this repository. For a new workspace the hub can fetch and build its pinned revisions with `python3 -BS -m factory.acceptance setup credit --root ..`. Once those are installed, this command runs offline with the Python standard library. Use a new output directory outside the input.

```sh
work=$(mktemp -d)
python3 -BS -m integrations.credit.run --root .. \
  --input integrations/credit/sample --out "$work/review"
```

The command builds the two local libraries. It publishes `result.json` and, when the data support a proof, `CreditRelease.lean`. To check the hub's locked revisions and retain a batch report, use `python3 -BS -m factory.acceptance credit integrations/credit/sample --root .. --out "$work/report"`. Replay that report by replacing `--out` with `--verify`. The direct command uses the chosen local checkouts and does not enforce a Git revision.

| Exit | Decision | Operator action |
|---:|---|---|
| 0 | `accepted` | Match the returned `credits` to the reviewed orders and check prior consumption before release. |
| 1 | `refuted` | Stop. A Lean theorem excludes release for this evidence. Inspect `details.local`, `failed` and `unmatchedOrders` when present. |
| 2 | Invalid input or tool error | Correct the export, repository or toolchain. Read stderr. No decision is issued. |
| 3 | `pending` | Withhold the entire batch. Obtain missing receipts or a fresh confirmed branch, including any required reversals, and run again. |

`details.entries` gives each full nonce, source transaction, gross, fee cap, fee, finality fields, destination block and transaction coordinates, beneficiary, registered address, depth, and net for the **exact order and occurrence**. `details.snapshots` reports successive committed changes and outstanding balances. `details.merchantTransfers` lists the current watched transfers. Use integer-safe JSON tooling. Amounts in the report are base units.

Only exit 0 publishes reusable `credits`. Protect both `(sourceDomain, nonce)` and `(chainId, transactionHash, logIndex)` against reuse with durable uniqueness checks in the settlement transaction. The hub also compares these keys across the submitted batch. This command does not maintain cross-run state. Recheck after a reorganization.

## Prepare customer evidence

Keep the order registry, bridge journal and committed merchant book independent. Reconstructing one from the other can hide a wrong assignment. The checker accepts exactly the tree below. Files must be regular, without symlinks. Keep credentials, database files and executable code outside it. JSON is UTF-8 with unique keys and integer numbers. The limit is 4 MiB per file, except 32 MiB for `merchant/views.json`.

```text
bridge/
  deployment.json
  source.json
  destination.json
  journal.json
merchant/
  policy.json
  journal.csv
  balances.csv
  views.json          optional
iris/                 optional directory
  registration.json
  orders.json
  responses/
    manifest.json
    001.json          one JSON body per query
```

1. Follow the [CCTP export contract](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/rpc.md). [Deployment](sample/bridge/deployment.json) pins Circle domains, EVM chain IDs, contract addresses and required successor counts. Use an eight-byte order ID in `depositForBurnWithHook` or independent `links` of order, source transaction hash and full destination nonce for ordinary `depositForBurn`. Preserve the beneficiary Transfer's block hash, height, transaction hash, transaction slot and **block-wide** log index in the [bridge journal](sample/bridge/journal.json). A fee transfer has a different identity.
2. Export [source](sample/bridge/source.json) and [destination](sample/bridge/destination.json) RPC results. Preserve the anchor, contiguous headers including empty blocks and all transaction slots, the selected direct calls with calldata, their complete receipts, historical `decimals()` and destination `balanceOf` at the anchor and every block. Source `balances` is empty. Use 20-byte hex addresses, 32-byte hex hashes and ABI words, and canonical hex RPC quantities.
3. Follow the [merchant export contract](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/docs/rpc.md). [Policy](sample/merchant/policy.json) requires `kind = "mint"`, unique positive order IDs and unique deposit addresses, a zero-address payer, the net due in decimal text and zero refund cap. At most eight orders and eight ordered views fit a case. For each view include every block after the common merchant anchor up to 32 blocks, **all receipts** for those blocks, and opening and closing wallet reads for every order. If `transactions` is present include every transaction. The merchant adapter accepts up to 2,048 receipts and 8,192 logs over the views.
4. Omit `merchant/views.json` to reuse `bridge/destination.json` when it covers the entire merchant window. For a busy block with unrelated transactions, retain just the selected bridge calls in the bridge file and supply the full branch separately in `merchant/views.json`. For multiple refreshes supply `{"views":[…]}` in commit order. A reorganization replaces the branch after the common anchor. Preserve old views and the compensating journal entries.
5. Export [journal.csv](sample/merchant/journal.csv) with header `view,chain_id,token,block_hash,tx_hash,log_index,order_id,delta`. Include the signed changes for each commit, keeping the old occurrence key for a reversal. Export [balances.csv](sample/merchant/balances.csv) with `view,order_id,balance`, one stored balance per order per commit. Views start at zero. Use unsigned decimal IDs and plain decimal amounts, up to six fractional digits. Keep amounts within signed 64-bit base units. Never use floats.

If the merchant uses the [reference SQLite schema](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/scripts/export_sqlite.py), export isolated read-only backups in commit order. This writes the four merchant files into a fresh directory and checks that later snapshots retain the earlier journal prefix.

```sh
python3 -BS ../lean-stablecoin-ledger/scripts/export_sqlite.py \
  policy.json views.json "$work/merchant" cut0.sqlite cut1.sqlite
```

To exercise the [read-only collector](../rpc) against the sample's saved responses, use the following commands. The request lists transaction hashes and block boundaries. This path uses a single merchant observation.

```sh
python3 -BS -m integrations.rpc plan integrations/credit/sample --out "$work/request"
python3 -BS -m integrations.rpc capture "$work/request" \
  --recorded integrations/credit/sample --out "$work/export"
python3 -BS -m integrations.credit.run --root .. --input "$work/export" --out "$work/recheck"
```

## Verify a plain burn against an Iris archive

The optional `iris/` directory makes archive review mandatory for this case. [The offline example](sample-iris) has two ordinary `depositForBurn` calls on the FiatToken exercise, a pending poll and two completed observations. Use the first command below for the complete sample. The rest exercise the [read-only collector](../iris) on saved bodies with numbered filenames.

```sh
example=integrations/credit/sample-iris
python3 -BS -m integrations.credit.run --root .. --input "$example" --out "$work/iris-review"
mkdir "$work/collected"
cp -R "$example/bridge" "$example/merchant" "$work/collected"
python3 -BS -m integrations.iris "$example/iris/registration.json" "$example/iris/orders.json" \
  "$work/collected/iris" --archive "$example/iris/responses"
python3 -BS -m integrations.credit.run --root .. --input "$work/collected" --out "$work/checked"
```

Use the [CCTP Iris schema](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.md). `registration.json` pins the route and depths without `links`. `orders.json` is the independent order record with source transaction hash, depositor, fee cap, beneficiary, expected net amount, chain ID and token. `responses/manifest.json` lists each GET in order, its source-domain path, transaction hash, HTTP status and response filename. Retain the corresponding JSON bodies, up to 64 queries in 4 MiB total including the manifest. Use ordinary ASCII filenames beginning with a letter or digit and ending in `.json`. Keep authentication material out of this directory.

The checker reruns `lean-cctp/scripts/iris.py` over exactly the same source, destination and bridge journal bytes and checks every archive fingerprint. The generated deployment must match the supplied bridge registration including the ordered links. Formatting and address case are immaterial. [IrisRelease](Iris.lean) additionally requires equality of the entire typed RPC window. `CreditBatch.everyIrisOrder` proves the same source order, complete message and attestation pair consumed by the destination call, mint and booked payment. `details.local.iris.matched` is indexed by `completedResponses` and `destinationTransactions`. Repeated completed observations never add a payment.

An incorrect order, unconsumed message and attestation pair or conflicting deployment blocks release. A missing or pending last response withholds the batch. Malformed archives are invalid. No such outcome returns `credits`. Omit `iris/` only when independent links or a hook are the intended evidence. The simple RPC collector covers the chain files only. For an Iris review add the archive before sealing the case. The test bodies come from synthetic local calls. HTTP provenance, chronology and completeness remain external assumptions.

## What the certificate covers

### Two witnesses for the same transaction

[Shared receipts](Receipts.lean) are required for every overlap on `(chainId, blockHash, transactionHash)`, including former branches. Lean determines coverage from all merchant header slots and the bridge calls. For each overlap the [importer](receipts.py) retains the full merchant status and ordered log sequence, including the transaction slot, global log index, removal flag, emitter, topics, length and every data byte. It also records receipt sender and target and transaction sender, target, value and input when supplied. `CreditBatch.coverage` checks the merchant projection and the per-transaction log count against the ledger capture. `everyShared` proves equality to the bridge observation for every overlap, including in sparse mode.

A control truncates each merchant receipt after the watched Transfer. All individual order balances and the 2,000,000 total still agree. The merchant projection now contains two of its two supplied logs, so its local `allReceipts` remains true. The bridge saw three logs in the first receipt and four in the second. The joint check returns 1 and proves `¬ Agrees`. Inspect `details.sharedReceipts` for both counts, status, metadata and `firstDifferentLog`. This is the zero-based ordinal inside the transaction, with −1 for equal log sequences. The event's block-wide `logIndex` is checked separately. This detects contradictory supplied receipts. Joint omission by both observers still depends on the completeness of the source exports and the bridge's supported event profile.

[The joint proof](Binding.lean) imports the two freshly checked child observations. `CreditBatch.everyBurn` supplies the bridge's located payout, observed historical balance, successful merchant receipt with the same zero-to-beneficiary Transfer, matching invoice, fee bound and signed journal net at that exact key and order. The bridge checks order, nonce, net, maximum fee, intended receiver, token, message, executed finality and branch evidence. Shared block hashes must agree on height, parent and ordered transaction slots. Shared opening and closing balance reads must agree.

The same witness includes MessageSent and DepositForBurn at the source, then MintAndWithdraw and MessageReceived in the destination call containing the Transfer. `CreditBatch.consumed` checks all five fields of every exported row, including the source domain and full nonce. `everyCredit` proves the reverse direction from each published row to a source burn and that exact merchant payment. `uniqueKeys` rules out repeated nonce and transfer identities within the approved window.

[EveryCut](Contract.lean) proves the net for each tracked key and any subset of orders at every committed prefix. `Reviewed.change` proves the signed difference between any two cuts. `Reviewed.reversal` forces an exact negative adjustment when a previously eligible occurrence disappears. For a consistent book, gross burn equals posted net plus amounts waiting on the merchant branch plus fees. A completed release has no waiting amount.

The bridge threshold counts successors. Merchant depth includes the containing block. The latest merchant branch must satisfy **both** thresholds. A receding tip can leave a fully paid book and still require a hold. `bridgeDepthMet` identifies this case. A resolved conflict proves `¬ Release`, with `orderWithheld` when a specific invoice witness exists. A coherent pending book proves reconciliation and `withheld`. Missing RPC evidence can yield exit 3 without a proof. A proven local fault alone suffices for rejection.

The report's numeric table and flags are read back from Lean and checked again by kernel reduction. Fresh certificates are compiled with `--trust=0`, audited for theorem dependencies and replayed by `leanchecker`. Input digests bind the delivered report to the supplied bytes in the replay workflow. Only freshly regenerated source is executed. Keep the evidence and output private because certificates include transaction and business data.

**Trust boundary.** The caller supplies authentic deployment data, order links, RPC observations, branch selection and SQL cuts. The parsers and export process are trusted. For unrelated transactions in a busy merchant window above 128 receipts or 512 logs the importer scans the entire view and keeps watched events, ordered transaction hashes and per-transaction log counts in Lean. Inspect `details.local.merchant.coverage` for scanned and kernel counts. With `allReceipts = false`, selection of watched events depends on the importer. The proof checks internal consistency. It does not establish RPC authenticity, signature validity, trie inclusion, consensus finality, completeness outside the window or future execution. Forwarding wallets, pooled deposits, partial payments and refunds are outside this direct-mint profile.

## Recreate the exercises

```sh
python3 -BS -m integrations.credit.capture --root .. --out "$work/cases"
python3 -BS -m integrations.credit.check --root ..
```

The offline generator uses pinned RPC captures and fresh SQLite commits. For new in-memory deployments, install Node 24, npm and Git. The first line downloads public dependency sources. The local exercise uses no public RPC, external keys or funds.

```sh
(cd ../lean-cctp && npm ci --ignore-scripts --no-audit --no-fund && ./scripts/fetch.sh)
python3 -BS -m integrations.credit.capture --root .. --live --out "$work/live"
python3 -BS -m integrations.credit.check --root .. --live
```

[The harness](capture.mjs) runs the sibling's pinned Circle V2 contracts on Ganache with public synthetic test vectors. The plain path also runs the FiatTokenV2_2 implementation and proxies. [The exporter](capture.py) reads committed SQLite backups. The live check compares all 15 shared cases byte for byte and exercises three extra busy-block cases.

| Inputs under `cases/` or `live/` | Expected result |
|---|---|
| `accepted`, `fiat` | Accept the hooked test token and plain FiatToken. Beneficiary Transfer indices are respectively 0 and 1 in the single-transaction blocks. |
| `iris`, `iris-swapped` | Accept the bound Iris archive and reject the same observations with the two invoice beneficiaries exchanged. |
| `reassigned`, `transaction`, `block`, `chain`, `token` | Both local checks pass. Reject a swapped registry, different transaction, re-mined identical transaction, different chain or different token. All merchant totals remain 2,000,000. |
| `wrong-sql` | Reject the SQLite worker that assigns equal payments by amount. |
| `partial`, `unconfirmed`, `rollback` | Pending with 1,000,000, zero or zero posted. A reverted branch requires a reversal. |
| `restored` | Accept after changes of +2,000,000, −2,000,000 and +2,000,000. The same two credits survive once each. |
| `receded` | Both local checks pass. Withhold after removal of an empty successor leaves order 4101 short of bridge depth. |
| `busy`, `busy-offset`, `busy-local`, live only | Accept, refute or report invalid input for the different log observations described below. |

In the pinned Ganache 7.9.2 run, 128 ERC-20 approvals precede a mint in the same block. For the same Transfer, `eth_getTransactionReceipt` returns local index 0 and `eth_getLogs` returns block index 128. The fixture compares every other log field in order before using the block observations. The complete view has 130 receipts and 135 logs. The sparse ledger retains both watched Transfers at their original positions. The joint proof keeps all seven logs on those two calls and catches a one-byte change in an opaque event. Mixing index 0 on the bridge with 128 on the merchant side passes both local checks and fails jointly on order 4102. Using the repeated local ordinals for the full merchant block produces exit 2. The customer command never repairs submitted indices. These are isolated local controls and make no claim about a deployed bridge.

## Detect a repeated settlement

With the pinned workspace and the offline cases above, submit the initial and restored histories as two settlement requests. Their file digests differ and each passes alone. They refer to the same two economic credits. The expected batch result is exit 1 with two nonce and two transfer collisions. For a single reconciliation after a reorganization, submit the restored history once.

```sh
mkdir "$work/inputs"
cp -R "$work/cases/accepted" "$work/inputs/first"
cp -R "$work/cases/restored" "$work/inputs/restored"
cat > "$work/plan.json" <<'JSON'
{"schema":1,"cases":[{"id":"first","direction":"credit"},{"id":"restored","direction":"credit"}]}
JSON
python3 -BS -m factory.acceptance seal "$work/plan.json" --out "$work/sealed.json"
python3 -BS -m factory.acceptance batch "$work/sealed.json" --root .. --out "$work/repeated"
```
