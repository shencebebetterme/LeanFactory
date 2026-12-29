# What did a refusal actually disprove?

[中文](VARIANTS.zh-CN.md) · [Proof results](variants.json) · [Measurements](measurements.json) · [Compiled inputs](READBACK.md) · [Source recordings](COMPARISONS.md)

Consider a resumed training run. Change the last learning rate on **both** branches so that they agree with each other but miss a scheduled decay. Can one still prove that the saved checkpoint resumes correctly?

For this example the answer is yes. Lean proves that the checkpoint passes its original test, that the original deterministic continuation theorem holds, and that the recorded history fails a separate consistency requirement. A fresh CPU run of PyTorch StepLR identifies the skipped decay.

## Three questions per record

Each of eight commands has four successful and four refused variants. These are new inputs derived from pinned recordings. Each has a fresh certificate. They exercise eight of the existing 64 paths. The tables separate the command’s verdict from the two propositions checked in Lean.

| Expected and observed CLI exit | Original witness | Original conclusion | Cases |
|---|---|---|---:|
| 0, accepted | True | True | 32 |
| 1, verified refusal | True | True | 4 continuation histories |
| 1, verified refusal | False | True | 3 KV traces and 2 expert traces |
| 1, verified refusal | False | False | 23 |

For instance, the [worker theorem](../factory/variants/statements.py) compares a projection of the expert records and a reference weighted sum. Swapping two offsets that read equal features can preserve that projection. Two wrong gates can have cancelling contributions. The stronger checks on offsets and individual weights still fail.

## Reproduce one family

Use a trusted hub checkout and a fresh output path. The first command can download the pinned child. The next two run locally with Lean and the Python standard library.

```sh
python3 factory.py --root .. clone lean-resharding --https
out=$(mktemp -d)
python3 -m factory.variants --root .. --out "$out/proofs" --check continuation
python3 -m factory.variants --root .. --verify "$out/proofs" continuation
```

Start with `continuation/missed-final-decay.json` and the neighboring `.lean` file. Search `FactoryChanges.lean` for `Change2`. The number is the one-based position in the report's `variants` array. `Inspect.lean` checks the compiled theorems. The record in `FactoryReplay.json` and its Lean source are the unmodified baseline.

For all eight, start a new output directory. The optional measurements need the [project environments](SOURCES.md). If they are stored under a separate parent, add `--venvs "$envs"` to the last command. The two Node dependencies belong in their respective child checkouts.

```sh
python3 factory.py --root .. clone --https lean-resharding lean-collectives lean-reorg lean-parquet \
  lean-seq-packing lean-stablehlo lean-erc-vaults lean-moe-routing
out=$(mktemp -d)
python3 -m factory.variants --root .. --jobs 2 --out "$out/proofs" --check
python3 -m factory.variants --root .. --jobs 2 --verify "$out/proofs"
python3 -m factory.variants.measure --root .. --jobs 2 --out "$out/results.json" --check
```

Both drivers take the labels below as optional positional arguments. Success returns 0 even when a refusal was expected. Failed checks return 1. Invalid arguments such as a repeated label or an existing output path return 2. A failed run can leave partial files. Only a successful run with a fresh report counts. The [standard rebuild](README.md) and its reader ZIP cover the original paths. These two reports are optional and reproducible separately.

## What was measured?

The links in the first column open the input generators. The last column links to the independent execution or calculation and describes its limits.

| Label | Controlled change | Local comparison and limits |
|---|---|---|
| [continuation](../factory/variants/continuation.py) | Move the checkpoint, renumber groups or reshard. A mistake shared by both histories can affect the last rate, short-batch cursor, second moment or generator state. | [PyTorch](../factory/variants/live/continuation.py) restores the model, AdamW and StepLR. It reruns one shared suffix per pair of identical histories, with 14 steps, 46 examples and 32 rank-local steps. Logical ranks share one backward pass. DCP loading and distributed transport are excluded. |
| [overlap](../factory/variants/overlap.py) | Change waits, post order or handles with the group payloads fixed. Two cyclic schedules admit no strict completion order. | [CPU Gloo](../factory/variants/live/overlap.py) replays six shared groups once in a safe order and checks 24 rank outputs. A separate enumeration tries 84,960 candidate orders offline. A timed wait blocks in this model. No cyclic execution or timeout prediction is needed. |
| [receipt-window](../factory/variants/receipt_window.py) | Change topics, keep a stale result or reuse an index occupied by a filtered-out log. All eight counts agree. | [In-process Ganache](../factory/variants/live/receipt_window.mjs) replays two local branches. The filtered scan still matches in `hidden-collision`. The unfiltered scan exposes the duplicate block-global index. Raw receipt indices are recorded separately. Branch choice and finality are trusted. |
| [groups](../factory/variants/groups.py) | Change the row groups while keeping the scan size, hide null statistics, or move a strict cutoff by one microsecond. | [PyArrow, DataFusion and DuckDB](../factory/variants/live/groups.py) compare the full table with each manually selected scan. In two cases the result agrees but the remaining statistics allow one more match. A replacement preserving those statistics adds row 3 or 5. See the separate native scan below. |
| [kv-decode](../factory/variants/kv_decode.py) | Change V indices, repeat a K gather, keep stale layer order or read a masked copy with equal data. | [Llama CPU](../factory/variants/live/kv_decode.py) compares all 544 recorded logits with clean cached and uncached runs. PyTorch replays the edits on the recorded K/V grid. Seven event streams still match. This does not recompute logits through a faulty model. |
| [window](../factory/variants/window.py) | Change one signed start interval at a time. The endpoints can agree while interior starts differ. | [JAX and StableHLO](../factory/variants/live/window.py) lower four graphs and compare XLA CPU with the interpreter and an address enumeration 80 times. Six of 20 start tuples select different origins, four with identical values. Results cover these graphs and intervals. |
| [custody](../factory/variants/custody.py) | Join two settled rounds and advance one positive transfer. All four pairs retain the same final balances and log multiset. | [ethers](../factory/variants/live/custody.mjs) decodes and re-encodes 448 events and reconstructs 12 readings at each of 336 steps. Four prefixes overpay. The calculation trusts roles, initial balances and log capture. It does not rerun contract bytecode. |
| [workers](../factory/variants/workers.py) | Change offsets, features, a hidden activation or selected gates. All final sums agree. | [PyTorch CPU and two Gloo processes](../factory/variants/live/workers.py) check 54 jobs and 30 token results, replaying 24 AllToAll calls with recorded inputs. This checks the transfers and local computations separately. |

In the two `twins` cases the complete scan returns IDs `[3, 9, 10, 16]`. The manual plans return that list and `[3, 16]` respectively. A separate DataFusion 55.0.0 query on the actual Parquet file returns `[9, 10, 16]` in both cases. A separate execution of its leaf reads groups `[3, 4, 5]`. The variant certificate checks the specified manual plan against the recorded full scan. See [the measured native pruning example](COMPARISONS.md).

## What binds the results?

1. [Generation](../factory/variants/__init__.py) compares each input recording with its pinned Git object and recapture digest. Each new JSON value must differ from every source for that command and every other variant. Cases use local invariants or reference calculations to predict the decision.
2. [Replay](../factory/variants/runner.py) issues and verifies the nine certificates per command. Each new proof is checked in isolation with Lean at trust level zero and with `leanchecker`. A [joint module](../factory/variants/proof.py) substitutes each new record into the original compiled propositions. A [second check](../factory/variants/probe.lean.in) checks the record, theorem, sign and use of the positive witness. For continuation, it also checks the direction of the separate measurement proposition.
3. The eight 9 × 9 grids cover 648 pairings. All 576 wrong pairings return 2. In 576 extra trials the verifier also rejects another proof body bearing the correct input digest. Only the CLI sees the modified bodies. `--verify` rebuilds from trusted inputs and compares the whole directory as data.
4. [Measurement](../factory/variants/measure.py) regenerates the inputs and reissues the certificates. It compares both digests with the proof report. Its JSON includes one measurement per label and tag. A comparison tests the specific observation in the table. It cannot authenticate an external system or establish general correctness of the capture software, numerical kernels or RPC provider.
