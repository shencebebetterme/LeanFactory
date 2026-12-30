# Which Parquet row owns this Arrow child?

[中文](scan.zh-CN.md) · [Lean proof](Scan.lean) · [All six records](../evidence/scan.json)

A query selects file rows 3, 9, 10 and 16. Rows 9 and 10 contribute no children. When a consumer uses the parent index from each chunk as a global index, the eight child values survive exactly. Four writes go to the wrong row.

| Replay | File IDs from the query | Parent IDs in the flat output | What fails |
|---|---|---|---|
| First query | 3, 9, 10, 16 | four from 3, four from 16 | Nothing |
| Second query | 12, 15 | two from 12, three from 15 | Nothing |
| Cross the two valid recordings | first query | second query | The file agrees but the predicates differ |
| Prune across midnight | 9, 10, 16 | four from 3, four from 16 | The two leaf plans each scan 11 rows. One drops row 3 |
| Reuse a chunk-local index | 3, 9, 10, 16 | all eight labeled 3 | Four duplicate addresses despite correct values |

## What joins the two proofs

[Parquet](../PROJECTS.md#lean-parquet) numbers the input before applying a SQL filter. [Arrow](../PROJECTS.md#lean-apache-arrow) filters a nullable list of structs, flattens it and records tags and values after IPC. In [Scan.join](Scan.lean) the only common inputs are the grouped timestamps, time cutoff and target time of day. The hypotheses also require each checker to accept its own trace. The proof establishes three consequences.

1. The selected parent IDs agree in order, including rows containing a null or empty list.
2. Each file row and child slot occurs at most once.
3. A write of value `x` at file row `i` and slot `k` occurs exactly when the query hits `i` and the source list has `x` at `k`. A null struct is a child. A missing list has no children.

The proof equates SQL selection with the Arrow mask for nonnegative timezone-free microsecond timestamps, including nulls. It derives the common row numbering before comparing selections. Nothing in the common input fixes a hit list or write address.

## Reproduce

Run from the hub with a fresh checkout directory and report path.

```sh
python3 factory.py --root ../scan-work clone lean-parquet lean-apache-arrow --https
python3 -m factory.scan --root ../scan-work --out ../scan.json
cmp evidence/scan.json ../scan.json
```

[The runner](../factory/scan.py) checks that all six records name the same 3,338-byte Parquet file. It reissues and verifies each certificate at its own project, compiles the combined module, audits the transitive axioms and runs `leanchecker`. [Recapture](../evidence/SOURCES.md) also repeats the real executions. The offline reader includes both modules and the original file under `groups` and `nested`.

The file contains IDs and timestamps. The nested data is deterministic enrichment in memory. These were independent executions. DataFusion's leaf and full plan ran separately. The developer deliberately introduced the parent indexing error. Trust the recorded observations, file decoding, physical buffers and tags. The theorem covers the extracted values and the recorded writeback. It makes no claim about storage reads, Arrow internals or IPC implementation correctness.
