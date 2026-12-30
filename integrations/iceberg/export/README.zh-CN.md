# 导入 Arrow IPC 和 Parquet 查询结果

[English](README.md) · [实测结果](sample/measurement.json) · [Iceberg 验收入口](../README.zh-CN.md) · [重命名与引擎升级](../COLUMNS.zh-CN.md)

基线和候选都可直接使用查询引擎写出的列式文件。导出端另行记录一份精简的作业信息，说明这些文件对应哪次执行、哪条查询和哪个快照。导入工具负责逐行转换、打包和调用现有 Lean 验证器。引擎侧无需把查询结果逐行转成 JSON。

**为什么需要独立的作业记录。** 真实 DuckDB 查询在[前一快照](sample/settlements/duckdb/manifest.json)和[后一快照](sample/later/duckdb/manifest.json)导出逐字节相同的 Parquet 文件，因为新增的结算单属于筛选范围以外的部门。两份结果各自都正确，但若把后一份交给前一快照验收，导入器会拒绝。仅看结果行或 Parquet 文件 SHA-256 无法发现这种错配。

## 运行归档案例

在 LeanFactory 根目录执行，使用 Linux、Python 3.11 及以上版本和[含 Lean 工具链的可信子仓](../README.zh-CN.md#离线运行)。列式文件在独立进程中解码。默认使用 `<root>/lean-iceberg/.venv/bin/python`，需要 PyArrow 27.0.0 及其 Parquet 模块。该环境已就绪时跳过创建与安装步骤。

已有独立环境时，在 `record`、`convert`、`verify` 和 `export.check` 命令上加 `--decoder-python "$py"`。将 `py` 设为可信的解释器文件路径。相对路径从调用目录计算，仅在命令行指定，不从导出文件读取。单独切换外层 Python 不会切换解码器。直接输入标准 JSON 结果时无需 PyArrow。

```sh
dir=integrations/iceberg/export
repo=../lean-iceberg
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$dir/requirements.txt"
py="$repo/.venv/bin/python"
"$py" -IB -c 'import pyarrow, pyarrow.parquet; print(pyarrow.__version__)'
work=$(mktemp -d)
orders="$dir/sample/orders"
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$orders/pyiceberg.arrow" --out "$work/current"
code=0
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$orders/legacy" --out "$work/legacy" || code=$?
test "$code" -eq 1
cat "$work/legacy/report/diffs/orders.json"
cat "$work/legacy/imports.json"
python3 -BS -m integrations.iceberg.export.check --root ..
```

第一组比较 DuckDB 2.0.0 的 Parquet 文件与 PyIceberg 0.12.0 的 Arrow IPC 文件，两侧均为 9 行。第二组导入 PyIceberg 0.10.0 写出的两份流文件，共 10 行。Lean 否证指出 `["tea", 5, true]` 应有 3 份，却出现了 4 份。`imports.json` 中的 `candidate.witnessMatches` 给出每一份对应的分片文件、片内行号和全局行号，编号从 0 开始。证书还指出一条相同投影的源表删除位置。由于投影重复，无法断言多出的一份必定来自某一条物理记录。

## 接入自己的数据仓库

1. 为批准的结构化查询[冻结物理清单](../README.zh-CN.md)。也可从[目录](../CATALOG.zh-CN.md)或 [S3 入口](../s3/README.zh-CN.md)获取 `snapshot.json`。
2. 让两个引擎在明确指定的快照上执行相同的投影和筛选。在导出端，根据实际作业独立记录下表各字段。确切格式见[实测回执](sample/orders/duckdb/manifest.json)中的 `execution` 对象。
3. 选择下方的清单方式或单文件内嵌方式。将导出目录或文件与独立冻结的 `snapshot.json` 一起交给验收器。每次调用的输出均使用新目录。

| 执行记录字段 | 应使用的来源 |
|---|---|
| `format` | 固定为 `iceberg-execution-v1` |
| `engine`、`version` | 实际引擎、版本及相关连接器版本 |
| `tableUuid`、`snapshotId` | 实际读取的表和快照，快照 ID 保持整数 |
| `metadataSha256` | 该作业使用的确切元数据文件原始字节摘要 |
| `inventorySha256` | 随执行计划下发并与作业输入核对过的物理清单摘要 |
| `query` | 实际执行的结构化查询，含快照 ID、有序投影和谓词。导入器会独立重算其规范化摘要 |
| `rowCount`、`partCount`、`complete` | 作业完成时报告的总行数、分片数和布尔值 `true`。必须至少有一个带类型的文件，可以是零行 |

### 普通 Parquet 或 Arrow 文件

作业完成后在导出端执行 `record`。传入独立记录的执行对象和作业提交的完整有序文件列表。列表中只放数据文件，去掉成功标记和查询计划。此命令不接收目标快照，会检查总量，保留原始二进制内容，写出仅含 `manifest.json` 和编号文件的目录，并打印清单摘要。

```sh
python3 -BS -m integrations.iceberg.export record --root .. \
  --execution /exports/job/execution.json \
  --files /exports/job/part-000.parquet /exports/job/part-001.parquet \
  --out "$work/candidate"
python3 -BS -m integrations.iceberg.export verify --root .. --id inventory \
  --snapshot /review/snapshot.json --baseline /exports/baseline \
  --candidate "$work/candidate" --out "$work/review"
```

导出任务也可直接生成[文件清单](sample/orders/legacy/manifest.json)。每个分片记录简单文件名、编码（`parquet`、`ipc-file` 或 `ipc-stream`）、字节数、SHA-256 和行数。数组顺序决定全局行号。缺件、多余文件、重复引用、链接和摘要不一致均拒绝。独立分片中的重复数据行会保留。

### 单个文件内嵌执行信息

完整结果只有一个文件时，可将执行信息写入模式元数据的 `leanfactory.iceberg.execution.v1` 键，值为 UTF-8 JSON。下例假设引擎已生成 PyArrow 表 `result`，并独立记录了 `execution`。写 Parquet 时也可保留相同元数据。没有这个键的单文件需要搭配生产端清单。

```python
import json
import pyarrow as pa

key = b"leanfactory.iceberg.execution.v1"
value = json.dumps(execution, ensure_ascii=False, allow_nan=False).encode("utf-8")
table = result.replace_schema_metadata({**(result.schema.metadata or {}), key: value})
with open("answer.arrow", "xb") as out:
    with pa.ipc.new_file(out, table.schema) as writer:
        writer.write_table(table)
```

### 复用现有基线或合并多张表

`convert` 输出普通 `iceberg-result-v1` 文件及导入回执，只检查格式和绑定字段，尚无正确性判定。`verify` 的任一侧也可传入已有结果 JSON。需要多表验收时，可在 [pack](../pack.py) 中重复传入 `--case` 后交给[离线入口](../run.py)。

```sh
python3 -BS -m integrations.iceberg.export convert --root .. --decoder-python "$py" \
  --snapshot "$orders/snapshot.json" --source "$orders/pyiceberg.arrow" --out "$work/converted"
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$work/converted/result.json" --out "$work/combined"
python3 -BS -m integrations.iceberg.run --root .. \
  --input "$work/combined/input" --out "$work/replayed"
```

如作业调度器或制品库能独立提供可信摘要，给 `convert` 传入 `--source-sha256`，或给 `verify` 传入 `--baseline-sha256` 和 `--candidate-sha256`。目录使用清单文件原始字节的摘要，独立文件使用整份文件的摘要。

## 判定和适用范围

* `verify` 产出 `input/`、`report/`、`imports.json`。通过返回 0，否证返回 1。确实尚未导出时，用 `--waiting ENGINE VERSION` 替代 `--candidate PATH`，基线正确则返回 3 并保留基线证明。已完成的空结果会照常核验。缺失文件、未完成的作业和快照错配均返回 2，不发布输出。
* 列名、顺序和逻辑类型必须与冻结投影一致。支持有符号 int32、int64、布尔、UTF-8（含 large string 和字典字符串）、date32 和精度最高为 38 的 decimal128，精度和小数位数须完全匹配。拒绝二进制、浮点、时间戳、无类型空列、扩展类型和嵌套列。有类型的空值和所有重复记录均保留。日期转 ISO 日期，金额保留固定位数。导入时保留行序用于定位，验收时比较无序多重集。
* 对 [Arrow IPC](https://arrow.apache.org/docs/format/Columnar.html)，即使一般应用可直接关闭连接来结束流，本入口也要求现代八字节结束标记。IPC 文件还会交叉检查索引和顺序读取结果。[Parquet](https://parquet.apache.org/docs/file-format/) 需包含自有列块，会检查页脚、行组计数和可用的页校验和。文件内嵌执行信息与外部清单冲突时拒绝。
* 单份结果最多 64 个文件，每个最多 64 MiB，输入合计最多 128 MiB，每个文件最多解码 4,096 个批次。最多 16 列、131,072 行和 524,288 个单元格。解码结果合计须在 64 MiB 以内。现有批量验收和证明预算仍适用。Linux 解码进程限制地址空间和 CPU 用量，仍需信任解码器和原生库，隔离模式不提供通用沙箱。
* **信任边界。** 文件摘要不能证明实际执行过哪条查询。请独立保管可信作业记录、原始导出、生产端清单及其摘要。若生产端伪造作业信息，或在生成清单之前配错文件，导入器不能保证来源正确。若完成计数虚假，也无法据此恢复缺失行。Lean 证书绑定规范化输入，证明或否证它们与冻结清单的结果一致。二进制解码、作业来源、文件摘要核验及导出行号映射均在证明范围外。请保护所有产物，包括可能含敏感数据的源表清单。

## 重现实测

[实测脚本](live.py) 使用真实本地 Iceberg 表、DuckDB `COPY`、PyIceberg 扫描和 Arrow IPC 写入器。业务数据为合成数据。[对照生成器](controls.py)另行注入不完整文件、类型和行值错误。重新建表时标识符和物理摘要可能不同，测试比较逻辑结果并重新构建证书。 本地建表与历史版本实测使用子仓的 `.venv` 和 `.venv/legacy`。

```sh
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
python3 -BS -m integrations.iceberg.export.live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.export.check --root .. --sample "$work/live/sample"
```
