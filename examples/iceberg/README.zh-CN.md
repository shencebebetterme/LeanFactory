# 首页相同，删除的行仍然可能被读出

[English](README.md) · [逐项对照表](matrix.csv) · [Lean 定理](../Visibility.lean) · [审计结果](report.json) · [全部工业案例](../industrial.zh-CN.md)

**如果迁移测试只对比第一页金额，本例的 8 个错误结果会漏掉 7 个。** 对比首页的每个字段也会漏掉两例，其中一例页长为 0，另一例页长为 1。后一例的首行确实正确，第二行才有区别。

## 执行了哪些查询

在两个本地 Iceberg v2 表上使用同一批数据。快照 202 把文件 1 和位置删除放在同一次提交。快照 303 将相同删除推迟一次提交。文件 1 的物理位置 2 自始至终应该被删除。编号从 0 开始。

```sql
SELECT file_id, ordinal, amount
FROM t
WHERE amount >= ? AND file_id >= ?
ORDER BY file_id, ordinal
LIMIT ?
```

每个快照使用十组参数。对照组在 PyIceberg 0.10.0 扫描之后让 Arrow 应用文件条件，候选组分别把文件条件下推给 0.10.0 和 0.12.0。金额条件始终在扫描端。每份记录同时保留执行计划、实际加载的位置删除、扫描行和排序后的首页。DuckDB 2.0.0 在固定快照上分别查询全集和有序首页。

| 快照 | 下推版本 | 比较次数 | 违反扫描要求 | 违例中首页金额相同 | 违例中首页各字段均相同 |
|---|---|---:|---:|---:|---:|
| 202 | 0.10.0 | 10 | 8 | 7 | 2 |
| 202 | 0.12.0 | 10 | 0 | 0 | 0 |
| 303 | 0.10.0 | 10 | 0 | 0 | 0 |
| 303 | 0.12.0 | 10 | 0 | 0 | 0 |

快照 202 的旧版下推在 Q01 至 Q08 多读了 `[1,2,8]`。Q09 的最低金额为 9，已删除的记录也过不了这个条件。Q10 保留文件 0 的扫描任务，读取器通过它取得共享删除文件。上表是针对这个历史回归选择的测试，不能解释为生产故障率。

## 页长阈值

对已经采集并按物理位置排序的两份完整结果，令 n 为要比较的前缀长度。[same_prefix 和 hidden_iff](../Visibility.lean)给出任意两份列表和字段投影的一般条件。原始记录开始不同时，投影仍可能相同。下表是将定理实例化到快照 202、文件编号至少为 1 的两份正反例。

| 对照 | 正确位置 | 旧版下推位置 | 首次能从行号发现的 n | 首次能从金额发现的 n |
|---|---|---|---:|---:|
| Q01，金额至少 0 | 0、3、4、5、6 | 0、2、3、4、5、6 | 2 | 4 |
| Q05，金额至少 7 | 3、4、6 | 2、3、4、6 | 1 | 4 |

例如 Q05 的前三笔金额都是 8。取四笔时，正确结果只有三笔，故障结果有四笔。Q01 的第四笔则是金额 6 与 8 的差异。Lean 证明覆盖这些固定列表的任意前缀长度，另行提交不同 LIMIT 的查询可能改变执行计划。迁移前建议同时对照完整行多重集和有序页面，保留文件身份及过滤前的物理行号。

## 复验和重采

从总仓运行。先准备 Git、Bash、Python 3.11+、C 编译器和 Lean 4.35.0。已有同级子仓时可跳过克隆并把 `../lakehouse` 换成 `..`。

```sh
python3 factory.py --root ../lakehouse clone lean-iceberg --https
python3 -BS -m factory.iceberg_grid --root ../lakehouse --jobs 4 --out ../grid
python3 -BS -m factory.iceberg_grid --root ../lakehouse --jobs 4 --verify ../grid
```

[采集与复验程序](../../factory/iceberg_grid.py)按快照、查询、读取方式展开 [60 份记录](records.jsonl)。每组依次为 `post`、`old`、`new`。Q05 包含子仓的四份主样本，另有 56 份记录。每份对照都调用子仓原版 `scripts/compare.py`，将新签发的两个证书和比较定理放入 `Compare.lean`。40 份证明共同编译为 `VisibilityRecords`，再编译 `Visibility`。两模块都经过公理依赖检查和 `leanchecker` 复验。851 条声明包含重复使用的对照、私有及自动生成引理。所有 8 个预期拒绝均得到反证时，整组复验返回 0。

按[子仓重采说明](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/README.zh-CN.md)在 `lean-iceberg` 中准备 `.venv` 和 `.venv/legacy` 后，可重新建表运行三种读取。执行环境、采集完整性和原始文件到记录的转换仍需信任。此实验只覆盖给定的无分区表、位置删除、谓词与排序。

```sh
python3 -BS -m factory.iceberg_grid --root ../lakehouse --live --jobs 4 --verify ../grid
```
