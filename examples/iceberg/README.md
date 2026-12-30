# A matching first page can still hide a deleted row

[中文](README.zh-CN.md) · [Comparison table](matrix.csv) · [Lean proof](../Visibility.lean) · [Audit](report.json) · [All industrial cases](../industrial.md)

**Checking only first-page amounts misses seven of eight faulty reads here.** Checking every column on the first page still misses two. One has a zero limit. The other requests one row and genuinely gets the right first row. The discrepancy begins at the second row.

## What ran

Two local Iceberg v2 tables contain the same data. Snapshot 202 adds file 1 and a position delete in the same commit. Snapshot 303 defers the delete to the next commit. Both snapshots should exclude physical position 2 of file 1. All indices start at zero.

```sql
SELECT file_id, ordinal, amount
FROM t
WHERE amount >= ? AND file_id >= ?
ORDER BY file_id, ordinal
LIMIT ?
```

Each snapshot uses ten parameter sets. The reference applies the file predicate in Arrow after a PyIceberg 0.10.0 scan. The two candidates push it down to PyIceberg 0.10.0 and 0.12.0. All scans apply the amount filter. Each recording contains planned tasks, loaded position deletes, the actual scan and the first ordered page. DuckDB 2.0.0 executes independent queries for the full result and ordered page at that snapshot.

| Snapshot | Pushdown version | Comparisons | Violations | Violations with matching page amounts | Violations with identical pages |
|---|---|---:|---:|---:|---:|
| 202 | 0.10.0 | 10 | 8 | 7 | 2 |
| 202 | 0.12.0 | 10 | 0 | 0 | 0 |
| 303 | 0.10.0 | 10 | 0 | 0 | 0 |
| 303 | 0.12.0 | 10 | 0 | 0 | 0 |

In Q01 through Q08 the older pushdown on snapshot 202 returns an extra `[1,2,8]`. Q09 sets the minimum to 9, which excludes the deleted row anyway. Q10 retains the task for file 0, giving the reader access to the shared delete file. This selection targets a historical regression and gives no estimate of production failure rates.

## Minimum page sizes that reveal the error

Let n be the prefix length of two captured results ordered by physical key. The [same_prefix and hidden_iff theorems](../Visibility.lean) characterize agreement for arbitrary lists and projections. The rows below instantiate the bounds with snapshot 202 and a minimum file ID of 1.

| Case | Expected positions | Old pushdown | First n with different keys | First n with different amounts |
|---|---|---|---:|---:|
| Q01, minimum 0 | 0,3,4,5,6 | 0,2,3,4,5,6 | 2 | 4 |
| Q05, minimum 7 | 3,4,6 | 2,3,4,6 | 1 | 4 |

At n equal to three, both sides of Q05 return three eights. At four, one result runs out while the other returns an extra eight. In Q01 the fourth amounts are 6 and 8. Lean proves the bounds for every prefix length of the recorded lists. Issuing a new query with a different limit may change the engine plan. For a migration, compare the full result multiset and ordered page, retaining file identity and original row positions.

## Repeat the comparisons

Start in the hub with Git, Bash, Python 3.11+, a C compiler and Lean 4.35.0. For an existing clean sibling checkout, skip cloning and replace `../lakehouse` with `..`.

```sh
python3 factory.py --root ../lakehouse clone lean-iceberg --https
python3 -BS -m factory.iceberg_grid --root ../lakehouse --jobs 4 --out ../grid
python3 -BS -m factory.iceberg_grid --root ../lakehouse --jobs 4 --verify ../grid
```

The [driver](../../factory/iceberg_grid.py) expands [60 recordings](records.jsonl) by snapshot and query, then by mode in the order `post`, `old`, `new`. Four of the Q05 files are the child's core fixtures, leaving 56 additional scans. The original `scripts/compare.py` issues a fresh `Compare.lean` with two input certificates and the comparison proof. All 40 comparisons enter `VisibilityRecords`, imported by `Visibility`. Both modules undergo a transitive axiom audit and `leanchecker` replay. The 851 declarations include repeated reference certificates, private lemmas and generated lemmas. The command exits 0 when the suite matches expectations, including all eight refutations.

To collect again, install [both child environments](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/README.md) as `.venv` and `.venv/legacy`. The live check rebuilds both tables and compares fresh output with the offline run. It assumes the capture environment, coverage and record conversion are trustworthy. Scope is limited to these unpartitioned tables, position deletes, filters and ordering.

```sh
python3 -BS -m factory.iceberg_grid --root ../lakehouse --live --jobs 4 --verify ../grid
```
