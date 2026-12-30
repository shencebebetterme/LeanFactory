# Apache Iceberg 读取引擎升级验收

[English](README.md) · [REST 与 SQLite 目录](CATALOG.zh-CN.md) · [批量样例](sample/batch.json) · [Lean 证明库](https://github.com/shencebebetterme/lean-iceberg) · [LeanFactory](../../README.zh-CN.md)

[读取 S3 对象](s3/README.zh-CN.md) · [导入 Arrow IPC 或 Parquet 查询结果](export/README.zh-CN.md) · [批次验收与 JUnit](../ACCEPTANCE.zh-CN.md) · [字段 ID 与外部引擎](COLUMNS.zh-CN.md) · [Flink 有界读取](flink/README.zh-CN.md)

**一笔已删除的订单又出现了，表现为相同行从 3 份变成 4 份。** Spark 和 PyIceberg 0.10.0 对同一订单查询返回的去重结果完全一致。保留重复次数后，前者有 9 行，后者有 10 行。证书还定位到 `data/region-west/orders-2.parquet` 的位置 2，该位置被删除，投影值恰好为 `["tea", 5, true]`。多笔订单的投影相同，因此无法仅据此断定多出的那一份一定来自该物理行。

把升级前后读取引擎的实际输出分别与冻结快照独立计算出的结果比较。一次可以验收多张表、多个快照或多条查询。每项已完成的比较都有新生成的 Lean 证书、单项决策和机器可读的逐行差异。

## 离线运行

从 LeanFactory 仓库根目录执行。需要 Python 3.11+、Lean 4.35.0，以及含 `scripts/accept.py` 的 [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg) 仓库。`root` 指向可信子仓库所在的父目录。验收器会构建 Lean 库并运行该仓库的验证器，请确保工作区由操作方控制。工具链安装完成后，只需要 Python 标准库和 Lean，无需 JVM、数据库或联网。

```sh
root=..
dir=integrations/iceberg
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.run --root "$root" --input "$dir/sample" --out "$work/pass"
python3 -BS -m integrations.iceberg.demo --scenario regression --out "$work/input"
code=0
python3 -BS -m integrations.iceberg.run --root "$root" --input "$work/input" --out "$work/report" || code=$?
test "$code" -eq 1
cat "$work/report/diffs/orders.json"
python3 -BS -m integrations.iceberg.check --root "$root"
```

| `--scenario` | 实测结果 | 退出码 |
|---|---|---:|
| `accepted` | Spark 3.5.8 搭配 Iceberg 1.9.2 和 1.10.2，均使用行读取模式，分别返回 9 条订单和 3 条结算记录。 | 0 |
| `cross` | DuckDB 2.0.0 的 Iceberg 扩展与 PyIceberg 0.12.0 逐项匹配相同的参考结果。 | 0 |
| `regression` | 订单表的候选结果换成 [PyIceberg 0.10.0 的实测输出](recordings/orders-legacy.json)，茶订单从 3 份增至 4 份。 | 1 |
| `repair` | 历史读取器作为基线，候选正确。需要先确认基线差错，再批准切换。 | 1 |
| `pending` | Spark 的 Iceberg 1.10.2 向量模式无法读取该样本的 RLE 布尔列。[中断记录](recordings/orders-vectorized.json)没有结果行。 | 3 |
| `invalid` | 把[最新快照返回的 6 条结算记录](recordings/settlements-latest.json)与前一快照配对，绑定不一致。 | 2 |
| `equality` | 等值删除与位置删除并用时，DuckDB 2.0.0 和 Spark 搭配 Iceberg 1.10.2 均返回 18 行。 | 0 |
| `equality-regression` | [DuckDB 1.5.2](catalog_cases/duckdb-legacy.json) 仅返回 12 行，其中缺少两份仍然有效的 `["east", 100]`。 | 1 |
| `equality-pending` | PyIceberg 0.12.0 报告暂不支持等值删除。 | 3 |

三张表均由本地脚本生成，业务数据为合成数据。上表中的查询结果均由原版引擎产生，反例用不同的实测记录配对。[测试](check.py)还故意修改输入，覆盖保持行数但替换内容、两个读取器同时出错、空结果、参考记录冲突、软链接和旧证书。

## 验收自己的表

使用 Iceberg REST 或 SQLite 目录时，可以[只读查询指定表并直接验收](CATALOG.zh-CN.md)。入口会核对独立批准的表根路径、UUID 和指定快照，若目录指针在检查期间变化则停止发布。运行环境需能按原始路径读取本地文件。下面也提供无需目录访问权限的静态元数据方案。

### 安装可选的采集工具

准备 Java 17 并设置 `JAVA_HOME`。实测环境为 Linux、CPython 3.13.2、Java 17.0.9。已有冻结清单及读取结果时，可直接执行上面的离线命令。

```sh
root=..
dir=integrations/iceberg
repo="$root/lean-iceberg"
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
python3 -m venv "$dir/.venv"
spark="$dir/.venv/bin/python"
"$spark" -m pip install -r "$dir/requirements.txt"
"$spark" -B -m integrations.iceberg.runtimes
```

[runtimes.py](runtimes.py) 从 Maven Central 获取两个固定版本的 Scala 2.12 连接器 JAR 并核对 SHA-256。每次采集都会再次核对所选 JAR、实际 Spark 版本及加载的 Iceberg 版本。测试主机缺少系统 Java 17，未设置 `JAVA_HOME` 时，Spark 环境内另装的 `jdk4py==17.0.9.2` 提供了本地运行时。

### 固定快照并采集两次

选择一张可信、只读、本地可访问的 Iceberg v2 表。保留有效的原始文件路径，包括元数据指向的清单和 Parquet 文件。指定确切的元数据 JSON。完整输入可参考[订单](sample/orders/snapshot.json)和[结算](sample/settlements/snapshot.json)样例。

```json
{
  "snapshotId": 202,
  "columns": ["sku", "quantity", "shipped"],
  "predicates": [
    {"column": "region", "op": "eq", "value": "west"},
    {"column": "store_id", "op": "ge", "value": 20},
    {"column": "quantity", "op": "ge", "value": 2},
    {"column": "shipped", "op": "notNull", "value": null}
  ]
}
```

将下面的 `metadata`、`query` 换成真实路径，使用对应的快照 ID、列名和筛选条件。所有条件按 AND 组合，支持 `eq`、`lt`、`le`、`gt`、`ge`、`isNull` 和 `notNull`。空值判断的参数写 JSON null。日期使用 YYYY-MM-DD，精确小数使用保留规定小数位数的字符串。长整数在整个导出链路中都要保持整数精度。

```sh
metadata=/data/orders/metadata/v2.metadata.json
query=/data/review/orders-query.json
work=$(mktemp -d)
reader="$repo/.venv/bin/python"
"$reader" -B "$repo/scripts/upgrade.py" --freeze-only --metadata "$metadata" \
  --query "$query" --out "$work/frozen"
snapshot="$work/frozen/snapshot.json"
for version in 1.9.2 1.10.2; do
  "$spark" -B -m integrations.iceberg.spark_export --runtime "$version" --mode row \
    --metadata "$metadata" --snapshot "$snapshot" --out "$work/$version.json"
done
"$reader" -B "$repo/scripts/upgrade.py" --metadata "$metadata" --query "$query" --recheck "$snapshot"
python3 -BS -m integrations.iceberg.pack --out "$work/review" \
  --case orders "$snapshot" "$work/1.9.2.json" "$work/1.10.2.json"
python3 -BS -m integrations.iceberg.run --root "$root" --input "$work/review" --out "$work/out"
```

[Spark 采集器](spark_export.py) 使用[静态元数据](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/main/java/org/apache/iceberg/hadoop/HadoopTables.java)和[指定 snapshot-id 的历史读取](https://iceberg.apache.org/docs/1.10.2/spark-queries/)，通过列引用和类型化字面值构造 DataFrame 筛选条件。读取前后都检查元数据、清单列表和各文件的摘要。行模式明确禁用向量读取。若生产环境使用向量模式，请传入 `--mode vectorized`。样例中实测的布尔 RLE 读取中断写出待补记录并返回 3，其他采集错误返回 2。采集器不会在出错后悄悄换模式。

### 接入其他引擎

可以让独立采集器直接输出[读取结果格式](sample/orders/candidate.json)。在指定快照上执行相同筛选和投影，提供且只提供 `format`（值为 `iceberg-result-v1`）、`binding`、`engine`、`version`、`columns` 和 `rows`。绑定包含表 UUID、数字快照 ID、元数据原始字节摘要、查询摘要和清单摘要。生产侧必须按实际读取的输入核对这些值。请保留空值、重复次数和列顺序。去掉 `--freeze-only` 可请求当前 PyIceberg 和 DuckDB 的输出 `pyiceberg.json` 和 `duckdb.json`。含等值删除的快照可用 `--duckdb-only` 搭配独立的 Spark 采集。

批量验收可重复传入 `--case ID SNAPSHOT BASELINE CANDIDATE`。候选结果暂缺时用 `--waiting ID SNAPSHOT BASELINE ENGINE VERSION`。ID 以小写英文字母开头，最长 64 个字符，仅允许小写英文字母、数字、连字符和下划线。输出均使用新路径。请按敏感数据管理这些文件，冻结清单包含已删除的物理行。离线入口仅接收数据文件，不接收 SQL、扩展钩子或可执行文件路径。

## 阅读及复核结果

打开 `proofs/batch/Decision.lean` 查看整个读取计划的证明。[批次规则](Batch.lean)要求非空计划和唯一的查询编号，并逐项匹配计划顺序、表 UUID、快照、元数据、清单与查询摘要，以及两个读取器的名称和版本。[生成器](approval.py)将本次新生成的 `proofs/ID.lean` 放入分开的命名空间，引用各自的快照、观测行与行级证明。每个 `RowsN.lean` 保留原始输入摘要。也可以从 `result.json` 的 `details.batchProof`、`details.batchAudit` 查看入口和模块摘要。

| 生成的定理 | 审核含义 |
|---|---|
| `everyReader` | 计划中的每一项都找得到。指定的基线和候选分别符合物理参考结果，二者只允许行顺序不同。 |
| `missingReader` 与 `blocked` | 至少一项缺候选，已提交的基线和候选均无行级反例，整批无法通过。 |
| `mismatch` 与 `blocked` | 至少一份已提交的读数不符合参考结果。即使另外还有缺项，仍有反证。 |

命令会运行 Lean 内核、定理依赖审计和 `leanchecker`。请在审批阶段独立保存 [`intent` 摘要](../ACCEPTANCE.zh-CN.md)，以免采集方同时删掉某个读取要求和对应的导出。证明针对所给计划及解码后的观测。外部任务是否真的使用指定引擎、原始文件和转换是否可信，需要另行确认。`details.readerStatus` 只指读取器核验。[字段演进对照](COLUMNS.zh-CN.md)未区分两种读取方式时，外层验收仍可能暂缓。

`result.json` 的 `details.tables` 按表汇总，`details.checks` 列出各次查询的引擎版本、判定、行数、绑定、候选相对基线的变化和证书摘要。`diffs/ID.json` 提供所有变化行及两侧的出现次数。`maskedLocations` 把证书中最多 8 个匹配的已删除位置映射到文件名。若快照含等值删除，`survivingLocations` 还可定位最多 8 个仍符合查询条件的物理位置。文件编号和位置从 0 开始。

* **通过（0）** 要求两侧在所有查询上分别符合独立参考结果。只有这时才输出顶层 `snapshots`。
* **否证（1）** 表示至少一侧已有不一致的证明。细分为候选回退 `regression`、基线错误 `baseline-failed`、两侧相同错误 `shared-failure` 或两侧不同错误 `both-failed`。同批次有其他待补项也不会掩盖否证。
* **待补（3）** 表示缺少候选结果，且已有结果均通过。基线仍有自己的证明。若提交了空行数组，则按完整的零行结果验收。
* **无效（2）** 包括输入格式或绑定不符、基线缺失、同一逻辑键上的参考结果冲突，以及构建或证明重放失败。诊断写入标准错误，不发布结果目录。

通过项的键由规范表 UUID、快照 ID 和 `querySHA256` 组成。查询摘要取紧凑 UTF-8 JSON 的 SHA-256，对象键排序，非 ASCII 字符不转义。计算 `rowsSHA256` 时逐行按同样规则编码，按字节序排序后组成紧凑 JSON 数组，再计算 SHA-256，保留全部重复项。单批内同一键只能对应一个已验证答案。[总验收策略](../../factory/acceptance/protocol.py)也会核对跨批次的相同键。

`proofs/ID.lean` 按顺序绑定快照、基线和完整候选文件的原始字节。验证器重新生成证明，逐字节比对，并用 `--trust=0` 重放自行生成的代码。完成上面的自有表流程后，可直接复核。

```sh
python3 -BS "$repo/scripts/accept.py" "$work/review/orders/snapshot.json" \
  "$work/review/orders/baseline.json" "$work/review/orders/candidate.json" \
  --verify "$work/out/proofs/orders.lean"
```

[Iceberg.Upgrade](https://github.com/shencebebetterme/lean-iceberg) 的证明对象是类型化清单。每个投影值的期望次数，等于应用有效的位置删除和等值删除后仍满足条件的物理行数。每份通过的结果都是该答案的排列。`Replay.agree1` 证明两个通过的导出具有相同多重集。失败时证书指出次数不符的行并否证其正确性。按表和批次汇总由确定性的 Python 代码计算。文件解码、类型转换、摘要、采集和真实执行的对应关系仍需外部保证。离线证明无法鉴别伪造采集或覆盖未提交的查询。

范围限本地 Iceberg v2 表、Parquet 文件、稳定的无分区或 identity 分区、位置删除、有界的等值删除，以及类型固定的 int、long、boolean、string、date、decimal 列。暂不覆盖加密文件、所选列的模式演进、连接、聚合或有序分页。具体行数、单元格数和列数上限见[子仓格式](https://github.com/shencebebetterme/lean-iceberg)。每批最多 64 个检查项，每个文件最多 64 MiB，每次比较最多 128 MiB，整批最多 256 MiB。证明或时间预算不足时，不会把未完成的读取判为通过。

## 重采实测数据

[采集脚本](live.py) 用 PyIceberg 创建订单表，并用 [Spark DataFrameWriterV2](https://iceberg.apache.org/docs/1.10.2/spark-writes/) 和本地 Hadoop 目录写入结算表。结算表有两次提交，从第二版元数据指定读取第一次提交。投影包含大于 2⁵³ 的标识符、日期和 `DECIMAL(20,2)`，后一次提交让符合条件的 3 条记录翻倍。每个连接器使用独立 JVM。重新采集时表 UUID、快照 ID、文件名和字节摘要可能变化，测试会比较逻辑观测并重新核验证书。

```sh
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
work=$(mktemp -d)
"$spark" -B -m integrations.iceberg.live --root "$root" --out "$work/captured"
python3 -BS -m integrations.iceberg.check --root "$root" --recaptured "$work/captured"
"$spark" -B -m integrations.iceberg.live --lineitem --root "$root" --out "$work/scale"
```

可选的 [dbgen lineitem 样例](https://github.com/shencebebetterme/lean-iceberg) 会新建一张表，对比两个 Spark 连接器版本以及 DuckDB 与 PyIceberg。实测 **6,005 条物理行**中有 **882 条匹配记录**，投影去重后为 **322 种**。两组证书对应相同的 `rowsSHA256`，前缀为 `611f23a67709b794`。可查看规模样例目录中的 `measurement.json`、`input/` 和 `report/`。这里只比较正确性，不作吞吐量或性能排名结论。
