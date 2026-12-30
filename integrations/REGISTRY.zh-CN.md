# 用历史记录复核新批次

[English](REGISTRY.md) · [登记命令](../factory/acceptance/registry.py) · [联合 Lean 策略](../factory/acceptance/Gate.lean) · [测试](../tests/test_acceptance_registry.py)

批次命令只检查本次计划中的案例。可选的 SQLite 登记库会再把已通过的批次与**此前所有已登记批次**比对。同一业务范围应共用一个长期保存的登记库及统一写入入口。命令只记录本地验收证据，不会付款、部署模型或修改生产业务表。

| 方向 | 业务键 | 跨批次约束 |
|---|---|---|
| 模型发布，含 fleet 模式 | 模型名、层号、版本 | 重复出现时投影摘要必须相同 |
| Iceberg 升级 | 表 UUID、快照 ID、查询摘要 | 结果行多重集合的摘要必须相同 |
| CCTP 消息 | 来源域与完整 nonce | 禁止重复消费 |
| ERC-20 转账 | 目标链 ID、交易哈希、日志下标 | 禁止重复入账，即使提供不同的 nonce |

同一个登记库中应保持模型名称、表身份和链域编号稳定。规则只覆盖表中的键。不同写法的等价查询、模型别名、业务订单唯一性以及未采集的交易，都需要各自的额外约束。

## 本地试跑

从总仓根目录执行。使用 Linux、Python 3.11 以上版本、[指定 Lean 工具链](../lean-toolchain)和符合锁定版本的干净项目目录。首次联网准备跨链案例的两个子项目可用 `python3 -BS -m factory.acceptance setup credit --root /path/to/checkouts`。下面假定项目已位于总仓的同级目录。命令用临时登记库和合成入账数据演示，保留工作目录和终端变量供下一批使用。

```sh
set -eu
root=$(cd .. && pwd)
work=$(mktemp -d)
db="$work/history.sqlite"
python3 -BS -m factory.acceptance.registry init "$db" > "$work/start.json"
old=$(python3 -BS -c 'import json,sys; print(json.load(open(sys.argv[1]))["headSHA256"])' "$work/start.json")

python3 -BS -m factory.acceptance init --only credit --out "$work/first"
python3 -BS -m factory.acceptance seal "$work/first/plan.json" --out "$work/first/sealed.json"
plan=$(sha256sum "$work/first/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$work/first/sealed.json" --root "$root" \
  --expect-plan "$plan" --out "$work/review"
python3 -BS -m factory.acceptance.registry record "$db" "$work/first/sealed.json" \
  --review "$work/review" --root "$root" --expect-plan "$plan" --expect-head "$old" \
  --out "$work/receipt" > "$work/registered.json"
head=$(python3 -BS -c 'import json,sys; print(json.load(open(sys.argv[1]))["headSHA256"])' "$work/registered.json")
python3 -BS -m factory.acceptance.registry status "$db" --expect-head "$head" --plan "$plan"
```

生产复核时使用在输入目录外独立审批的计划摘要，并在数据库之外保存最近一次确认的历史头摘要。这里为了便于试跑，直接从演示文件取得这两个值。输入、原始验收报告、登记库、回执须放在不同位置。每次输出都应使用新路径。命令完成时会把 JSON 输出到标准输出，已复验的拒绝结果也有 JSON。

### 复现跨批次冲突

第二份计划的案例编号不同，但引用了相同的入账记录。单独运行批次检查会通过。登记时返回 1，生成拒绝回执，原有历史头保持不变。

```sh
python3 -BS -m factory.acceptance init --only credit --scenario alternate --out "$work/second"
python3 -BS -m factory.acceptance seal "$work/second/plan.json" --out "$work/second/sealed.json"
next=$(sha256sum "$work/second/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$work/second/sealed.json" --root "$root" \
  --expect-plan "$next" --out "$work/second-review"
rc=0
python3 -BS -m factory.acceptance.registry record "$db" "$work/second/sealed.json" \
  --review "$work/second-review" --root "$root" --expect-plan "$next" --expect-head "$head" \
  --out "$work/conflict" || rc=$?
test "$rc" -eq 1
python3 -BS -m factory.acceptance.registry status "$db" --expect-head "$head" --plan "$next"
```

在 `conflict/receipt.json` 查看先前报告摘要、新旧业务记录和冲突位置。每组命中的历史记录都有新生成的 `history-N/Decision.lean`、策略和审计源码。最后的状态查询会显示第二份计划仍为 `recorded=false`。

## 命令与 CI 处理

- `init DB` 独占创建新的 v2 文件，并生成随机库标识。把初始 `registryId` 和 `headSHA256` 独立保存。如果 CI 挂载卷丢失，应停止作业，避免自动初始化空库。
- `status DB [--expect-head SHA] [--plan PLAN_SHA]` 在锁内复核完整历史和业务索引，返回当前历史头与数量。指定计划摘要后增加 `recorded` 字段。已登记计划还会返回序号、报告和回执的摘要、前序历史头及该计划提交时的历史头。未找到计划时命令正常退出，结果为 `recorded=false`。
- `record DB PLAN --review REVIEW --out RECEIPT` 先重放计划，逐字节比较**整份验收目录**，然后再访问登记库。`--inputs` 默认为计划旁的 `inputs/`。`--root`、`--jobs` 和 `--max-input-gib` 与 batch 命令一致。建议同时指定 `--expect-plan` 和 `--expect-head`。即使是重试，后者也会在写入锁内核对最新历史头。
- 新登记成功时 `recorded=true`、`alreadyRecorded=false`。使用完全相同的计划和报告、换一个新输出目录重试，结果为 `alreadyRecorded=true`，会重新生成原回执，不增加登记条目。重试早期计划时，`reviewHeadSHA256` 对应该计划最初提交时的历史头，`headSHA256` 对应当前最新历史头。已登记计划若换了验收报告，命令会拒绝。请保留工具链、代码、锁定版本和输入。
- CI 应收集批次与登记两份 `junit.xml`。即使本批次所有单项都显示通过，第二份测试仍可展示与历史批次的冲突。用进程退出码控制放行。幂等重试只用于取回证据。实际执行外部操作还需独立的幂等及事务机制。

| 登记退出码 | 含义 | 结果 |
|---|---|---|
| 0 | 通过 | 同一事务提交新报告与业务键，或精确重试 |
| 1 | 已证明冲突 | 不写入新键。历史冲突会生成拒绝回执和失败的 JUnit 测试 |
| 3 | 本地证据不足 | 不登记 |
| 2 | 输入、历史不匹配或工具异常 | 停止并读取错误信息。若在提交后的发布环节失败，登记可能已完成 |

本地待补证据或已拒绝的批次不会进入登记环节，也不会生成登记回执。工具失败时可能没有 JUnit 文件。两个并发写入者若使用相同的预期历史头，只有一个能推进历史。另一作业需先核实已提交方的回执和外部保存的历史头。建议对保存历史头的外部存储使用串行写入或条件更新。各个 CI 工作区若分别持有互不共享的库副本，无法保证全局唯一。

## 回执未发布时如何恢复

暂存文件写入失败会回滚 SQLite 事务。数据库提交完成后才发布回执目录。若发布环节失败，登记命令返回 2，并在标准错误中给出 `publication-failed`、`recorded=true` 及已提交的标识。进程意外中断也可能只留下不完整目录，甚至没有诊断信息。

1. 停止后续动作。保留原数据库与残留输出。运行 `status DB --plan PLAN_SHA`，把库标识、前序历史头、报告摘要和回执摘要与可信作业记录比对。报告摘要取自生成的 `report.json` 原始字节。
2. 若已登记，先用外部保存的历史核实对应历史头。若刚提交的操作尚未得到外部确认，应先核对前序历史头和已通过的报告，才能更新保存的历史头。过期的 `--expect-head` 始终会失败。请勿自动采信任意数据库自报的最新历史头。
3. 使用核对后的**当前**历史头、相同计划和报告，以及全新的 `--out` 重试。确认 `alreadyRecorded=true` 且 `receiptSHA256` 一致。若未找到计划，应先确认当前历史与最近可信历史头相符，再重新登记。

只有完整的 `receipt.json` 才表示发布完成。回执绑定验收报告、库标识、前序历史头、本次首次登记的键数量与摘要、重叠记录、Lean 证明摘要以及 JUnit 摘要。拒绝结果新增零个业务键。允许重复观测的键由最早的一致记录持有索引。

## 完整性与信任范围

SQLite 使用 `BEGIN IMMEDIATE` 和全同步写入。请在正确支持 SQLite 文件锁的可信本地存储上使用统一数据库。备份时使用 SQLite 的一致性备份机制，或停止全部访问后保存完整数据库状态。恢复后使用独立保存的历史头验证。v1 格式不含所需历史链，应保留旧库，另建 v2 库，在受控迁移中按原顺序重新验证原始输入和报告。遇到差异须先核实，再采纳新历史头。

每次登记或查询前检查数据库结构、SQLite 一致性、登记序号连续性、前序摘要、最新历史头，以及每份报告新增索引的精确数量和摘要。还会验证规范编码、业务键与登记内容的对应关系，以及同一笔入账的两个索引。过程扫描完整本地历史，复核命中项时继续持有写入锁。每组最多包含 256 条新事实，每条最多命中两个旧事实。[Lean 策略](../factory/acceptance/Gate.lean)复核这些组内的兼容性。原始批次另行检查所有新增事实之间的约束。

SQLite 内容、采集完整性、历史命中项选择、摘要计算和验证程序均位于 Lean 定理的信任边界外。恢复整库旧备份后，内部历史仍可能自洽。独立保存并核对当前历史头可发现此类回退。登记库不提供外部身份认证或付款、部署授权。
