# How one byte changes an expert

[中文说明](README.zh-CN.md) · [Recorded run](../evidence/handoff.json) · [Training replay](training.md) · [13 industrial cases](industrial.md)

Consider four unsigned input bytes `a,b,c,d`. A synthetic router sends a token to the highest scoring expert, breaking ties by the lowest ID. Put `s = a + b`. The wide scores from [this projection](router.json) are

| Expert | Wide score | Pairwise i16 score | Repaired score |
|---|---|---|---|
| E0 | 127s | min(32767, 127s) | 64s + 63s |
| E1 | 64s + c | 64s + c | 64s + c |
| E2 | d | d | d |

The paired kernel saturates the sum of the first two products **before** adding the second pair in a wider accumulator. At `a = b = 255`, expert 1 ties the clipped E0 when `c = 127`. Increment c and E1 wins by one. The mathematical winner is still E0. The repaired E0 uses two pair sums bounded by 32,640 and 32,130, then widens before adding.

## Reproduce

Run in the root of this repository, using the pinned Lean toolchain, Bash, Git and Python 3.11+. Pick a fresh directory for the generated files.

```sh
python3 factory.py --root ../work clone lean-mxfp4-convert lean-dlpack lean-quant-audit lean-moe-routing
python3 -m factory.handoff --root ../work --out ../case
cmp evidence/handoff.json ../case/report.json
```

The runner builds four pinned checkouts. After cloning, this experiment needs no network, external Python packages, model weights or accelerator. With existing local sibling checkouts, omit `--root` and skip cloning. Omit `--out` to use a temporary directory. For the basic failure proof alone, run `lean examples/Handoff.lean`.

## Exact failure set

[Handoff.lean](Handoff.lean) proves a necessary and sufficient condition for a change. Either the first two bytes sum to 509 and c is at least 192, or they sum to 510 and c is at least 128. The fourth byte is free. Two ordered pairs yield 509, one yields 510. The count is therefore

```text
(2 × 64 + 1 × 128) × 256 = 65,536 out of 256⁴ rows.
```

The theorem `Handoff.enumerated` gives a unique index in `Fin 65536` for each failing input, with explicit inverse maps. The ratio **1 in 65,536** counts the input space of this router in this lane order. Actual workloads need not be uniform.

## Five recorded tokens

The [input rows](inputs.json) use the same synthetic expert probe. We hold the activation vector fixed to isolate routing. All gates equal one, capacity is five per expert and row indices start at zero. Outputs below are **32 times** the exact affine value.

| a, b, c, d | Wide expert | Paired expert | Repaired expert | Wide / paired / repaired output ×32 |
|---|---|---|---|---|
| 255, 255, 127, 0 | 0 | 0 | 0 | 15627 / 15627 / 15627 |
| 255, 255, 128, 0 | 0 | **1** | 0 | 15627 / **−23022** / 15627 |
| 254, 255, 192, 17 | 0 | **1** | 0 | 15627 / **−23022** / 15627 |
| 0, 0, 1, 255 | 2 | 2 | 2 | −41186 / −41186 / −41186 |
| 0, 0, 1, 1 | 1 | 1 | 1 | −23022 / −23022 / −23022 |

### An unused response can still be wrong

The first token selects E0. Change only the supplied response of E2 for that token by **1/32**. Every selected score, worker reading and combined output is unchanged. The dispatch checker correctly accepts that isolated record. The joint check also binds every supplied response to the typed checkpoint and therefore detects the change. [`Replay.unobserved`](Replay.lean) proves both verdicts. Compare `Dispatch.json` and `Unobserved.json` in the output directory. `Replay.reported` checks the stored claims against the actual converted affine calculation.

## What is checked

1. [Bridge.lean](Bridge.lean) derives the score formulas using the deployment kernel and the MoE library's exact top-1 order. It proves that the DLPack byte view of the tiled scales is in bounds and agrees with the converter's layout for every supported shape. For three experts, acceptance implies equality of the selected affine row and all its scale reads.
2. [Batch.lean](Batch.lean) allows independent lane permutations after repair. For any batch, fixed integer gates and per-token input vectors, a physical grid accepted by the MoE checker gives the same combined output as dense reference routing. Slot order and holes can vary.
3. [Checkpoint.lean](Checkpoint.lean) constructs the source checkpoint from its nibble, scale and bias formulas. The kernel computes three responses on row 3 with input lane `x[k] = k % 251 − 125`. The converter's base unit is 2⁻¹³³, so a displayed integer in the table corresponds to 2¹²⁸ of those units. The theorem `Fixture.output_changes` characterizes the exact output failure set.
4. [The runner](../factory/handoff.py) converts 2,880 live coefficients, compares all 90 scale addresses, checks each affine result independently with rational arithmetic, and compares six serialized tensor fields with [the Lean generator](Emit.lean), including padding. Changing bit 0 at target scale offset 24 must fail. The old physical dispatch must also fail against repaired scores.
5. [Replay.lean](Replay.lean) imports four generated certificates. It checks the normalized split plan with residual L1 mass 126, the DLPack view, the bad byte theorem and the grid for the recorded scores. `Replay.final_values` substitutes the converted affine computation for the supplied response table. [The script](../scripts/bridge.sh) checks transitive axioms and replays all nine modules using `leanchecker`.

These theorems concern typed data and exact arithmetic. File decoding, OS reads, compiler behavior, runtime kernel choice, hardware, floating-point accumulation, training and whole-model inference are outside the proof. Worker responses and grid observations are constructed offline. The replay checks correspondence to the generated artifacts in this run.

## Try substituting a certificate

After the four-project replay, run `./scripts/substitute.sh ../work ../case` from the hub. The script generates a valid Lean certificate from the altered record and checks it in isolation. It then substitutes that certificate in a temporary directory. The test passes only when the joint proof rejects the response table at `Replay.input_tables`. A missing tool or unrelated Lean error fails the test.
