# Follow bridge receipts into merchant payments

[中文](README.zh-CN.md) · [Joint proof](../Credit.lean) · [Checked report](../../evidence/credit.json) · [Other industrial cases](../industrial.md)

Two people receive the same asset from a CCTP destination contract. Each then calls ERC-20 `transfer` on that very instance to pay a separate merchant. The SQLite merchant importer uses the two transfers as its source of credits. The mint and payment are distinct events.

The combined check catches a swapped order registry even though both local ledgers pass. Of 2,000,027 test units burned, 27 go to fees and 2,000,000 are forwarded to merchants. The two bridge messages have different full nonces with identical low 64 bits.

## Reproduce

Run in this directory, with the two pinned projects already built. Set both variables to the project roots. Use the first command for an offline rebuild, and the second to repeat the EVM runs once the CCTP dependencies have been installed. See [producer setup](../../evidence/SOURCES.md).

```sh
CCTP=../../../lean-cctp
LEDGER=../../../lean-stablecoin-ledger
./check.sh "$CCTP" "$LEDGER"
./check.sh "$CCTP" "$LEDGER" --live
```

From the hub root, `python3 -m factory.joins Credit --root ..` rebuilds the recorded merchant ledgers, reissues six certificates and replays the two combined Lean modules. Node and Solidity sources are only needed for the optional EVM run.

## How the records are linked

1. The live driver runs the original CCTP capture with raw logs. The successful trace, raw calls and independently computed SQL postings must reproduce the pinned bytes.
2. [The forwarding experiment](forward.mjs) reuses the project's Solidity compiler and in-memory networks. It checks the same burns, reverse-order mints and rejected calls. Raw CCTP observations must match the first run byte for byte. It keeps this second destination instance alive and measures transfers and balances on that same token.
3. The [Python importer](forward.py) replays the CCTP logs and SQL journal, decodes the new ERC-20 transfer events independently, inspects the balances and runs the original merchant SQLite refresh code. It repeats each refresh to check idempotence.
4. The [aligned](records/good.json) and [swapped](records/bad.json) merchant inputs differ only in two order identifiers and the corresponding two booking identifiers. Both verify locally with exit 0. [Comparison](records/comparison.json) identifies both wrong payers in the second ledger. [Raw transfers](records/forward.json) include logs and observed balance changes.

| Local height | Payers | Merchant wallets | Merchant postings to date | New rows |
|---:|---|---|---|---:|
| 101 | 1,000,000 each | 0 each | Before first refresh | 0 |
| 102 | 0 and 1,000,000 | 1,000,000 and 0 | 0 each | 0 |
| 103 | 0 each | 1,000,000 each | 1,000,000 and 0 | 1 |
| 104 | 0 each | 1,000,000 each | 1,000,000 each | 1 |

## What Lean establishes

[Credit.forwarded](../Credit.lean) applies to any fully paid cut. It assumes valid bridge and merchant histories, agreement on order, payer, chain, asset and amount, and bridge receipts no later than the merchant anchor. From a positive reconciled balance it derives a confirmed payment from the bridge beneficiary. It checks the amount and destination, and proves the net posted against both that occurrence and that order equals the bridged credit. The concrete theorem `paidOrders` covers each burn. In the swapped registry `neitherPaid` rules out the association for both orders at any cut.

The EVM uses local test tokens, an ephemeral test attester and explicit callers. Heights, block grouping, the empty successor at 104, synthetic identifiers, index 0 and the two-confirmation rule are test inputs. The test has no signed customer transactions, public finality or external funds. Registration and completeness of observations remain external. Equal monetary flows cannot identify individual fungible units.
