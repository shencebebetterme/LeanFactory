# Both records pass. Which transaction delivered the order?

[中文](settlement.zh-CN.md) · [Lean proof](SettlementLink.lean) · [Wallet input](delivery-wallet.json) · [Results](../evidence/settlement.json) · [Directory](../README.md)

Order 42 closed with a payout of 101 and a refund of 9. The escrow held 110. The wallet confirmed all three calls. Now change the order ID in the wallet's delivery call to 43. Both records still pass their own checks. **Comparing the two records reveals that the delivery calls disagree.**

## Follow the payout to the call

1. In the [order](../PROJECTS.md#lean-erc7683), the solver address ends in `dd` and the payment address chosen before delivery ends in `cc`. The solver delivers 1,000 units on chain 10. The escrow on chain 1 pays 101 units to the chosen address and refunds 9 to the maker. These are two different assets.
2. The [wallet](../PROJECTS.md#lean-wallet-calls) confirms calls 0, 1 and 2. Calls 0 and 1 share a receipt at transaction index 5. Call 2 is in transaction 6. Both the batch and the block use zero-based indices.
3. Compare the chain, sender, gateway, zero native value and full `deliver(uint256,address,uint256,address)` calldata. The four arguments are the order ID, beneficiary, amount and payment recipient. Only call 1 matches. The journal puts it in the first transaction.

| Change | Wallet confirmed | Order accepted | Candidates | Reconciliation |
|---|---|---|---|---|
| Original | Yes | Yes | 1 | First transaction |
| Swap calls 1 and 2 | Yes | Yes | 2 | Second transaction |
| Repeat delivery at call 0 | Yes | Yes | 0 and 1 | Ambiguous within one receipt |
| Repeat delivery at call 2 | Yes | Yes | 1 and 2 | Ambiguous across receipts |
| Change the order ID to 43 | Yes | Yes | None | No matching call |
| Change only the payout recipient | Yes | No | 1 | Invalid settlement |
| Keep only the pending status | No | Yes | 1 | No final confirmation |

The [runner](../factory/settlement.py) checks 17 record pairs. It also flips the low bit in each of the 132 bytes of calldata, one at a time. Every mutation passes both independent checks and fails reconciliation. One of these mutations changes 42 to 43.

## Proof and assumptions

[`located`](SettlementLink.lean) proves that the matching call is unique and belongs to exactly one successful journal row. [`locate_singleton`](SettlementLink.lean) proves that a unique candidate on a confirmed trace always yields a transaction hash. [`paid_delivery`](SettlementLink.lean) connects fulfillment, payment bounds, escrow conservation and receipt attribution. [`paid_address_in_calldata`](SettlementLink.lean) proves that the last argument in the matching call is the actual payment recipient.

This example combines [EIP-5792](https://eips.ethereum.org/EIPS/eip-5792) traces with one single-delivery protocol using the [ERC-7683](https://ercs.ethereum.org/ERCS/erc-7683) resolver interface. Requiring a unique candidate is a local reconciliation policy. Expired and aborted orders can close correctly with a refund and have no paid fulfillment to match.

The wallet journal is synthetic. Its delivery arguments come from the pinned `lean-erc7683/examples/filled.json`. The host supplies call attribution, evidence of actual transfers and finality on both chains. Identical payloads can also recur at different times. The proof establishes consistency of the supplied records. No wallet connection or transaction submission is involved.

## Run locally

Use Lean 4.35.0 and Python 3.11+ in the portfolio root. Choose a fresh output path.

```sh
python3 factory.py --root ../work clone --https lean-wallet-calls lean-erc7683
python3 -m factory.settlement --root ../work --out ../settlement-run.json
cmp evidence/settlement.json ../settlement-run.json
```

Once the two libraries are built, compare a single pair or pass several pairs in a row.

```sh
./scripts/settlement.sh ../work examples/delivery-wallet.json ../work/lean-erc7683/examples/filled.json
```

Each pair emits one JSON line. `confirmed` and `accepted` record the independent checks. `candidates` lists matching positions. `match` gives the unique call index and transaction hash, or `null` if reconciliation failed. Input and parsing errors exit with a nonzero status.
