# 按目录表名和指定快照验收查询

[English](CATALOG.md) · [离线入口及查询格式](README.zh-CN.md) · [实测结果](catalog_cases/measurement.json)

当操作方能查询指定表，并能在原始本地路径读取相关文件时，可使用 [catalog.py](catalog.py)。它只查一张表，冻结指定的 Iceberg v2 快照，采集或导入两份读取结果，调用同一套 Lean 验收程序。发布前还会重新核对物理清单和目录指针。

在等值删除和位置删除并用的实测表中，DuckDB 1.5.2 漏掉 6 行。其中两行均为 `["east", 100]`，证明可定位到 `data/b-east.parquet` 的位置 0 和 1。DuckDB 2.0.0 与 Spark 搭配 Iceberg 1.10.2 均返回了应有的 18 行。结论限定于这份查询、文件和版本组合。

## 无服务离线重放

在 LeanFactory 主仓库根目录中，先准备[子仓验证器和 Lean 工具链](README.zh-CN.md#离线运行)。下列离线命令无需 Spark 及独立数据库服务。

```sh
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.check_catalog
python3 -BS -m integrations.iceberg.demo --scenario equality-regression --out "$work/case"
code=0
python3 -BS -m integrations.iceberg.run --root .. --input "$work/case" --out "$work/report" || code=$?
test "$code" -eq 1
cat "$work/report/diffs/returns.json"
```

改用 `--scenario equality` 即可验收 Spark 的正确输出。改用 `--scenario equality-pending` 可重放 PyIceberg 0.12.0 明确不支持等值删除的情形。三组结果共用同一份[物理清单](catalog_cases/snapshot.json)。待补案例仅验证已有的 DuckDB 基线。

## 只读接入自己的表

在可信子仓 `lean-iceberg/.venv` 安装[采集环境](README.zh-CN.md#安装可选的采集工具)。仅涉及 Spark 的比较需要 Java 和 Spark 环境。在主仓库根目录执行以下命令，把表根路径、UUID、查询、快照和目录地址换成独立确认过的值。[查询 JSON](README.zh-CN.md) 内必须指定同一快照。每次输出都要使用新目录。

```sh
work=$(mktemp -d)
table=/warehouse/analytics/orders
uuid=00000000-0000-0000-0000-00000000125d
query=/reviews/orders.json
snapshot=202
python3 -BS -m integrations.iceberg.catalog --root .. \
  --rest https://catalog.example/iceberg --prefix warehouse \
  --namespace analytics --table orders --table-root "$table" --table-uuid "$uuid" \
  --snapshot "$snapshot" --query "$query" --compare spark-upgrade --out "$work/review"
cat "$work/review/catalog.json"
cat "$work/review/report/result.json"
```

也可读取 SQLite 上的 Iceberg SQL 目录。下例采用 DuckDB 基线和 PyIceberg 候选。

```sh
python3 -BS -m integrations.iceberg.catalog --root .. \
  --sqlite /catalog/warehouse.sqlite --catalog-name warehouse \
  --namespace analytics --table orders --table-root "$table" --table-uuid "$uuid" \
  --snapshot "$snapshot" --query "$query" --out "$work/sql"
```

| 模式 | 采集内容 |
|---|---|
| `--compare duckdb-pyiceberg`（默认） | DuckDB 2.0.0 和 PyIceberg 0.12.0 |
| `--compare duckdb-spark` | DuckDB 2.0.0 和 Spark 3.5.8 搭配 Iceberg 1.10.2 行模式 |
| `--compare spark-upgrade` | Spark 3.5.8 在两个独立 JVM 中分别使用 Iceberg 1.9.2 和 1.10.2 行模式 |
| `--compare spark-vectorized` | Spark 搭配 Iceberg 1.10.2 的行模式和向量模式 |
| `--freeze-only` | 仅生成 `snapshot.json` 和 `catalog.json`。退出码 0 表示采集完成，尚无引擎判定及证明。 |
| `--results BASELINE.json CANDIDATE.json` | 导入[外部引擎结果](README.zh-CN.md#接入其他引擎)，重新独立采集后比较。候选可提供待补记录。 |

外部升级验收先执行一次 `--freeze-only`，让两个引擎核对绑定并读取指定快照。然后用相同的目录参数，改传 `--results` 和全新的 `--out`。也可用 `--metadata-sha256 HEX` 指定独立可信的元数据摘要。元数据文件、查询或清单变化时，即使查询结果碰巧相同，原导出也会失效。保留 `input/` 可以离线重放，也可通过 [pack](pack.py) 合并多张表的检查。

验收完成后发布 `catalog.json`、`input/` 和 `report/`。目录回执记录来源类型、绑定、当前快照、物理计数和状态。沿用[标准退出码](README.zh-CN.md#阅读及复核结果)。退出码 1 含 Lean 否证。退出码 3 表示缺少完整候选，保留已通过的基线证明。无效响应、未授权路径、未识别的读取失败或目录指针变化均返回 2，不发布目录。

## 权限和一致性边界

* REST 地址或 SQLite 文件由操作方在命令行明确指定。默认[离线入口](run.py)只收数据，无法通过批次指定目录、SQL、插件、解释器或可执行文件。
* 仅需授权指定表的 [loadTable](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/open-api/rest-catalog-open-api.yaml)。请求为 `GET <base>/v1/[<prefix>/]namespaces/<namespace>/tables/<table>?snapshots=all`。使用单段命名空间和简单 ASCII 标识符。客户端跳过配置发现、重定向、代理、凭据下发和服务器指定的 IO 实现。
* 使用可信 HTTPS 地址。若需 Bearer 认证，通过操作方的密钥管理工具提供环境变量 `LEANFACTORY_ICEBERG_TOKEN` 并添加 `--bearer-env`。启动读取进程前会移除该环境变量。回执和证据均不保存地址、请求头、账户、目录名、原始响应或令牌。明文 HTTP 只允许无认证的 `127.0.0.1`。不执行 OAuth 交换或刷新。
* SQLite 需允许读取含 `iceberg_tables` 的可信数据库。每次查询重开 `mode=ro` 连接，启用只读查询模式，用参数绑定全部标识符。使用[回滚日志模式](https://www.sqlite.org/fileformat2.html#file_format_version_numbers)的数据库。打开 [WAL 数据库](https://www.sqlite.org/wal.html#read_only_databases)可能创建附属文件，因此此入口拒绝 WAL。
* 以只读方式挂载可信表，需能读取相关元数据、清单和 Parquet 文件。只在获准查看物理数据时使用，范围包括已删除行。请将证据作为敏感数据管理。若仅有目录访问权，不可据此绕过行列级权限。
* 目录指针必须指向单独授权根路径下已存在的 `<table-root>/metadata/*.metadata.json`。仅支持无歧义的本地绝对路径、`file:/` 或 `file:///`。不支持软链接、编码路径、自定义 IO 和远程对象。未使用 S3 镜像或云凭据。直接替换 URI 迁移表可能让位置删除失效。采集器会逐字核对删除目标 URI 与活跃数据文件 URI。
* 固定元数据字节及明确指定的保留快照，即使当前表头更新也继续按指定快照读取。在采集前、读取后、证明和物理复核后共查三次目录，原始指针、元数据摘要、当前快照均须一致。仅修改表属性也可能触发失效。此时保留已批准的快照 ID，重新采集。采样检查没有加锁，无法发现两次读取之间发生后又回退的变化，也不覆盖最后一次读取后的更新。采集时需防止原地改写文件或回收快照。
* Lean 核验冻结的物理清单和提交的结果。目录查询、文件解码、外部引擎导出的来源和发布策略执行均在证明范围之外。沿用[子仓定义的有限表范围](README.zh-CN.md#阅读及复核结果)。

## 重现本地目录实测

[实测脚本](catalog_live.py)在临时目录创建两张合成表，注册到 PyIceberg SQL 目录。Jetty 11.0.26 在回环端口运行 Apache Iceberg 1.10.2 的 [RESTCatalogServlet](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/test/java/org/apache/iceberg/rest/RESTCatalogServlet.java) 与 [RESTCatalogAdapter](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/test/java/org/apache/iceberg/rest/RESTCatalogAdapter.java)。Java JDBC 目录只读打开同一 SQLite 数据库。Jetty 过滤器仅允许查询两张表的精确 GET 路由。使用的是 Apache 测试 Servlet 和本地文件，未连接托管目录、S3 账户或外部仓库。

[安装采集工具](README.zh-CN.md#安装可选的采集工具)后，在 Java 17 环境中执行以下命令。安装器会校验[指定版本的 Maven 和 Spark JAR 摘要](rest-jars.json)，实测命令还会在本机复核。

```sh
dir=integrations/iceberg
repo=../lean-iceberg
spark="$dir/.venv/bin/python"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
"$spark" -m pip install -r "$dir/requirements-rest.txt"
"$spark" -B -m integrations.iceberg.rest_runtime
work=$(mktemp -d)
"$spark" -B -m integrations.iceberg.catalog_live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.check --root .. --catalog-cases "$work/live/catalog_cases"
```

[测量记录](catalog_cases/measurement.json)共包含 31 次表查询。目录指向快照 303 时，两种目录入口都从快照 202 返回相同的 9 行。由独立写入进程在第二次查询前提交一次真实表属性变化，又在另一轮验收的最终查询前追加真实数据。两轮均丢弃尚未发布的证据。重新解析指针后，快照 202 仍返回原有结果。测试也检查过期摘要、过期导出、读取期间源文件和数据库不变、两种历史引擎差异及两种无法完成的读取。
