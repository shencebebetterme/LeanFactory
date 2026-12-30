# 用自己的数据做一次上线验收

[English](ACCEPTANCE.md) · [模型发布](serving/README.zh-CN.md) · [Iceberg 升级](iceberg/README.zh-CN.md) · [稳定币入账](rpc/README.zh-CN.md) · [跨批次防重](REGISTRY.zh-CN.md)

选一个短窗口，保留独立审批的配置，再提交实际采集到的文件。验收工具为每个案例生成 Lean 证明或反证，最后核对整个批次。交付物包括离线 HTML、JSON、JUnit XML、可复验的计划和证明源码。

## 首次运行

使用 Linux、Git、Python 3.11 以上版本、C 编译器、[Lean 4.35.0](../lean-toolchain) 和 Lake。在 LeanFactory 主仓根目录执行。安装工具链后，仅 `setup` 需要联网。它会按 [projects.json](../projects.json) 获取五个子仓，不改动已有的其他工作区。如果已在同级目录恢复了五个锁定的 Git 仓库，直接用 `root=..` 并跳过 `setup`。

```sh
set -eu
work=$(mktemp -d)
root="$work/projects"
python3 -BS -m factory.acceptance setup --root "$root"
python3 -BS -m factory.acceptance init --scenario physical --root "$root" --out "$work/team"
python3 -BS -m factory.acceptance batch "$work/team/plan.json" --root "$root" --out "$work/pass"
python3 -BS -m factory.acceptance batch "$work/team/plan.json" --root "$root" --verify "$work/pass"
printf '%s\n' "$work/pass/report.html"
```

打开最后打印的文件。三项均应通过。再运行一个应当拒绝的批次，验证本地流程确实能识别反例。

```sh
python3 -BS -m factory.acceptance init --scenario reject --root "$root" --out "$work/faults"
rc=0
python3 -BS -m factory.acceptance batch "$work/faults/plan.json" --root "$root" --out "$work/stop" || rc=$?
test "$rc" -eq 1
cat "$work/stop/cases/iceberg/diffs/returns.json"
```

| 案例 | 通过样例 | 拒绝样例 |
|---|---|---|
| 模型服务 | 真实 vLLM V1 调度命中能对应到 Transformers 前向的写请求与物理页代次。 | 两端各自通过，第四次调用的最后一个词元却分别为 6 和 9。 |
| Iceberg | 位置删除与等值删除并存，DuckDB 2.0.0 与 Spark 读取的 18 行均符合参考答案。 | DuckDB 1.5.2 在这一快照上返回 12 行。其中两份 `["east", 100]` 均缺失。 |
| 到账对账 | CCTP V2 消息、目标链铸币、确认数与两笔实际入账一一对应。 | 两单各收一枚，商户登记的收款人对调，余额和总额仍完全一致。 |

使用相同的流程，将上文的 `physical` 和 `reject` 分别换成 `runtime` 和 `divergence`，即可复验另外三项实测。后者的差异文件是 `cases/iceberg/diffs/by-name.json`。

| 方向 | `runtime` 通过 | `divergence` 拒绝 |
|---|---|---|
| vLLM CPU | 完整生成四次，八次得分向量和 KV 前缀与冷启动一致。 | 版本 42 用了 41 写的块。请求 2 的第二个输出词元从 89 变成 25，请求 3 的输出相同但得分改变。 |
| Iceberg | 三个连接器按字段 ID 正确读取九行。 | 刻意绕过 Iceberg 按列名合并 Parquet，仍是九行，两笔 1250 和一笔 2100 却进了错误的列。 |
| 跨链到账 | 两侧观测一致，两笔入账各计一次。 | 两侧独立核验都通过，入账清单也相同，但高度 15 时确认块哈希不同。 |

要同时演练后端切换、Flink 和真实合约回执，用 `cutover` 与 `mismatch`。这两套样例将两个实际推理后端、两张表和两笔商户入账放入同一批次。

| 方向 | `cutover` 通过 | `mismatch` 拒绝 |
|---|---|---|
| 逐层权重 | [原生 vLLM 和两进程 TP](replicas/README.zh-CN.md) 交付同样四个层与版本组合。 | 两端各自通过，第 42 版在两层上摘要不同。 |
| 两张表 | [Flink](iceberg/flink/README.zh-CN.md) 读取历史快照 202 和含两种删除方式的快照 303，与 DuckDB 均相符。 | 旧版 PyIceberg 多读一行，旧版 DuckDB 漏读六行。 |
| 到账 | [本地双 Anvil 链](anvil/README.zh-CN.md) 的两笔逆序到账均正确认领。 | 只按金额分配，把订单 4102 的同一转账记到 4101。 |

**Flink 升级限制**　实测 Flink 1.20.6 与 Iceberg 1.10.2 在数据采用分区规范 0、全局等值删除采用无分区规范 1 的样例上无法分配任务。DuckDB 和四种 Spark 配置在同一快照都返回相同的 17 行。用 [待验操作](iceberg/flink/README.zh-CN.md) 保留五项对比，拿到完整的 Flink 结果前不能放行。

`init --scenario waiting` 测缺证据。`sample` 为基础演练。`alternate` 是单独可通过的另一批，`overlap` 把它与 `sample` 合并，六个单项都通过，联合验收会指出同版本不同权重、同一查询不同结果、两个重复 nonce 和两笔重复转账。可用 `--only rollout`、`--only iceberg` 或 `--only credit` 限定方向。只安装某个方向时用 `setup rollout --root "$root"` 等。

## 把样例换成真实输入

在 `team/inputs/` 内整目录替换对应案例，避免残留样例文件。每个目录都可单独验收。先在受控环境采集，再把数据文件带到离线机器。审批文件应来自独立发布或订单登记流程。对照同一次实测结果去反填期望值会掩盖差异。

| 目录 | 数据接入 | 审批者先固定的文件 |
|---|---|---|
| `rollout` | 首选[联合验证](serving/README.zh-CN.md)。可从[自己的 Llama 检查点或 30 层 SmolLM2](pretrained/README.zh-CN.md)实采。也支持[物理监测](fleet/README.zh-CN.md)、[单独调度](vllm/README.zh-CN.md)或[小型逐字案例](rollout/README.zh-CN.md)。 | 联合使用 `fleet.json` 和 `vllm.json`，单独使用对应计划，小型格式用 `release.json`。 |
| `iceberg` | 冻结[表和查询](iceberg/README.zh-CN.md)，支持 [REST 或 SQLite 目录](iceberg/CATALOG.zh-CN.md)、[S3](iceberg/s3/README.zh-CN.md)及[自有引擎导出](iceberg/export/README.zh-CN.md)。 | `batch.json` 指定表 UUID、快照、清单与查询摘要、两侧引擎版本。 |
| `credit` | [两端只读 RPC](rpc/README.zh-CN.md) 配合 [PostgreSQL](postgres/README.zh-CN.md) 或[商户导出与历史冲正](credit/README.zh-CN.md)。普通销毁可接入 [Iris](iris/README.zh-CN.md)。 | `merchant/policy.json` 与 `bridge/deployment.json`。由 Iris 派生绑定时改用商户策略加 `iris/registration.json` 和 `iris/orders.json`。 |
| `rollout` 多后端 | [原生模型与 TP 组逐层核对](replicas/README.zh-CN.md)。可检查缺层、漏版本和同版内容冲突。 | `replicas.json` 指定模型、两版、层数、后端及各自的审批文件摘要。 |
| `rollout` 完整生成 | [原生 vLLM CPU](engine/README.zh-CN.md) 可复查预填、解码、真实换权重与独立冷启动。 | `scheduler/vllm.json`。单独保管基线时再用独立验证器的 `--expect-cold` 检查 `cold.json`，全量摘要包含该文件。 |
| `iceberg` 列名复用 | [模式演进及外部查询结果](iceberg/COLUMNS.zh-CN.md) 适合比较字段重命名和旧列名被复用的快照。 | `evolution.json` 指定布局、读取器、查询与可选对照。 |
| `credit` 两份证据 | [两个独立节点的确认窗口](corroborate/README.zh-CN.md)。另有 [Anvil 双链重组演练](anvil/README.zh-CN.md)。 | `nodes.json` 以及第一份 `primary/` 下的单节点审批文件。两份账务必须一致。 |

单个目录可直接运行 `python3 -BS -m factory.acceptance rollout "$work/team/inputs/rollout" --root "$root" --out "$work/model"`。其他两个方向替换子命令、目录和输出路径即可。统一入口只使用导出的本地文件，不需要数据库连接、私钥、链上交易权限或引擎运行环境。

## 让审核和采集相互独立

`plan.json` 的 `schema` 为 1，`cases` 为包含 `id` 和 `direction` 的非空数组。`id` 对应 `inputs/` 下的目录。最多 128 个案例，共 1,024 条可登记事实。ID 以字母或数字开头，最长 64 个 ASCII 字符，还可含点、下划线和连字符，忽略大小写后必须唯一。输入目录必须与计划完全对应。每例默认 1 GiB，可统一加 `--max-input-gib N` 调整。仅使用普通文件与目录，不使用链接、设备或共享同一 inode 的两份端点文件。

1. 在计划内先放好表格右栏的文件。运行 `intent` 将案例顺序、类型及审批文件的原始字节摘要写入 `intent.json`。在输入目录之外审批并保存它的 SHA-256。
2. 补齐采集物，执行 `seal` 固定所有文件。保留审批人确认过的 `sealed.json` 摘要。以下命令用本机样例计算两个值方便演练。在实际放行时从可信审批渠道取得这两个值。
3. `batch` 先核对摘要、版本锁与完整输入，再执行验证。`--verify` 从原始输入重新生成全部文件并逐字节比较，旧报告作为数据读取。每次新建报告应换一个输出目录。

```sh
p="$work/team"
python3 -BS -m factory.acceptance intent "$p/plan.json" --out "$p/intent.json"
owner=$(sha256sum "$p/intent.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance seal "$p/plan.json" --out "$p/sealed.json"
seal=$(sha256sum "$p/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$p/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$seal" --out "$work/signed-off"
python3 -BS -m factory.acceptance batch "$p/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$seal" --verify "$work/signed-off"
```

## 放行判据与复核

| 退出码 | 处理 |
|---|---|
| 0 · `accepted` | 当前输入及批内检查通过。需要跨日或跨批防重时，再核对[长期登记库](REGISTRY.zh-CN.md)。 |
| 1 · `refuted` | 有反证或记录冲突。查看 `report.html` 和 `cases/ID/result.json`，有反证时即使另有待补项仍拒绝。 |
| 2 · `invalid` | 输入、摘要、工具链或重放异常，不能据此放行。检查标准错误和程序退出码。 |
| 3 · `pending` | 缺少观测或条件未满足。补证后用新路径再验。 |

将命令退出码作为放行条件，保存 `junit.xml`、`report.json` 与原始输入。待补和拒绝均产生失败的 JUnit 记录。成功重放反例仍返回 1，成功重放待补仍返回 3，另有 `replayed=true`。用 `python3 -BS scripts/reproduce_acceptance.py "$work/all" --root "$root"` 可一次复验十套样例、四项错误输入控制、历史登记与幂等重试。若需从全新 Git 目录演练，改用 `--https`。

单项证明见各 `cases/ID/`，批次证明在 `gate/Decision.lean`，规则见 [Gate.lean](../factory/acceptance/Gate.lean)。生成的 Lean 代码经内核重放和声明检查。各项观察到批次声明的提取由 [Python](../factory/acceptance/runner.py) 完成。验收限于给定窗口、解码规则和被观测对象。采集真实性、节点共识、完整业务范围、生产环境与样例的一致性均需外部保证。程序不部署、切换引擎或付款。脱机报告可能含财务记录、词元和地址，按内部数据保管。

## 为隔离网络制作交付包

使用干净的主仓和五个完整的锁定子仓，选择版本库外的新 ZIP 路径。

```sh
python3 -BS -m factory.acceptance.kit --root "$root" --out "$work/review-kit.zip"
```

命令会重新生成并验证公开演练，将六个 Git 仓库当前提交及这些提交可达的历史、样例、报告和复核回执封装到一起。不会收集工作区中的业务输入、运行环境和登记数据库。交付前检查仓库历史是否允许共享。通过独立渠道传递命令输出的 ZIP 摘要。工具链和 Git 需要提前安装。解压后打开 `LeanFactory-acceptance/index.html`，从该目录运行下面两条命令。

```sh
bash restore.sh ./projects
bash replay.sh ./projects all
```

复核脚本按各样例的预期退出码检查结果，十组全部符合预期才返回 0。验收自己的数据时直接使用上面的单项或批次命令，并保留其实际退出码。
