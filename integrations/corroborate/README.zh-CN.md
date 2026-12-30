# 同一笔跨链到账，两个节点是否看到同一条链

[English](README.md) · [单节点对账](../credit/README.zh-CN.md) · [只读 RPC 采集](../rpc/README.zh-CN.md) · [跨批防重](../REGISTRY.zh-CN.md) · [本地 Anvil 重组实测](../anvil/README.zh-CN.md)

适合清结算团队在给订单记账前独立复核两个提供方的导出。两侧使用同一批订单、交易、账户和商户账。先分别验证 CCTP V2 销毁、目标链铸币、回执、确认深度、费用与实际入账，再用 [Agreement.lean](Agreement.lean) 证明两侧的类型化观测相同。通过时只提交一组可消费的 nonce 和转账位置。工具只读，绝不发起链上或账务写入。

## 先看一例会误放行的分叉

在 LeanFactory 根目录按[验收手册](../ACCEPTANCE.zh-CN.md)准备 `lean-cctp` 和 `lean-stablecoin-ledger` 两个锁定项目。使用同级目录时设置 `root=..`。

```sh
set -eu
root=..
work=$(mktemp -d)
python3 -BS -m integrations.corroborate.demo --case agree --out "$work/good"
python3 -BS -m factory.acceptance credit "$work/good" --root "$root" --out "$work/pass"
python3 -BS -m integrations.corroborate.demo --case fork --out "$work/fork"
rc=0
python3 -BS -m factory.acceptance credit "$work/fork" --root "$root" --out "$work/stop" || rc=$?
test "$rc" -eq 1
printf '%s\n' "$work/stop/report.html"
```

[本地 Ganache 采集程序](fork.mjs)在两笔销毁后从同一父块挖出两个高度为 15 的确认块。两个独立核验和拟入账清单都相同。`cases/credit/CreditRelease.lean` 的 `both`、`sameClaims` 证明了这一点，`primaryBlock` 和 `peerBlock` 固定不同块哈希，`refuted` 排除任意可批准的入账清单。通过案例中 `everyCredit` 把每条结果追回两侧同一笔销毁和铸币。正常的 JSON 排版差异或未建模的 RPC 元数据不会触发拒绝。

## 接入已有导出

1. 从[商户账簿和只读 RPC](../rpc/README.zh-CN.md)采集完整案例，使用固定的源链锚点、目标链观察高度和交易清单。另一个团队通过独立节点重新采集同一窗口。商户账簿可由 [PostgreSQL 导出器](../postgres/README.zh-CN.md)在同一快照生成。
2. 按 [nodes.json](nodes.json) 的格式创建经审批的观察方标识文件，使用不同的逻辑名称，别写入 URL 或凭据。固定其原始字节 SHA-256（`nodes_sha`）。从第一份已独立批准的单案例 `plan.json` 读取 `inputSHA256`（`primary_sha`）。两项均需来自可信记录。
3. 将 `primary`、`peer` 指向两个完整案例目录。两侧 `bridge/source.json`、`bridge/destination.json` 和可选的 `merchant/views.json` 可分别采集。其余文件必须逐字节相同，包括适用的 Iris 归档。若目录只含第一份和 `nodes.json`，以 `primary/` 保存第一份，返回待补。

```sh
python3 -BS -m integrations.corroborate.pack --nodes "$nodes" \
  --expect-nodes "$nodes_sha" --expect-primary "$primary_sha" \
  --primary "$primary" --peer "$peer" --out "$work/pair"
python3 -BS -m factory.acceptance credit "$work/pair" --root "$root" --out "$work/review"
python3 -BS -m factory.acceptance credit "$work/pair" --root "$root" --verify "$work/review"
```

对于已有的单次观察案例，`integrations.corroborate.pack --live` 从主观察生成[交易清单](../rpc/README.zh-CN.md)，保留两侧实际截止高度，包括源链超过最低确认要求的区块。第二观察方在这些高度独立提供区块头，同高度哈希不同会保留为分歧证据。多次账务观察请用 `--peer` 提供两套完整导出，两侧保留相同的 Iris 归档。

也可在只配置第二提供方 `LF_SOURCE_RPC` 和 `LF_DESTINATION_RPC` 的进程内直接复查。以下命令从第一份导出的交易和截止高度生成只读请求。`--bulk` 要求整块回执，`--canonical` 要求按块哈希读取代币状态。二者均可按[节点能力](../rpc/README.zh-CN.md)独立选择。采集成功只表示数据已写出。

```sh
python3 -BS -m integrations.corroborate.pack --nodes "$nodes" \
  --expect-nodes "$nodes_sha" --expect-primary "$primary_sha" \
  --primary "$primary" --live --bulk --canonical --out "$work/recollected"
python3 -BS -m factory.acceptance credit "$work/recollected" --root "$root" --out "$work/live-review"
```

审批时用 `factory.acceptance intent` 固定两名观察方、首侧注册配置与商户策略，再用 `seal` 固定两份导出，并按[总手册](../ACCEPTANCE.zh-CN.md)传入独立保管的两组摘要。需要跨日防重时，将通过的成对案例作为**一个**案例交给[登记工具](../REGISTRY.zh-CN.md)。

| 退出码 | 清结算处理 |
|---|---|
| 0 | 已证明两侧都通过且观测相同。核对登记历史后处理该批次。 |
| 1 | 至少一侧有反例，或同一批次两侧观测不同。保留原始输入，核对分支与账务。 |
| 2 | 输入不合约定、审批摘要不符、两份账簿不同或复核失败。禁止放行。 |
| 3 | 缺少第二观察方、缺回执等。保留订单并补齐同一观察窗口。 |

两份数据的独立性、节点完整性、锚点选择和私有账簿来源由团队保障。名称不同无法证明节点独立。比较范围仅为建模字段，两份一致的错误导出仍可能通过。不同观察高度也可能被拒绝。该检查不裁定链共识、证明签名或授权支付。两侧共享同一份 Iris 归档。带 `--live` 的回归在本机启动两条隔离 Ganache 链，需要 `lean-cctp` 的 Node 依赖，覆盖带钩子与普通销毁两条路径。

```sh
python3 -BS -m integrations.corroborate.check --root "$root" --live
```

回归还会复验超过最低确认深度的源链窗口。测试销毁发生在高度 11 和 12，演练策略只要求一个后继块。第一次观察已包含高度 14，第二节点必须保留到 14 才能通过。使用 `--out` 指定新目录时，可在 `new-extra-confirmation/report.html` 检查两笔入账和联合证明。
