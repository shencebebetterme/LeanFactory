# 用 PostgreSQL 商户账本核对 CCTP 入账

[English](README.md) · [六张表或视图的字段](schema.sql) · [只读快照](source.py) · [联合证明](../credit/README.zh-CN.md)

两笔各一枚代币的订单，即使入账人互换，每单余额和总额仍可能完全正确。导出器分别读取独立的订单登记、桥侧入账记录和商户实际提交的账本，保留这种错配供联合验证器定位。它不会根据 RPC 事件生成应记流水。

## 本地演练

在 LeanFactory 根目录用普通用户运行。准备 Python 3.11 或更新版本、Psycopg 3、本地 PostgreSQL 服务端程序、Lean，以及[联合核验指南](../credit/README.zh-CN.md)中的两个相邻子仓。实测环境为 Linux x86-64、Python 3.13、PostgreSQL 16.16 和 Psycopg 3.3.11。只有访问 PostgreSQL 需要 Python 驱动。请选择不存在的输出目录。

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
pgpy="$work/env/bin/python"
"$pgpy" -m pip install -r integrations/postgres/requirements.txt
pgbin=$(pg_config --bindir)
test -x "$pgbin/initdb" && test -x "$pgbin/pg_ctl"
"$pgpy" -B -m integrations.postgres.check --pg-bin "$pgbin" --root .. --out "$work/demo"
```

如果不方便安装系统服务，可以按相邻仓库 [lean-cdc 的构建说明](https://github.com/shencebebetterme/lean-cdc#recapture-on-postgresql)编译到本地环境，再设置 `pgbin=../lean-cdc/.venv/pg/bin`。Unix 套接字路径有长度限制，请为 `TMPDIR` 选择简短的路径，例如 `/tmp`。

[演练程序](check.py)在临时目录启动 PostgreSQL，关闭 TCP 监听，仅开放私有 Unix 套接字。它先清除继承的连接设置，导出账号仅获准查询六张表或视图。只有测试写入账号执行[演练数据](demo.sql)和故意出错的 SQL。数据库停止后再运行联合 Lean 核验。合约观测来自本地 Ganache 的 [Hook 样例](../credit/sample)和 [FiatToken 与 Iris 样例](../credit/sample-iris)。全程不连接外部数据库或真实 RPC，无需私钥或真实资金。

| `demo/` 下的目录 | 预期联合判定 | 核对重点 |
|---|---|---|
| `normal`、`plain` | accepted | 两套组包均与独立样例逐字节一致。普通转账还要通过 Iris 核验。 |
| `wrong` | refuted | [按金额排序分配](wrong.sql)导致两笔入账串单。只有商户流水发生变化。 |
| `reassigned` | refuted | 再把登记地址对调，桥侧和商户各自都通过，联合订单核验失败。 |
| `wrong-bridge` | refuted | 桥侧保存的区块内全局日志序号错误。 |
| `waiting` | pending | 要求五次确认，尚无可入账事件。 |
| `rollback` | pending | [第二次提交](rollback.sql)撤回两笔铸币，累计净入账归零。 |
| `restored` | accepted | [第三次提交](restore.sql)恢复原事件，连续三次变动为 +2、−2、+2 枚。 |

在 `demo/reviews/案例名/` 下查看 `result.json` 和 `CreditRelease.lean`。并发测试会等到 PostgreSQL 报告读事务在最后一张余额表上等待锁，再提交重组冲正并释放锁。`demo/concurrent` 必须与 `demo/normal` 完全一致。新导出能读到两次提交，使用旧区块头时会被拒绝。演练还覆盖漏行、空值、重复键、错链、金额边界和错误脱敏。

## 接入商户数据库

由数据库管理员用可信视图或表映射 [schema.sql](schema.sql) 的列。保留独立于交易数据的订单登记表。导出角色只需对应 schema 的 USAGE 和六个对象的 SELECT 权限。导出命令不会执行演练 SQL。使用 [libpq 连接服务文件](https://www.postgresql.org/docs/16/libpq-pgservice.html)，必要时另用权限为 0600 的 [Unix 口令文件](https://www.postgresql.org/docs/16/libpq-pgpass.html)。下例为本机套接字服务配置。

```ini
[merchant_review]
host=/run/postgresql
port=5432
dbname=merchant
user=ledger_reader
```

连接配置留在证据目录之外。通过 `LF_PG_SERVICE` 指定服务名，命令行不接受连接串或 SQL 片段。批次标识请用不含敏感信息的 ASCII 文本，最多 96 个字母、数字、下划线、点或短横线，首字符限字母、数字或下划线。

```sh
export PGSERVICEFILE=/private/path/pg_service.conf
export LF_PG_SERVICE=merchant_review
"$pgpy" -B -m integrations.postgres --batch batch_42 --out "$work/sql"
```

该命令导出 `bridge/journal.json`、`merchant/policy.json`、`merchant/journal.csv` 和 `merchant/balances.csv`。所有数据来自同一个 [REPEATABLE READ READ ONLY 事务](https://www.postgresql.org/docs/16/sql-set-transaction.html)。程序先在服务端确认两个设置，再依次执行六次有限行数的参数化查询，最后回滚。单条语句超时 30 秒，等待锁超时 10 秒。摘要不含服务名、连接信息或 SQL 原始报错。退出码 0 仅表示导出成功，2 表示导出失败。

## 一次命令完成单次账务观察、RPC 取数与 Lean 核验

[联合入口](reconcile.py)先在一个数据库快照中读取全部账务，在首次 RPC 查询前关闭连接。程序核对独立选择的交易和部署配置，采集两侧分支，逐一比对商户提交时的链头高度和哈希。然后把已采集的字节交给[锁定版本的 RPC 核验入口](../rpc/reconcile.py)重放。离线核验子进程的环境不含数据库或 HTTP 访问凭据。发布前再次逐字节核对 SQL 和链侧文件。

使用上文准备的 Python、PostgreSQL 和 [projects.json](../../projects.json) 锁定的两个干净子仓。空工作区可执行 `python3 -BS -m factory.acceptance setup credit --root ..` 联网获取并构建锁定版本。第一条命令使用隔离 PostgreSQL 和已保存的观测。第二条还会按[联合演练的依赖要求](../credit/README.zh-CN.md)部署两套本地 [Ganache 合约](ganache.mjs)。

```sh
"$pgpy" -B -m integrations.postgres.check_reconcile --pg-bin "$pgbin" --root .. --out "$work/flow"
"$pgpy" -B -m integrations.postgres.check_reconcile --pg-bin "$pgbin" --root .. --out "$work/loopback" --live
```

`check_reconcile --live` 只在本机回环地址启动两侧 RPC。测试逐一对比新采集和已录制的 Hook、普通 FiatToken/Iris 两套计划及报告摘要。可打开 `$work/flow/hook/recorded/review/report.html` 查看已通过的核验。`hook/reassigned` 两侧各自通过，联合核验反驳错误的收款地址登记。回执缺失时暂缓，链头错误、审批不符或存在多次账务观察时不发布。演练还会在提交重组冲正后，离线复核第一份已封存的报告。

商户接入时，先按上文配置 `LF_PG_SERVICE`，独立准备 `transactions.json`，字段示例见 `$work/flow/hook/transactions.json`。使用 schema 1，`source` 和 `destination` 分别列出两侧交易哈希。可用 `sourceAnchor` 的 `height` 和 `hash` 固定源链锚点。建议把 `destinationTip` 设为 SQL 观察高度。所选目标交易须与桥侧账本的交易集合一致。若未指定目标高度，采集器根据确认要求推算最短窗口，其链头仍须与 SQL 一致。录制目录提供 `bridge/source.json` 和 `bridge/destination.json`。繁忙区块另附完整的 `merchant/views.json`。

```sh
"$pgpy" -B -m integrations.postgres.reconcile --root .. --batch batch_42 \
  --transactions /private/path/transactions.json --deployment /private/path/deployment.json \
  --recorded /private/path/recording --canonical --bulk --out "$work/joint"
python3 -BS -m factory.acceptance batch "$work/joint/plan.json" \
  --root .. --verify "$work/joint/review"
```

- 普通转账可把 `--deployment FILE` 换成 `--iris DIR`，提供独立的 [Iris 登记、订单和响应](../iris/README.zh-CN.md)。
- 仅在明确使用已授权的服务端点时，把 `--recorded DIR` 换为 `--live`，通过环境变量提供 `LF_SOURCE_RPC` 和 `LF_DESTINATION_RPC`。`--canonical` 按规范区块哈希读取历史代币状态，`--bulk` 批量读取目标区块回执。若服务端不支持，可分别省略。
- 可选的 `--expect-snapshot` 使用上文四文件导出摘要的 `snapshotSHA256`，覆盖导出文件、链 ID、域和有序的 SQL 链头。`--expect-selection` 锁定交易选择文件原始字节。`--expect-intent` 使用 `factory.acceptance intent` 为单个名为 `credit` 的案例生成的独立审批摘要。请将审批记录保存在输出目录外。离线复验时可向 `batch --verify` 提供独立保存的 `--expect-plan` 和 `--expect-intent`。
- `postgres.json` 为完成标记，记录最初的采集方式和各项摘要。`snapshot.json` 记录 SQL 投影。`collection.json` 描述离线重放，因此其中的传输方式始终为 `recorded`。联合报告和证明位于 `review/`。若 Iris 先被反驳，可检查 `iris-proof/` 与 `unmatched/`。采集时缺证据（3）或输入无效（2）不会留下新输出。反驳（1）和暂缓（3）均不放行。只有退出码 0 能通过核验。

快照摘要绑定导出投影，不认证数据库事务编号或底层历史。若已有多次账务观察，请使用下文的完整历史组包方式保留每次冲正。

## 按账务观察组包并运行 Lean

在同一次导出命令中加入 `--evidence`，把 SQL 保存的区块头与独立链上观测对应起来。按[联合输入约定](../credit/README.zh-CN.md)准备以下文件，RPC 使用原始结果对象。材料中不要放入旧流水、商户政策、余额或连接配置。

```text
bridge/deployment.json
bridge/source.json
bridge/destination.json
merchant/views.json       可选。完整单次观察，或按事务提交顺序排列的 {"views":[...]}
iris/                     可选。registration.json、orders.json 和 responses/
```

省略 `merchant/views.json` 时，程序把目标链文件同时作为商户的唯一一次观察。繁忙区块或重组应独立提供完整商户观察。组包原样复制所有外部证据，同时检查两条 EVM 链 ID、Circle 域、代币精度、商户锚点、区块连续性以及每次 SQL 提交所见链头的高度和哈希。每次调用导出命令都会读取新快照。请将标准输出的摘要和文件哈希保存在组包目录之外。

```sh
"$pgpy" -B -m integrations.postgres --batch batch_42 --evidence /private/path/evidence \
  --out "$work/packet" > "$work/export.json"
python3 -BS -m integrations.credit.run --root .. --input "$work/packet" --out "$work/review"
```

只有联合核验通过才会输出 `credits`。核验退出码 0 表示通过、1 表示反驳、2 表示输入或工具错误、3 表示暂缓。执行放行前仍须持久化核对两组防重复标识，详见[放行条件与信任边界](../credit/README.zh-CN.md)。

## 数据约定

六张表或视图按 `batch_id` 分组。列名、类型与排序见[参考定义](schema.sql)和[查询代码](source.py)。缺字段、空值、标识不明确或行键冲突时停止导出。

| `lf_credit` 对象 | 所需记录 |
|---|---|
| `batches` | 一行，保存两条链的 ID 与域、铸币代币、六位精度、含交易所在块的商户确认数、共同锚点，以及独立登记的订单数和观察次数。 |
| `orders` | 一至八个正整数订单号，每单使用不同的收款地址。付款人为零地址、净应收额为正、退款上限为零。该入口针对直接铸币。 |
| `bridge_journal` | 每单一条桥侧账务记录，保留完整 32 字节 nonce、受益人、净额、入账链，以及原事件的链、高度、区块哈希、交易哈希、交易位置和全局日志序号。 |
| `cuts` | 一至八次已提交观察，从零编号。逐次记录链头和新增流水条数。重组后高度可以降低。 |
| `postings` | 每次观察最多 32 笔有符号变动，按正整数 `entry_no` 排列。冲正引用旧事件键，同一区块的同一日志可在后续观察再次出现。允许零笔变动。 |
| `balances` | 每次观察后每个订单实际存储的余额，包括零余额和未变化的余额。 |

编号和位置用整数。地址为 20 字节、哈希为 32 字节，均用 `0x` 开头的十六进制文本。所有金额以整枚代币为单位，使用 PostgreSQL `numeric`。[金额转换](records.py)直接读取 Decimal 的数位，拒绝浮点数、非有限值、最小单位以下的非零小数和有符号 64 位溢出。`1.23456700` 转为 1,234,567 个最小单位，`0.0000001` 无法精确表示。源视图不要做有损舍入，也不要用导出的流水合计代替实际余额。

视图定义、数据库历史的完整性、分支选择和 RPC、Iris 观测的真实性仍由操作者负责。SQL 快照无法同步外部链，逐次核对链头用于确定比较的是哪次观察。Lean 核验导出后的记录。数据库隔离、导出程序和底层系统仍在证明范围之外。
