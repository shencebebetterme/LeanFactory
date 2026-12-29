# Can the right bytes carry the wrong answer?

[中文](exchange.zh-CN.md) · [Lean proof](Exchange.lean) · [Recorded verdicts](../evidence/exchange.json)

Two CPU workers dispatch eight top-2 expert jobs for four tokens. The first Gloo AllToAll carries job IDs. The second carries integer responses in the opposite direction. Rank 1 sends one response to rank 0. It occupies input slot 0 on rank 1 and output slot 3 on rank 0, after three local responses.

| Response sent | Response received | Transport | Expert replay |
|---:|---:|---|---|
| −6 | −6 | Pass | Pass, output `[-16, 18, -11, -18]` |
| −6 | −5 | Reject at round 1, sender 1, peer 0 | Reject |
| −5 | −5 | Pass | Reject |

The second and third rows are deliberate mutations. Changing both endpoints preserves every wire equality. The expert checker independently reconstructs the expected responses from the routing inputs and the supplied dense response table.

[The runner](../factory/exchange.py) gives each record to [both checkers](../PROJECTS.md#lean-collectives). It compiles six emitted verdicts in separate namespaces, audits their dependencies and runs `leanchecker`. The [joint proof](Exchange.lean) maps the [expert records](../PROJECTS.md#lean-moe-routing) into the collective model. It connects element delivery to inverse permutation and equality with the single-rank weighted sum. Both negative cases use the original routing inputs.

This model assumes faithful capture, a trusted response table, consecutive rank IDs and exact integers within the transport range. It does not establish progress or the correctness of the network, floating-point kernels or learned experts.

Run from the hub with a fresh workspace and output path.

```sh
python3 factory.py --root ../work clone --https parallel
python3 -m factory.exchange --root ../work --out ../exchange.json
cmp evidence/exchange.json ../exchange.json
```
