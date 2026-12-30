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
3. 设置前文的 `w`、`root`，将 `py` 指向可信的 PyArrow 27.0.0 解释器，例如演进采集时的 `$work/venv/bin/python`。下例显式指定解码器。省略 `--decoder-python` 时，默认使用 `$root/lean-iceberg/.venv/bin/python`。保留原始文件和 `normalized/import.json`。

```sh
python3 -BS -m integrations.iceberg.export convert --root "$root" --decoder-python "$py" \
  --snapshot "$capture/snapshot.json" --source "$exported" --source-sha256 "$export_pin" \
  --out "$w/normalized"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$capture" \
  --expect-capture "$capture_pin" --candidate "$w/normalized/result.json" --out "$w/release"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --out "$w/review"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --verify "$w/review"
```

## 先审批，再补交候选结果

以下例子使用[已采集的 Flink 结果](flink/sample/evolution)。`--waiting` 先登记引擎和版本。将案例放入 `inputs/iceberg/`，使其与 `plan.json` 中的案例 ID 一致。[`intent` 和 `seal`](../ACCEPTANCE.zh-CN.md) 都接收计划文件。`intent` 固定案例内的 `evolution.json`，包括快照、查询、物理布局摘要、读取器和对照模式。`seal` 固定全部输入。样例在本地计算摘要，正式验收请从独立审批渠道获得可信的采集、审批和最终计划摘要。

```sh
set -eu
root=..
w=$(mktemp -d)
example=integrations/iceberg/flink/sample/evolution
capture="$example/capture"
capture_pin=$(sha256sum "$capture/capture.json" | cut -d' ' -f1)
mkdir "$w/inputs"
printf '%s\n' '{"schema":1,"cases":[{"id":"iceberg","direction":"iceberg"}]}' > "$w/plan.json"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$capture" \
  --expect-capture "$capture_pin" --waiting flink-iceberg-bounded 1.20.6+1.10.2 \
  --out "$w/inputs/iceberg"
python3 -BS -m factory.acceptance intent "$w/plan.json" --out "$w/intent.json"
owner=$(sha256sum "$w/intent.json" | cut -d' ' -f1)
rc=0
python3 -BS -m factory.acceptance batch "$w/plan.json" --root "$root" \
  --expect-intent "$owner" --out "$w/pending" || rc=$?
test "$rc" -eq 3

cp "$example/flink.json" "$w/inputs/iceberg/external.json"
python3 -BS -m factory.acceptance intent "$w/plan.json" --out "$w/after.json"
cmp "$w/intent.json" "$w/after.json"
python3 -BS -m factory.acceptance seal "$w/plan.json" --out "$w/sealed.json"
plan_pin=$(sha256sum "$w/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$w/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$plan_pin" --out "$w/review"
```

首次验收返回 3，保留基线证明，等待候选结果。将归一化的 `iceberg-result-v1` 放入 `external.json` 后，`cmp` 应确认原审批未变，最终验收返回 0。变更批准的引擎或对照模式会改变审批摘要，重新封存仍需通过原 `--expect-intent` 检查。提交的版本或快照不符也会阻断验收。

打开 `report.html` 查看引擎名、字段变化、行数、异常行与文件位置。`cases/iceberg/proofs/Columns.lean` 包含 `bound`、`absentMeansOptional`、各读取器的 `readerN` 及通过项的 `originN`。`cases/iceberg/result.json` 的 `details.fieldReaders` 给出从 0 开始的序号。外部结果同样进入物理来源证明。`cases/iceberg/diffs/` 给出各候选相对 PyIceberg 的完整差异。即使两边读错同一批行，参考证明仍会拒绝。

适用范围继承[演进采集限制](evolution/README.zh-CN.md)。它要求本地、无分区、仅追加的 v2 表，暂不接收删除和字段类型提升。带位置删除或等值删除的表走[常规升级流程](README.zh-CN.md)。数据、采集者和元数据的真实性由部署方保证。按名对照通过且没有差异时返回 3，提示更换测试样本。复验负例和大额定点小数可运行 `python3 -BS -m integrations.iceberg.check_columns --root ..`。
