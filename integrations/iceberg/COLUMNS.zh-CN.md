# 用字段 ID 验收外部引擎发布

[English](COLUMNS.md) · [采集模式演进](evolution/README.zh-CN.md) · [Arrow IPC 与 Parquet 导入](export/README.zh-CN.md) · [审批与 JUnit](../ACCEPTANCE.zh-CN.md) · [Flink 有界读取](flink/README.zh-CN.md)

在同一快照上检验物理字段 ID、逻辑列、查询结果及每行的出现次数。可以同时纳入 PyIceberg、DuckDB、Spark 和一个外部仓库版本。用按列名读取 Parquet 的对照来判断样本是否真的能暴露列重命名错误。正式放行时去掉该对照。

## 试跑

从 LeanFactory 根目录执行。`root` 指向包含锁定版 `lean-iceberg` 的工作区。复验样例无需安装读取器。

```sh
set -eu
root=..
w=$(mktemp -d)
data=integrations/iceberg/evolution/sample
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$data" --out "$w/good"
python3 -BS -m factory.acceptance iceberg "$w/good" --root "$root" --out "$w/pass"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$data" \
  --name-control --out "$w/control"
rc=0
python3 -BS -m factory.acceptance iceberg "$w/control" --root "$root" --out "$w/stop" || rc=$?
test "$rc" -eq 1
cat "$w/stop/cases/iceberg/diffs/by-name.json"
```

[订单表](evolution/sample)把旧 `amount`（ID 2）改名为 `net_cents` 后，又引入 `amount`（ID 4）。普通读取与按名字拼接 Parquet 都返回 9 行，后者漏掉两份 `["east",1250,null]`，又多出两份 `["east",null,1250]`。把 `data` 换成 `integrations/iceberg/evolution/spark-sample` 可复验 [Spark SQL 建表案例](evolution/spark-sample)，按列名拼表并过滤时只返回 4 行，正确答案有 6 行。

## 接入自有表和自有查询引擎

1. 从[实表采集流程](evolution/README.zh-CN.md)获得 `capture` 目录。使用固定版本的元数据、当前快照、单层字段和支持的投影与比较条件。外部查询也必须显式使用相同的表 UUID、快照和查询，独立记录执行信息。保留并审核 `capture.json` 的 SHA-256（`capture_pin`）。
2. 在可使用 PyArrow 的采集环境按[结果导入约定](export/README.zh-CN.md)提供引擎导出 `exported` 及其独立摘要 `export_pin`。外部引擎如已输出 `iceberg-result-v1` JSON，可直接使用 `--candidate`。不得给不明来源的数据补填目标快照 ID。
3. 在已有 `w` 与 `root` 的 shell 中运行下列命令，`py` 指向具备 PyArrow 的解释器。保存原始导出及 `normalized/import.json`，普通归一化结果不会保留完整二进制分片。

```sh
"$py" -B -m integrations.iceberg.export convert --root "$root" \
  --snapshot "$capture/snapshot.json" --source "$exported" --source-sha256 "$export_pin" \
  --out "$w/normalized"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$capture" \
  --expect-capture "$capture_pin" --candidate "$w/normalized/result.json" --out "$w/release"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --out "$w/review"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --verify "$w/review"
```

提前审批时用 `--waiting ENGINE VERSION` 替代 `--candidate FILE`。用 [`intent`](../ACCEPTANCE.zh-CN.md) 固定 `evolution.json`，其中包括表与查询绑定、物理布局摘要、各引擎版本和对照模式。将候选结果作为 `external.json` 补入，或重新打包并比对审批文件，再用 `seal` 固定整份输入。错误的引擎版本或快照会阻断复核。使用 `--waiting` 且其他项均通过时返回 3，不输出可登记的快照。

打开 `report.html` 查看引擎名、字段变化、行数、异常行与文件位置。`cases/iceberg/proofs/Columns.lean` 包含 `bound`、`absentMeansOptional`、各读取器的 `readerN` 及通过项的 `originN`。`result.json` 的 `details.fieldReaders` 给出从 0 开始的序号。外部结果同样进入物理来源证明。`diffs/` 给出各候选相对 PyIceberg 的完整差异。即使两边读错同一批行，参考证明仍会拒绝。

适用范围继承[演进采集限制](evolution/README.zh-CN.md)。它要求本地、无分区、仅追加的 v2 表，暂不接收删除和字段类型提升。带位置删除或等值删除的表走[常规升级流程](README.zh-CN.md)。数据、采集者和元数据的真实性由部署方保证。按名对照通过且没有差异时返回 3，提示更换测试样本。复验负例和大额定点小数可运行 `python3 -BS -m integrations.iceberg.check_columns --root ..`。
