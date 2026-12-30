# Reconcile CCTP payments on two local Anvil chains

[中文](README.zh-CN.md) · [RPC collector](../rpc/README.md) · [Credit rules](../credit/README.md) · [Reference result](fixture/expected-live.json)

Two same-price orders arrive in reverse order. A SQLite worker that matches only the payer and price closes both orders at 1.000000 each. It credits the wrong transaction to each order. The correct worker produces **identical closing balances**. This exercise checks that Lean accepts only the journal with the right recipient and event for every order.

The live test calls the existing `integrations.rpc.reconcile --live --bulk --canonical` command against two fresh Anvil nodes. It also interrupts a canonical balance read by replacing the destination branch. The recording includes native headers, transactions, logs, token reads, synthetic Iris responses and SQLite exports. No binaries or generated proofs are required in the recording.

## Replay without a node

From the hub root use Python 3.11+, Git, [Lean and Lake](../../lean-toolchain) and the two [pinned projects](../../projects.json) in a trusted workspace. For a new workspace, `python3 -BS -m factory.acceptance setup credit --root ..` fetches and builds the checkouts. After setup the replay needs no network, npm packages or Anvil.

```sh
set -eu
work=$(mktemp -d)
python3 -BS -m unittest -v integrations.anvil.test
python3 -BS -m integrations.anvil --recorded --root .. --out "$work/offline"
python3 -BS -m factory.acceptance batch "$work/offline/accepted/plan.json" \
  --root .. --verify "$work/offline/accepted/review"
```

The unit tests check the raw RPC round trip, block receipt ordering, balance block hashes, order assignments and the local reader's restrictions. The exercise runs both reviews including the Lean checker. It exits 0 when **both expected decisions** and the input checks match. Use a fresh output directory.

## Deploy and collect again

Live mode uses Linux x86-64, Node 22.14+ and the pinned Circle sources in `lean-cctp`. The following optional setup downloads dependencies. Reuse an existing prepared checkout when available. The installer verifies the official npm archive and the Anvil 1.7.1 executable against [fixed digests](install.py). If the host lacks glibc 2.35, pass `--compat` at install time to extract a pinned Debian loader, libc and libm into the tool directory. This requires `ar` and leaves system libraries untouched.

```sh
set -eu
work=$(mktemp -d)
(cd ../lean-cctp && npm ci --ignore-scripts --no-audit --no-fund && npm run fetch)
python3 -BS -m integrations.anvil.install --out "$work/tools" --compat
python3 -BS -m integrations.anvil --live --root .. --tools "$work/tools" --out "$work/live"
cmp integrations/anvil/fixture/expected-live.json "$work/live/summary.json"
```

Omit `--tools` to reuse the identical verified binaries from `lean-wallet-calls/integration/evm/node_modules`. The exercise never connects to a configured provider. It starts two no-fork Shanghai nodes with no generated accounts, test chain IDs 31336 and 31337, fixed timestamps, FIFO and manual mining. Each binds only to `127.0.0.1` on an ephemeral port. All mutations use private Unix sockets after checking the peer PID, UID, client version, chain ID and empty genesis. The script uses local impersonation and synthetic gas balances for fixed public test addresses. No wallet, real funds or private key is involved. Use an isolated trusted host because local processes can access Anvil's own loopback listener. The driver terminates both children on normal return and on handled errors.

## Which collector options apply

Use the options independently on `integrations.rpc.reconcile` or [the second observer](../corroborate/README.md). The exercise CLI always uses both options for its two HTTP reviews.

* Choose `--canonical` only when both providers support historical `eth_call` by block hash with `requireCanonical=true`. Omit it for historical reads by height. Current-state-only nodes cannot supply either history.
* Choose `--bulk` when the destination provides every receipt in transaction order for a nonempty block via `eth_getBlockReceipts` within the collector's response limit. Omit it for individual receipt queries. The source still uses selected receipts.
* Unsupported requests stop collection. There is no automatic retry with weaker options. On a stable branch this exercise separately calls the collector over private IPC in all four combinations and compares the entire projected source, destination and merchant observations. These control queries are outside the HTTP counts in `summary.json`.

| Test | Order binding | Node coverage |
|---|---|---|
| This Anvil deployment and [its recording](fixture/credit) | Ordinary `depositForBurn` and synthetic Iris linking the source transaction to the full destination nonce | All four read modes on local Anvil. Both HTTP reviews and the three fault controls use both flags. |
| [Hook recording](../credit/sample) | `depositForBurnWithHook` carrying an eight-byte order ID | Four modes in file replay |
| [Ordinary recording](../credit/sample-iris) | Plain burn with Iris archive | Four modes in file replay |

For live Ganache hook and ordinary paths use `python3 -BS -m integrations.rpc.check --root .. --live` after dependency setup. That check uses individual receipts and reads by height. This Anvil recipe deploys only the ordinary path. The general [collector](../rpc/README.md) can also take independently approved plain-burn links via `--deployment`. The exercise does not generate real attestations or test arbitrary hook payloads.

The bridge and merchant read the **same destination node** through different methods. Matching outputs demonstrate consistent processing of one observation source. Two fresh deterministic Anvil runs also share software, configuration and test vectors. For operational corroboration use [separate providers](../corroborate/README.md) with independent trust and the same approved orders, cut and books. Replaying the fixture twice cannot establish that independence.

## Expected observations

[compile.mjs](compile.mjs) builds Circle's CCTP V2 contracts at `4061786a` with Solidity 0.7.6 and FiatTokenV2_2 at `405efc10` with Solidity 0.6.12, including the proxies and linked SignatureChecker. The test checks deployment addresses, deployed bytecode fingerprints, route, minters, token precision, historical supply and balances. The two chains use the same token address. Chain ID remains part of the payment identity.

* Source block 24 burns 2,000,027 base units in two plain `depositForBurn` calls. The destination processes `receiveMessage` in the opposite order using the existing public test attestations. A synthetic Iris archive is reconstructed from mined calldata and `MessageSent` events. No public Iris service is contacted.
* Destination block 21 contains two approvals interleaved with two receives. Block 22 contains another approval. Block 23 is empty. The merchant receives 5 receipts and 13 logs across two real `eth_getBlockReceipts` calls. The bridge selects the two receive transactions. An independent `eth_getLogs` scan feeds the SQLite worker.
* Per review the collector sends 10 `eth_call` requests with EIP-1898 `blockHash` and `requireCanonical=true`. These cover both token precisions and two beneficiary balances at the anchor and each of three successor heights. A separate control reads the actual supplies and fee account. In `summary.json` destination balances are ordered by 4101, 4102 and treasury.

| Order | Destination transaction index | Block log index | Gross | Treasury fee | Net |
|---|---:|---:|---:|---:|---:|
| 4102 | 1 | 2 | 1,000,000 | 0 | 1,000,000 |
| 4101 | 3 | 7 | 1,000,027 | 27 | 1,000,000 |

| Case | Reconcile exit | Observation |
|---|---:|---|
| Exact journal | 0 | Two credits and verified matching shared receipts |
| Amount-only journal | 1 | Same owner intent, chain data and balances. Lean refutes the merchant journal. No credits. |
| Drop an unrelated approval receipt | 2 | Both mints remain. The block receipt count disagrees with the header. |
| Revert and re-mine before a balance read | 2 | The untouched request for the old hash receives Anvil error `-32001`. A read at the same height on the new branch shows zero supply. |
| Retry after replacement | 3 | The selected receipt has disappeared. The collection stays pending. |

Only live mode runs the three transport controls. None publishes a review. The drop is injected in the read-only HTTP adapter. The branch replacement uses an actual local `evm_snapshot` and `evm_revert`. Successful reads and the interrupted historical call are forwarded to Anvil over IPC without substituting heights or constructing receipt responses.

## Inspect and reuse

`request/` contains the two accounting cuts, transaction selection and synthetic Iris archive. Under `accepted/` and `amount-only/` inspect `collection.json`, `inputs/credit`, `review/report.html` and `review/cases/credit/result.json`. Only `merchant/journal.csv` differs between the reviewed inputs. The live test also compares the captured files, [runtime fingerprints](fixture/deployed.json) and summary to the recording. To inspect one accepted case directly use `integrations/anvil/fixture/credit` as input to the [credit checker](../credit/README.md).

This verifies reconciliation over supplied observations. It assumes the host, compiler, nodes, synthetic test attestations and accounting export are trusted. It covers one deterministic branch replacement where Anvil forgets the old block. It makes no claim about retained side chains, public consensus, Iris availability, production finality or other providers. A later reorganization still requires a new review. Cross-run consumption needs [durable history](../REGISTRY.md).
