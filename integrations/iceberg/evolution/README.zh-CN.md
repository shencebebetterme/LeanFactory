# 验收 Iceberg 列重命名与旧名称复用

[English](README.md) · [列映射定理](Mapping.lean) · [PyIceberg 建表案例](sample) · [Spark SQL 建表案例](spark-sample) · [常规 Iceberg 验收](../README.zh-CN.md) · [接入外部结果与 JUnit](../COLUMNS.zh-CN.md)

订单团队把 `amount` 重命名为 `net_cents`，随后新增另一列可空的 `amount`。一笔原金额为 1250 的旧订单，在这两列上应返回 `[1250,null]`。按物理列名合并 Parquet 文件却会得到 `[null,1250]`。两种读取方式的整条查询都返回九行，仅比较总数找不到这个错误。

此入口会依据 Parquet 物理字段 ID 验收**固定的本地 Iceberg v2 快照、投影和过滤条件**。它独立于原有固定模式的冻结工具，原工具仍会拒绝此类模式演进。

## 离线复验通过与拒绝两种结论

在 LeanFactory 主仓根目录执行。需要 Python 3.11+、[工作区指定的 Lean 版本](../../../lean-toolchain)和同级可信 [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) 子仓。`--root` 指向包含子仓的目录。验证器在私有临时目录编译 Lean 源码副本，无须安装查询引擎或连接数据库。

```sh
app=integrations.iceberg.evolution
dir=integrations/iceberg/evolution
work=$(mktemp -d)
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --out "$work/readers"
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --verify "$work/readers"

rc=0
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --name-control \
  --out "$work/wrong" || rc=$?
test "$rc" -eq 1
rc=0
python3 -BS -m "$app" replay --root .. --input "$dir/spark-sample" --name-control \
  --out "$work/filter" || rc=$?
test "$rc" -eq 1
python3 -BS -m integrations.iceberg.evolution.check --root ..
```

两个样例都使用正式写入接口。三个 Iceberg 读取器在两个案例中均返回正确的行及其出现次数。另一个对照故意绕过 Iceberg，直接调用 DuckDB 的 `read_parquet(..., union_by_name=true)` 合并相同文件，模拟迁移时按名拼接的错误。

| 写入方式和查询 | 物理行 | PyIceberg 0.12.0 | DuckDB 2.0.0 Iceberg | Spark 3.5.8 + Iceberg 1.10.2 | 按名合并对照 |
|---|---:|---:|---:|---:|---:|
| [PyIceberg SQL 目录](fixture.py)，订单号 ≥ 9007199254740993 | 10 | 9 | 9 | 9 | 9 行，金额错列 |
| [Spark Hadoop 目录](spark_fixture.py)，日期过滤和新列判空 | 8 | 6 | 6 | 6 | 4 行，缺两条记录 |

订单表中的 ID 2 原名 `amount`，现名 `net_cents`。新增的 ID 4 复用了 `amount`，还调整到了重命名列之前。按名合并后，两份 `["east",1250,null]` 全部从结果中消失。第二个样例使用 Spark SQL 执行 DDL，并实际写入日期和 `DECIMAL(20,2)`。新列上的 `amount IS NULL` 条件应保留两条净额为 `"9007199254740993.25"` 的东部结算记录。按名合并会把这个数放入错误的列，导致两条记录都被过滤。参见 [Spark 实测](spark-sample/spark.json)和[对照记录](spark-sample/by-name.json)。

## 采集本地业务表

使用可信、只读的表目录，保留原文件路径。输出目录应位于表目录之外。JVM 临时文件建议放在本地文件系统。按下方方式安装固定版本的依赖，也可复用已有采集环境。

```sh
python3.13 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r ../lean-iceberg/requirements.txt

# 仅此建表示例会向新目录写入本地测试表。
meta=$("$py" -B -m "$app" fixture --out "$work/orders")
query="$work/orders/query.json"
"$py" -B -m "$app" capture --root .. --metadata "$meta" --query "$query" \
  --name-control --out "$work/capture"
"$py" -B -m "$app" replay --root .. --input "$work/capture" \
  --metadata "$meta" --out "$work/verified"
"$py" -B -m "$app" replay --root .. --input "$work/capture" \
  --metadata "$meta" --verify "$work/verified"
```

将本次采集与仓库的 Arrow IPC 或 Parquet 导出一起验收时，可在[外部结果转换](../COLUMNS.zh-CN.md)中使用 `--decoder-python "$py"` 复用这里的环境。

接入业务表时，将 `meta` 指向不可变的 `<table>/metadata/*.metadata.json`，将 `query` 指向查询 JSON。快照 ID 必须来自**该份元数据的当前快照**。下面的示例对应[已归档订单表](sample/snapshot.json)。

```json
{
  "snapshotId": 2659181901123461991,
  "columns": ["region","net_cents","amount"],
  "predicates": [{"column":"order_id","op":"ge","value":9007199254740993}]
}
```

列名使用当前模式的精确大小写。所有条件按 AND 连接，空数组表示不过滤。支持 `eq`、`lt`、`le`、`gt`、`ge`、`isNull` 和 `notNull`。最后两种使用 JSON null。日期使用 ISO 格式，定点数使用保留指定小数位的字符串，整数使用精确 JSON 整数。快照 ID 和金额应避免经过浮点数转换。

采集默认运行 PyIceberg 和 DuckDB，加上 `--spark-python integrations/iceberg/.venv/bin/python` 可同时采集指定版本的 Spark。需要额外的按名合并对照时，采集命令才加 `--name-control`。该对照要求旧名称对应的新旧字段具有相同标量类型，原字段 ID 也应出现在投影或过滤条件中。常规验收支持只查询新增列。此时即便旧文件中**没有任何被选中的物理列**，它的每条物理记录仍然贡献一个空值。采集结果不包含无关列的值。

重新建表会产生新的表 UUID、快照 ID 和文件路径，应在新表上重新采集所有引擎。要对已归档样例执行源文件复核，需要当初采集时的原始文件。

复测第二张表时，先[安装可选的 Spark 工具](../README.zh-CN.md)，随后执行以下命令。

```sh
spark=integrations/iceberg/.venv/bin/python
meta=$("$spark" -B -m "$app" spark-fixture --out "$work/settlements")
"$py" -B -m "$app" capture --root .. --metadata "$meta" \
  --query "$work/settlements/query.json" --spark-python "$spark" --name-control \
  --out "$work/settlement-capture"
"$py" -B -m "$app" replay --root .. --metadata "$meta" \
  --input "$work/settlement-capture" --out "$work/settlement-proof"
"$py" -B -m integrations.iceberg.evolution.check --root .. --live --spark-python "$spark"
```

## 验收结论和证据

`capture` 成功表示观测已记录。`replay` 会向新目录写入 `result.json` 和 `acceptance.lean`。`--verify` 会重新生成证明并比对证书与报告。复验时使用首次运行时的 `--name-control` 和 `--metadata` 模式。验证器只执行自己生成的源码。指定 `--metadata` 后，验收前后都会重新扫描原表，并比对完整列映射和所有文件指纹。

| 复验退出码 | 含义 |
|---:|---|
| 0 | 全部提交的 Iceberg 读取器通过。还需核对 `verified=true`、`accepted=true` 及 `checked` 列表恰好覆盖预期引擎。 |
| 1 | 差异已获证明。查看每个引擎的 `witness` 和 `evolution.nameReuse`。故意设置的错误对照也会返回 1。 |
| 2 | 输入不合法、不支持、已过期或不完整，引擎或证明过程出错。应阻止验收。 |
| 3 | 按名对照与正确查询在本次条件下恰好一致。这个对照不能揭示差异，不给出上线许可。 |

- `capture.json` 绑定各输入文件字节和读取器标签。`layout.json` 包含历史模式、提交顺序、各文件实际的物理字段 ID 顺序和选中的原始值。`snapshot.json` 保存规范化清单、原始文件指纹与查询。每份引擎观测沿用 `iceberg-result-v1`。
- [独立扫描](source.py)逐条读取当前快照的 Avro 清单列表和所有有效条目。根据文件序列号查找写入时的模式，核对物理 Parquet 字段 ID、名称和类型。对于表中允许为空的字段，个别文件可以采用更严格的必填约束。扫描读取所有行组，不做数据裁剪。[Iceberg 投影规则](https://iceberg.apache.org/spec/#column-projection)按字段 ID 取值。本入口仅对旧文件写入后新增的可选字段补空值。
- [Lean](Mapping.lean)区分字段缺失和已存储的空值。`present` 证明数值跟随稳定 ID。`no_source_iff` 和 `missing_optional` 证明何时可以补空值。`reused_name` 在显式的唯一性和新旧字段条件下证明两种映射会交换非空值与空值。证书证明所有按 ID 对齐的行恰好构成原多重集检查器的输入。`exact` 核对出现次数，`origin0` 把结果元组追溯到过滤前的原始行。被拒绝的按名对照还会证明整份实测输出确实符合按名投影，且该投影改变了答案。
- 证据只针对有限输入。元数据和 Avro 解码、Parquet 字段提取、标量编码、引擎执行、源文件稳定性及可信代码仓库都在 Lean 模型之外。摘要能检测变更和跨次混用，无法认证远端生产者。归档和证书应按客户数据保护。列名复用示例指向一条过滤前的物理记录，可能不满足查询条件。是否实际影响查询结论由投影结果的出现次数另行证明。

## 适用范围

仅限可信的本地 Iceberg v2 表，当前快照和当前模式须一致。要求保留完整且仅追加的单一提交历史，使用无分区方案、v2 数据清单和未加密 Parquet。每个文件必须拥有写入时模式中的完整顶层字段 ID。支持重命名、调整字段顺序和使用全新递增 ID 添加可选列。拒绝删除、重写、类型提升、删除字段、默认值、嵌套类型、分区演进、分支历史、大小写歧义、自定义文件 IO、符号链接及远程路径。路径须位于表根目录下，使用普通本地绝对路径、`file:/` 或 `file:///`，不能包含通配符或百分号编码。原有冻结器保持不变。

最多 16 个使用简单 ASCII 标识符的顶层字段、128 个模式、512 个快照、128 份清单、128 个文件、16,384 条物理行和 65,536 个选中输入单元格。支持 int、long、boolean、string、date 以及精度最高 38 的 decimal。每个内核命令超时为 900 秒。即使在上述输入上限内，复杂案例仍可能先耗尽资源。
