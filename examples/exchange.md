# Can the right bytes carry the wrong answer?

[中文](exchange.zh-CN.md) · [Lean proof](Exchange.lean) · [Recorded verdicts](../evidence/exchange.json)

Two CPU workers dispatch eight top-2 expert jobs for four tokens. The first Gloo AllToAll carries job IDs. The second carries integer responses in the opposite direction. Rank 1 sends one response to rank 0. It occupies input slot 0 on rank 1 and output slot 3 on rank 0, after three local responses.

| Response sent | Response received | Transport | Expert replay |
|---:|---:|---|---|
| −6 | −6 | Pass | Pass, output `[-16, 18, -11, -18]` |
| −6 | −5 | Reject at round 1, sender 1, peer 0 | Reject |
| −5 | −5 | Pass | Reject |

The second and third rows are deliberate mutations. Changing both endpoints preserves every wire equality. The expert checker independently reconstructs the expected responses from the routing inputs and the supplied dense response table.

A second pair of real Gloo runs uses **eight equal responses**. A worker swaps two entries in its inverse permutation. Both runs produce `[-6, 8, 12, 10]` on identical wires. The expert checker rejects the swapped job IDs. The [joint theorem](Exchange.lean) proves that only the inverse changed, that the observed outputs are equal and that the altered IDs do not restore the original order.

[The runner](../factory/exchange.py) submits each of the five records to [both checkers](../PROJECTS.md#lean-collectives). Each project's verifier decodes the input independently and compares its regenerated certificate byte for byte. The runner then compiles the ten emissions in separate namespaces, audits their dependencies and runs `leanchecker`. It records model, wire and proof hashes. For each case Lean equates the [expert records](../PROJECTS.md#lean-moe-routing) projected into the network model with the exact trace checked for delivery. The positive proofs derive inverse coverage, the full list of recovered jobs and equality with the single-rank weighted sum.

This model assumes faithful capture, a trusted response table, consecutive rank IDs and exact integers within the transport range. It does not establish progress or the correctness of the network, floating-point kernels or learned experts.

Run from the hub with a fresh workspace and output path.

```sh
python3 factory.py --root ../work clone --https parallel
python3 -m factory.exchange --root ../work --out ../exchange.json
cmp evidence/exchange.json ../exchange.json
```

## Check what the expert actually read

[WorkerExchange](WorkerExchange.lean) adds an integer ReLU network. It uses model weights, routing inputs and physical slot observations. Three Gloo calls exchange counts, packets and tagged scalar replies. The transport checker independently decodes the int64 buffers. Lean proves that packing the worker data produces exactly those buffers on all five recordings.

| Run | Wire | Expert | Consequence |
|---|---|---|---|
| `two` | Pass | Pass | Eight jobs on two workers produce `[4, 97, -1, 180]`. |
| `empty` | Pass | Pass | One worker sends no tokens, the other receives no jobs. |
| `four` | Pass | Pass | A four-worker placement preserves all eight restored scalars and all four totals. |
| `wrongRead` | Pass | Reject | Worker 1 reads −1 in place of −2. ReLU maps both −9 and −10 to zero. All hidden values, wires, restored scalars and totals match `two`. |
| `wrongWrite` | Pass | Reject | A local change from −11 to −10 moves the third total from −1 to 2. |

The general theorem `joint` follows each live slot back to its token and expert. It locates the job tag and scalar at words `2i` and `2i+1` in the outgoing reply and proves that the scalar is restored at that job's index. The theorem `masked` exhibits a real packet whose feature differs from what the expert consumed.

The two experiments issue 20 certificates across four modules and replay them with `leanchecker`. The [paired profile](../evidence/COMPARISONS.md) also tests proof substitution. The model assumes faithful and complete observations, trusted inputs and weights, and overflow-free integer execution. It excludes router training, network progress and floating-point experts.
