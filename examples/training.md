# A wrong column passes the first test

[中文说明](training.zh-CN.md) · [General proof](Training.lean) · [Concrete case](TrainingCase.lean) · [Recorded values](../evidence/gallery.json) · [Project directory](../README.md)

One matrix column is copied from its neighbor. The loader writes all six weights exactly once. For a probe vector `[2, −1, 0]`, the restored projection returns the expected pair. At the next position the input becomes `[2, −1, 1]` and the first output changes from **−8 to −13/2**. The copy-plan checker rejects the wrong read before either projection is evaluated.

## Walk through the case

1. Take the [Conv1D adapter](../PROJECTS.md#lean-lora) in transposed storage. Its rank is 2 and its scale is 3/2. Undo the storage transpose after merging. The logical rows are `[−7/2, −1, −5/2]` and `[15/2, −1/2, −1/2]`, with bias `[1/2, −1]`.
2. Save the two rows separately. The [DCP-style plan](../PROJECTS.md#lean-resharding) loads columns 0–1 on one rank and column 2 on a second rank. In the altered plan, both reads of column 2 use source column 1. Destination coverage and source bounds alone miss the error.
3. Use the [packed samples](../PROJECTS.md#lean-seq-packing) `[11, 12, 13]`, `[21]` and `[31, 32]`. Feed the deterministic probe `[2, −1, p]` to the projection at each sample-relative position `p`. This probe deliberately ignores token contents. The library theorem also permits encoders that use the entire visible prefix.

| Input token | Position | Next target | Correct output 0 | Wrong output 0 |
|---:|---:|---:|---:|---:|
| 11 | 0 | 12 | −11/2 | −11/2 |
| 12 | 1 | 13 | −8 | −13/2 |
| 13 | 2 | ignored | −21/2 | −15/2 |
| 21 | 0 | ignored | −11/2 | −11/2 |
| 31 | 0 | 32 | −11/2 | −11/2 |
| 32 | 1 | ignored | −8 | −13/2 |

[`first_vector_agrees`](TrainingCase.lean) proves that both outputs match on the first input. [`changed_supervised_events`](TrainingCase.lean) checks all six events. Of the three supervised events, only the one with visible prefix `[11, 12]` and target `13` changes the first output. Position resets hide the wrong column on the first token of every sample. The final position of each sample still has a projection output, but its next-token target is ignored.

## What the joint theorem says

[`gather_eq`](Training.lean) locates the unique target chunk owning each in-bounds global weight and proves that reading its local coordinate returns the logical matrix cell. [`resume`](Training.lean) then proves that the loaded merged projection and the separate adapter branch agree for every input and fixed bias, for either storage orientation.

[`packed_resume`](Training.lean) lifts the equality to **any deterministic left-to-right fold over shifted targets and projection outputs**. One side uses the checked packed trace and data read from the restored buffers. The other processes each source sample independently with the unmerged adapter. The accumulator can depend on event order. The theorem assumes a checked batch, a checked merge, a checked plan and immutable saved buffers that agree with the candidate's logical matrix. The physical-to-logical transpose happens before checkpoint storage.

The case reuses the Conv1D fields and Transformers sample boundaries. The two-rank layout and probe are synthetic. The [fixture check](../factory/gallery.py) compares the exported fields with the pinned files. File authenticity, framework parsing, stochastic layers, gradient updates and floating-point evaluation are outside this proof. The separate [LoRA example](../PROJECTS.md#lean-lora) documents a binary16 difference. In that repository, run `lake exe lora --rounding`.

## Reproduce

From the portfolio root with Lean 4.35.0 and Python 3.11+, choose a fresh work directory.

```sh
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

For the complete directory replay, add the three projects behind the other interactive cases.

```sh
python3 factory.py --root ../work clone --https lean-wallet-calls lean-stablehlo lean-quantization
python3 -m factory.gallery --root ../work --out ../gallery-run.json
cmp evidence/gallery.json ../gallery-run.json
```

The replay compiles both training modules, audits their theorem dependencies and runs `leanchecker`. [The exporter](EmitDirectory.lean) also reads the wallet journal and evaluates the StableHLO and INT8 examples. The offline directory selects recorded observations. It does not invoke Lean in the browser.
