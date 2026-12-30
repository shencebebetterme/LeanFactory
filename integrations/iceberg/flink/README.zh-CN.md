# 用 Apache Flink 复核一个 Iceberg 快照

[English](README.md) · [升级验收协议](../README.zh-CN.md) · [按字段 ID 验收](../COLUMNS.zh-CN.md)

在本机用 **Flink 1.20.6 和 Iceberg 1.10.2** 执行有界批读取。输出为 `iceberg-result-v1`，引擎名为 `flink-iceberg-bounded`，可用作升级前基线或候选结果。在 LeanFactory 根目录执行命令。需要 Python 3.11 以上、Lean 4.35.0 和同级的可信 [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) 仓库。

## 离线复核

```sh
app=integrations.iceberg.flink
dir=integrations/iceberg/flink
work=$(mktemp -d)
python3 -EBS -m "$app.check" --root ..
python3 -EBS -m integrations.iceberg.pack --out "$work/batch" --case ledger \
  "$dir/sample/ledger/snapshot.json" "$dir/sample/ledger/flink.json" "$dir/sample/ledger/duckdb.json"
python3 -EBS -m integrations.iceberg.run --root .. --input "$work/batch" --out "$work/review"
```

离线脚本用 Lean 重新验证[实测记录](sample/)，无需 JVM。每个例子使用本地测试表，行数包含重复值。

| 快照与场景 | Flink | 其他读数 |
|---|---:|---|
| [订单](sample/orders)，当前快照为 303，读取历史快照 202，48 个物理行，跨文件位置删除 | 9 | DuckDB 2.0.0 也为 9。PyIceberg 0.10.0 返回 10 行，`["tea",5,true]` 应有 3 份，实有 4 份。 |
| [账本](sample/ledger)，快照 303，27 个物理行，位置删除、带空值的多列等值删除及文件重写 | 18 | DuckDB 2.0.0 也为 18。DuckDB 1.5.2 只返回 12 行，两份 `["east",100]` 均丢失。 |
| [改名后复用旧列名](sample/evolution)，三次追加提交 | 9 | PyIceberg 0.12.0 和 DuckDB 2.0.0 均一致。故意按名称合并 Parquet 的对照也有 9 行，内容有误。 |

前两例可改用 `legacy.json` 作为候选，查看反证。证书能指出符合条件的已删除或幸存物理位置。遇到重复投影，仅凭一份多出的读数无法唯一确定它来自哪条记录。

## 四组对照都通过，为什么仍然待补

[实测归档](sample/mixed/)使用同一份物理清单、快照 303 和相同的筛选与投影。27 行物理数据经位置删除、分区等值删除及全局等值删除后再筛选。DuckDB 2.0.0、Spark 3.5.8 加载 Iceberg 1.9.2 和 1.10.2 且分别关闭、开启向量化选项，五次都返回 17 行，包含重复次数的结果摘要以 `83225e4e3d699b02` 开头。这里记录的是请求的向量化选项，实际每个文件的内部执行方式不在证明范围内。

Flink 作业在分配切分时失败。[flink.json](sample/mixed/flink.json) 仅记录缺少结果。下面的计划包括四项 Spark 对比和一项必须执行的 Flink 对比。全部都用 DuckDB 作基线。Lean 会逐份核对参考行及每个已完成的读取结果。四项一致仍然返回 3，不产生可登记的快照。

```sh
python3 -EBS -m factory.acceptance init --only iceberg --scenario waiting --out "$work/mixed"
rc=0
python3 -EBS -m factory.acceptance batch "$work/mixed/plan.json" --root .. --out "$work/decision-mixed" || rc=$?
test "$rc" = 3
```

保留 `inputs/iceberg/batch.json` 对应的独立审批。重新采集同一查询后，只在新建的工作副本内用真实的 `flink-mixed/candidate.json` 取代 `flink-mixed/pending.json`，保留原始报告。按[验收流程](../../ACCEPTANCE.zh-CN.md)核对原意图摘要，重新封存并复验。直接改用 Spark 文件会被发现。删掉必测项或修改引擎版本会改变审批摘要。更换快照、重写表或升级连接器时要另行审批。演练用的表和 `ledger` 是两次独立建表，共用了合成 UUID。应分开验证，避免把两个不同的物理清单当成同一张生产表。

## 读取自有表

使用可信 Java 17。实测环境为 Linux 上的 Temurin 17.0.9+9。首次显式安装 JVM 依赖后，测量全程使用本地缓存。缓存、临时目录和新输出文件均放在表目录之外。

```sh
python3.13 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r ../lean-iceberg/requirements.txt
java="$JAVA_HOME/bin/java"
cache="$work/jars"
python3 -EBS -m "$app.runtime" --cache "$cache" --install
python3 -EBS -m "$app.runtime" --cache "$cache"

# 读取已有表时，将以下两行替换成原始元数据文件和查询文件的路径
meta=$("$py" -B ../lean-iceberg/scripts/upgrade_fixture.py "$work/demo" --rows-per-file 16)
query="$work/demo/query.json"

"$py" -B ../lean-iceberg/scripts/upgrade.py --metadata "$meta" --query "$query" \
  --duckdb-only --out "$work/frozen"
"$py" -EB -m "$app" --root .. --java "$java" --cache "$cache" --metadata "$meta" \
  --snapshot "$work/frozen/snapshot.json" --out "$work/flink.json"
python3 -EBS -m integrations.iceberg.pack --out "$work/live" --case upgrade \
  "$work/frozen/snapshot.json" "$work/frozen/duckdb.json" "$work/flink.json"
python3 -EBS -m integrations.iceberg.run --root .. --input "$work/live" --out "$work/decision"
```

查询文件只需[订单样例](sample/orders/snapshot.json)中的 `query` 对象，包括精确正整数 `snapshotId`、有序输出列 `columns` 和按逻辑与连接的 `predicates`。已有另一引擎的结果时可用 `--freeze-only` 代替 `--duckdb-only`。若使用[模式演进采集](../evolution/README.zh-CN.md)，在 Flink 命令中加 `--evolution` 并提供该次采集的 `snapshot.json`。下面的命令将同一次归档的读取结果送入列映射验收器。

```sh
ev="$dir/sample/evolution"
python3 -EBS -m integrations.iceberg.columns --root .. --capture "$ev/capture" \
  --candidate "$ev/flink.json" --out "$work/columns"
python3 -EBS -m integrations.iceberg.columns --root .. --input "$work/columns" --out "$work/checked"
```

## 读数与边界

* [驱动程序](driver.py)先重扫物理文件并核对完整清单。[Java 作业](BoundedRead.java)仅拿到表标识、字段定义和查询参数。在 [FLIP-27 数据源](https://iceberg.apache.org/docs/1.10.2/flink-queries/) 中指定元数据文件与快照 ID，检查有界性，并行度为 1。连接器执行删除与过滤，输出保留列序、空值、Unicode、精确整数、日期和定点数。
* 作业成功结束后，驱动核对作业 ID、运行时版本、请求摘要、临时结果摘要和累计输出行数，再复核源文件、快照及依赖。导出命令退出码 0 表示取得完整结果，2 表示未发布新结果。后续 Lean 验收的退出码分别为 0 通过、1 反证、2 输入或检查异常、3 待验。
* **实测限制**。分区表的数据文件采用分区规范 0，全局等值删除采用另一套无分区规范 1 时，Flink 分配读取任务报 `Invalid partition spec id from content file`。DuckDB 基线通过 17 行核验。可用 `pack --waiting ID SNAPSHOT BASELINE flink-iceberg-bounded 1.20.6+1.10.2` 登记待验。所有文件共用无分区规范的变体通过了 14 行核验。
* 使用原路径下不可变的本地 Iceberg v2 Parquet 表，遵循[现有采集范围](../README.zh-CN.md)。标准上限含 65,536 个物理行、16 个选中字段和 8,192 条删除记录。演进模式仅支持其限定的追加写场景。此入口不访问远程目录服务，不支持远程文件、自定义 I/O、按名称回退或流式读取。使用可信环境和只读挂载，注意结果中含业务值。[监听设置](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/deployment/config/)仅绑定 IPv4 本机回环地址。Lean 的结论以解码和采集可信为前提，验证此次投影及其重复次数。作业回执用于本机一致性检查，不提供远程证明。

## 重跑实测与审计依赖

```sh
"$py" -EB -m "$app.live" --root .. --java "$java" --cache "$cache" --trace --dbgen
```

可选的 `--spark` 指定[已安装 Spark 和两个连接器的解释器](../README.zh-CN.md)。生成新的混合分区表并用 Flink 实际触发上述错误后，再用四个独立 JVM 读取同一份快照，重新比较五个作业。`--out` 将测试表、原始导出、跟踪和证明保留在新目录。中途停止时也会留下调试文件，只在命令完成后读取 `required-proof/result.json`。

```sh
TMPDIR=/tmp "$py" -EB -m "$app.live" --root .. --java "$java" --cache "$cache" \
  --trace --dbgen --spark integrations/iceberg/.venv/bin/python --out "$work/readers"
```

可选项 `--trace` 用 Linux `strace` 检查绑定和连接地址。`--dbgen` 用 DuckDB 生成明细，经 PyIceberg 两次真实提交，日期和定点数过滤从 6,005 行中选出 882 行，含 322 种不同投影。另加 `--legacy 旧版解释器路径` 可用[独立环境](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/requirements-legacy.txt)复现两个历史差异。重新生成的临时路径及元数据摘要会变化。

[依赖清单](runtime.py)锁定 [Flink 官方组件包](https://pypi.org/project/apache-flink-libraries/1.20.6/)地址、归档 SHA-256 和逐个 jar 的 SHA-256。已核对 [Apache 二进制发行包](https://archive.apache.org/dist/flink/flink-1.20.6/)的官方 SHA-512，并确认选取的七个 jar 字节一致。另四个 jar 来自 Maven Central，分别为 [Iceberg](https://repo.maven.apache.org/maven2/org/apache/iceberg/iceberg-flink-runtime-1.20/1.10.2/)、Hadoop 3.4.2 的两个客户端组件和 Eclipse ECJ 3.39.0。ECJ 在私有临时目录编译固定源码，关闭注解处理。仓库不包含这些依赖或编译产物。
