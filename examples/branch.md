# Did the new branch deliver the wallet request?

[中文](branch.zh-CN.md) · [Lean proof](Branch.lean) · [Eleven certificate checks](../evidence/branch.json)

A local Anvil contract credits an item and increments a counter. A wallet sends three calls. The second one requests 3 units for item 9. After rolling back to block 2, the collector runs a new branch and asks Viem to wait for the original transactions. Every adopted transaction succeeds. In all three runs the counter goes from 13 to 2 and back to 13.

| Replay | What the indexer sees | Does the wallet request match? |
|---|---|---|
| Same transactions mined again | Three logs in new blocks | Yes, with the original hashes |
| Higher gas limit on the second call | A new hash for that call | Yes, with the new location |
| Replace that call and change its input | Three correctly indexed logs | No. Item 8 gets the 3 units |
| Replay an old range response | Same transaction hashes, old block hashes | The indexer rejects the first log |
| Shorten the first receipt and its range result to `0x04` | A valid one-byte log with numeric value 4 | Both checks pass separately. The joint proof requires 32 bytes |
| Combine the first wallet with the second branch | Both checks pass separately | The second transaction and the suffix length disagree |

The first three rows use the [wallet collector](../PROJECTS.md#lean-wallet-calls) and the [receipt checker](../PROJECTS.md#lean-reorg). The collector reads transaction receipts for the wallet. It separately calls `eth_getBlockReceipts` for every block and `eth_getLogs` for each whole suffix. Viem calls the second run `repriced`. The gas limit changes from `0x30000` to `0x40000` and the gas price stays zero. The last three rows are controlled changes. The stale case replaces only the observed range response in the first adoption, keeping the new blocks and receipts intact.

## Proof boundary

[Branch.Common](Branch.lean) checks chain ID, start height, an unrestricted query, headers, transaction lists and each transaction's receipt position, success bit and logs before filtering. It checks that every receipt log has exactly one 32-byte data word. It does not compare the observed range response, wallet waits, requests, or final balances. The two successful replays discharge these shared-input conditions in the kernel. The stale response also satisfies them. `Branch.short_word` proves that shortening one payload leaves the numbers unchanged but violates the joint result.

For any two accepted ranges and an accepted wallet trace sharing those inputs, `Branch.handoff` proves that the observed logs in both ranges have full-width data and deliver the requested calls in order. It proves that the new log positions match the wallet's waits, use no old block hash and reconstruct the final balances. For an arbitrary index and missed or delayed updates at or above the fork, rolling back and scanning restores the new suffix. Entries below the fork are retained. Any prefix of a tail that preserves the restored index also leaves the result intact.

The model trusts the selected branches, receipt completeness, RPC capture and the pinned decoders including width and hex checks. The methods share one local node. The collector controls the replacements. These checks cover a dedicated contract with one event per successful call. Fork choice, contract execution, finality, and the behavior of other wallets are outside this proof.

## Replay

Use fresh paths from the hub.

```sh
python3 factory.py --root ../branch-work clone lean-wallet-calls lean-reorg --https
python3 -m factory.branch --root ../branch-work --out ../branch.json
cmp evidence/branch.json ../branch.json
```

[The runner](../factory/branch.py) reissues and verifies three wallet certificates, six captured range certificates and two derived cases. The range checker rejects the stale response and accepts the short payload. The kernel rules out a matching wallet delivery for both. Two removed branches have identical recordings and share a proof digest. It compiles both combined modules, checks transitive axioms and runs `leanchecker`. [Live recapture](../evidence/SOURCES.md) repeats all nine recordings. The offline reader includes the extra range inputs and both modules under `wallet-delivery` and `receipt-window`.
