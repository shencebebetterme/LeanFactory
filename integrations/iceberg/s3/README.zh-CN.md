# 验收以 `s3://` 存储的 Iceberg 快照

[English](README.md) · [离线验收约定](../README.zh-CN.md) · [实测结果](sample/measurement.json) · [对象回执](sample/storage.json)

本入口接收经独立批准的表前缀、元数据对象、表 UUID、快照 ID 和[结构化查询](../README.zh-CN.md)，读取原始 S3 对象并生成 Lean 可离线核验的批次。请从目录或变更记录取得确切的元数据对象键，程序不会自行查找最新版本。

**本地实测中，当前快照为 303，指定读取快照 202。** DuckDB 2.0.0 和 PyIceberg 0.12.0 均返回 9 行。PyIceberg 0.10.0 返回 10 行，其中 `["tea", 5, true]` 多出第 4 份。Lean 证书定位到 `data/region=west/orders-2.parquet` 的位置 2，有一条投影相同的位置删除记录。两种当前引擎均请求了删除文件，旧版 PyIceberg 在这次查询中没有为该对象发起 GET。结论仅覆盖这组版本和查询。实测使用隔离的本地 Moto S3 模拟服务，未连接云账户。

## 无需对象存储或引擎的离线重放

在 LeanFactory 主仓库根目录执行。需 Python 3.11 以上版本、可信的子仓验证器和对应 [Lean 工具链](../README.zh-CN.md#离线运行)。离线检查只用 Python 标准库和 Lean，同时重放通过与否证案例。

```sh
dir=integrations/iceberg/s3
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.s3.check --root ..
python3 -BS -m integrations.iceberg.run --root .. --input "$dir/sample/input" --out "$work/pass"
table="$dir/sample/input/table"
python3 -BS -m integrations.iceberg.pack --out "$work/legacy" \
  --case orders "$table/snapshot.json" "$table/candidate.json" "$dir/sample/legacy.json"
code=0
python3 -BS -m integrations.iceberg.run --root .. --input "$work/legacy" --out "$work/fail" || code=$?
test "$code" -eq 1
cat "$work/fail/diffs/orders.json"
```

## 读取已获授权的表

采集环境使用 Botocore 签名，使用 Fastavro 和 Arrow 独立解码物理文件。要运行原生引擎比较，请同时安装子仓读取环境。仅使用 `--freeze-only` 或 `--results` 时仍需子仓源码，可省略子仓读取环境。

```sh
dir=integrations/iceberg/s3
repo=../lean-iceberg
python3 -m venv integrations/iceberg/.venv/s3
s3python=integrations/iceberg/.venv/s3/bin/python
"$s3python" -m pip install -r "$dir/requirements.txt"
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
```

使用可信的 HTTPS 路径式 S3 端点和固定区域。仅授予批准前缀下的对象读取权，且需获准查看已删除行中的数据。通过密钥管理工具提供 `LEANFACTORY_S3_ACCESS_KEY_ID`、`LEANFACTORY_S3_SECRET_ACCESS_KEY`，临时凭据另需 `LEANFACTORY_S3_SESSION_TOKEN`。入口会在启动引擎前移除这三个环境变量。生产采集不会查找 AWS 配置文件、实例元数据或凭据下发服务。端点、可信工作区和工具环境均由操作方指定，请与外部输入数据分开管理。

替换下面的示例位置、ID 和查询文件。查询中的 `snapshotId` 必须与 `--snapshot` 相同。

```sh
work=$(mktemp -d)
prefix=s3://evidence-lake/analytics/orders
metadata="$prefix/metadata/v1.metadata.json"
"$s3python" -B -m integrations.iceberg.s3 --root .. \
  --endpoint https://storage.example --region us-east-1 \
  --table-root "$prefix" --metadata "$metadata" \
  --table-uuid 00000000-0000-0000-0000-000000004665 --snapshot 202 \
  --query /reviews/orders.json --require-versioned --out "$work/review"
cat "$work/review/storage.json"
cat "$work/review/report/result.json"
```

* 默认的 `--compare duckdb-pyiceberg` 运行 DuckDB 2.0.0 和 PyIceberg 0.12.0。`--compare pyiceberg-legacy` 和 `--compare duckdb-legacy` 分别比较各自的当前版与历史版。后两项需安装下方的历史环境。
* 若使用自己的集群，先添加 `--freeze-only` 生成 `snapshot.json` 和 `storage.json`。此模式退出码 0 仅表示已采集对象，尚无引擎判定。让两个引擎核对绑定并按[结果格式](../README.zh-CN.md#接入其他引擎)导出。然后移除 `--freeze-only`，添加 `--results BASELINE.json CANDIDATE.json`，用首次可信回执中的 `objectsSHA256` 传入 `--objects-sha256 HEX`，另选全新 `--out`。可选的 `--metadata-sha256 HEX` 还能固定原始元数据字节。
* 完成验收后输出 `input/`、`report/` 和 `storage.json`。沿用[标准退出码](../README.zh-CN.md#阅读及复核结果)。通过为 0，否证为 1，基线已验证且候选无法完成为 3。读取失败、对象身份变化或绑定错误时返回 2，不发布目录。可把 `input/` 直接交给离线入口，也可用 [pack](../pack.py) 合并多张表的检查。

## 检查范围

1. 仅允许批准的 `s3://bucket/prefix` 及其下级对象。严格匹配桶名和前缀。对象键的每段仅允许 ASCII 字母、数字、点、下划线、连字符和等号。拒绝空段、单独的点或双点、编码路径、用户信息、查询串及片段。元数据键须位于 `metadata/*.metadata.json`，表 UUID 及根路径必须一致。采集器不跟随重定向，不探测端点，不列举对象，也不执行写入。
2. [存储适配器](store.py)先检查 [HEAD](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html) 结果，再用 `If-Match` 发起完整[条件 GET](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)。核对 ETag、大小、修改时间及版本 ID，同时独立计算原始字节的 SHA-256。传入 `--require-versioned` 可拒绝缺失或为 null 的版本 ID。未开启版本管理时，若一次替换保留所有观测值，则可能无法区分。
3. 通过子仓冻结器的独立实例，将已批准的 S3 URI 映射到临时目录中的原始字节。元数据、Avro 清单、Parquet 数据和位置删除目标保留原始 S3 URI，采集器不改写路径。即使读取引擎跳过某个分区，也会独立解码其中的活跃文件。删除目标必须与活跃数据文件 URI 完全匹配。
4. DuckDB HTTPFS 和 PyIceberg Arrow 的原生 S3 客户端通过临时[回环转发器](relay.py)读取原始 URI。它使用一次性会话令牌和精确的对象白名单，生产凭据不会交给引擎。每个引擎 GET 都会触发一次新签名的上游 GET。即使只请求字节区间，也要先用冻结摘要核对整个对象，再返回相应片段。不会向引擎提供冻结器的本地副本。每个引擎最多请求 4,096 次，上游正文总量最多 1 GiB。
5. Lean 完成核验后，重新读取全部对象，包括被引擎跳过的文件。回执中保留相对路径、内容摘要、对象身份摘要及引擎实际请求的对象集合。`objectsSHA256` 对按路径排序的对象记录数组做规范化 JSON 摘要，可区分内容相同的不同版本。此流程没有跨对象事务或锁，不能保证发现两次读取之间发生后又回退的变化，也不覆盖最终读取以后的更新。
6. 沿用[有限 Iceberg 表范围](../README.zh-CN.md#阅读及复核结果)。元数据最多 16 MiB，每个对象最多 64 MiB，合计最多 256 MiB、1,536 个对象。请准备私有临时空间存放原始字节。证据含物理数据和已删除值，需按敏感数据管理。适配器回执不保存连接配置、原始版本 ID 和认证头。Lean 验证查询结果与冻结物理清单的关系，不认证 S3 服务、采集来源或未运行的查询。

## 通过本地 S3 API 重现实测

安装上述工具后，在主仓库根目录执行。[实测脚本](live.py)用合成凭据在临时回环 HTTP 端口启动 Moto 5.1.14。`--loopback-fixture` 仅接受这种本地端点，并拒绝生产凭据。创建或更改对象的操作仅由独立的测试写入端执行。实测环境为 Linux 和 CPython 3.13.2。

```sh
"$s3python" -m pip install -r "$dir/requirements-live.txt"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
work=$(mktemp -d)
"$s3python" -B -m integrations.iceberg.s3.live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.s3.check --root .. --sample "$work/live/sample"
```

[PyIceberg 与 Arrow](fixture.py) 按 S3 URI 直接写入源对象。两个当前引擎还各自**直接连接 Moto** 运行一遍，绕过转发器。用 `--results` 导入后，得到与转发采集完全相同的证书和判定。快照 101 返回完整空集。快照 202 读取 10 个对象，包含 48 条物理数据行。

故障注入包括重定向、引用其他桶的实际清单、失效的位置删除目标，以及引擎读取和最终复核阶段被修改的 HTTP 正文。独立写入端还在最后一次 HEAD 前上传了内容和 ETag 均相同的新版本，旧采集和旧对象集摘要均被拒绝。暂停版本管理并写入空版本对象后，严格模式同样拒绝。测试未验证真实云厂商的 IAM、TLS 或一致性承诺。
