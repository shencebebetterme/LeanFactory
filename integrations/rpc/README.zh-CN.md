# 从两条 EVM 链只读取证，与商户实际账簿对账

[English](README.md) · [入账判据](../credit/README.zh-CN.md) · [PostgreSQL](../postgres/README.zh-CN.md) · [Circle Iris](../iris/README.zh-CN.md) · [跨批次防重](../REGISTRY.zh-CN.md) · [双节点复核](../corroborate/README.zh-CN.md) · [本地 Anvil 重组实测](../anvil/README.zh-CN.md)

用 `integrations.rpc.reconcile` 把独立审批的交易范围、两端节点观测、商户订单和实际账簿送进同一轮验收。支持已登记受益人映射的路由，也支持由 Iris 响应核对普通销毁订单。采集器只请求链上已有数据，既不使用私钥，也不发送交易或改写账本。

## 先在没有外部服务时运行

从主仓根目录执行，`root` 指向两个[锁定子仓](../../projects.json)的父目录。样例把归档的节点记录和账簿拆开，再通过与在线相同的读取接口重组。真实使用时从独立的出纳系统或只读数据库快照取得 `books`。

```sh
set -eu
root=..
work=$(mktemp -d)
sample=integrations/credit/sample
python3 -BS -m integrations.rpc plan "$sample" --out "$work/request"
mkdir -p "$work/books/bridge"
cp "$work/request/bridge/journal.json" "$work/books/bridge/"
cp -R "$work/request/merchant" "$work/books/"
python3 -BS -m integrations.rpc.reconcile --root "$root" --books "$work/books" \
  --transactions "$work/request/transactions.json" --deployment "$work/request/bridge/deployment.json" \
  --recorded "$sample" --canonical --bulk --out "$work/settlement"
python3 -BS -m factory.acceptance batch "$work/settlement/plan.json" --root "$root" \
  --verify "$work/settlement/review"
python3 -BS -m integrations.rpc.check --root "$root"
```

`collection.json` 保存采集方式、交易选择摘要、审批材料摘要、判定阶段和退出码。完成入账核验后，`inputs/credit` 与 `plan.json` 可在离线环境重放。打开 `review/report.html` 核对订单、毛额、费用、净额、同单同日志的实际入账和确认数。只有通过时 `review/cases/credit/result.json` 才包含可登记的 `credits`。发布前请使用[历史登记库](../REGISTRY.zh-CN.md)核对重复 nonce 和转账。

## 从已有归档提取交易清单

带 [Iris 的案例](../credit/sample-iris)或已有 RPC 归档可用 `selection`。这个命令只向新目录写入 **`transactions.json`**，同时输出 `selectionOnly`、输入中是否有 `iris/`、归档清单摘要 `inputSHA256` 和交易清单摘要 `selectionSHA256`。请保留原始归档、独立审批材料和账簿。此步骤检查输入布局并生成候选清单，不执行 Lean 核验、订单审批或 Iris 复验。`plan` 和 `capture` 会拒绝带 Iris 的案例，防止遗漏归档。

```sh
set -eu
work=$(mktemp -d)
sample=integrations/credit/sample-iris
python3 -BS -m integrations.rpc selection "$sample" --out "$work/selection"
mkdir -p "$work/books/bridge" "$work/books/merchant"
cp "$sample/bridge/journal.json" "$work/books/bridge/"
cp "$sample/merchant/policy.json" "$sample/merchant/journal.csv" \
  "$sample/merchant/balances.csv" "$work/books/merchant/"
python3 -BS -m integrations.rpc.reconcile --root .. --books "$work/books" \
  --transactions "$work/selection/transactions.json" --iris "$sample/iris" \
  --recorded "$sample" --canonical --bulk --out "$work/plain"
```

接入自有批次时，把 [PostgreSQL 导出的四个文件](../postgres/README.zh-CN.md)作为 `--books`。先与订单登记簿独立核对交易哈希并审批清单，再用 `--iris` 复验原始注册配置、订单和响应，保留之前的轮询记录。Hook 路径使用 `--deployment`。也可将同一份已审批清单交给 `integrations.postgres.reconcile`，重新读取单次已提交的 SQL 观察。

`selection` 支持完整的单次观察案例，也支持仅含 `bridge/source.json`、`bridge/destination.json` 和可选 `merchant/views.json` 的归档。按[分支格式](../credit/README.zh-CN.md)保存原始 RPC 结果。繁忙区块应提供全部商户回执。可选商户文件须使用相同锚点和连续区块，可直接给出一次观察对象，也可使用只有 `views` 字段的包装对象，数组中须恰好包含一次观察。多次观察和冲正请通过 [PostgreSQL `--evidence`](../postgres/README.zh-CN.md) 保留完整历史。离线回归命令为 `python3 -BS -m unittest integrations.rpc.test_selection`。

## 接入自己的系统

| 输入 | 来自哪里 |
|---|---|
| `--books DIR` | 只含 `bridge/journal.json`、`merchant/policy.json`、`merchant/journal.csv` 和 `merchant/balances.csv`。从[商户数据库](../postgres/README.zh-CN.md)同一快照导出。请保留真实账务差异。 |
| `--transactions FILE` | 独立业务登记。参考上面导出的 `transactions.json`。固定 `schema=1`、`source` 和 `destination` 两个交易哈希数组，可另指定 `sourceAnchor` 的整数 `height`、32 字节 `hash`，以及两侧的整数截止高度 `sourceTip`、`destinationTip`。两侧各选 1 至 16 个不同交易，具体转账数还受下游限制。 |
| `--deployment FILE` | 审批过的 [部署和订单映射](../credit/sample/bridge/deployment.json)。源链、目标链、代币、合约和确认条件应在采集前确定。 |
| `--iris DIR` | 和 `--deployment` 二选一。普通销毁提供[注册路由、源订单和原始响应目录](../credit/sample-iris/iris)。只有 Lean 验证响应消息、证明字节与实际接收交易一致后，才会写入派生的 nonce 对应表。 |
| `--expect-intent HEX` 与 `--expect-selection HEX` | 前者来自独立审批的单案例计划，ID 为 `credit`，按[审批流程](../ACCEPTANCE.zh-CN.md)生成。后者为交易选择文件原始字节的 SHA-256。两者都在第一次节点请求前核对。 |

两个截止高度均包含该高度的区块。省略某一侧的截止高度时，采集器在该侧最后一笔选定交易之后保留最低要求的后继块。截止点早于最后一笔交易属于输入无效，后继块不足或尚未取得指定高度时暂缓。源链观察比最低要求更长时，提取程序会保留实际截止高度，使第二观察方采集所有确认块。有部署配置且恰好达到最低深度的历史样例继续使用原来的 schema 1 字节和摘要。没有部署深度的纯 RPC 归档会显式保存 `sourceTip`。

由运维在验收进程的环境中提供 `LF_SOURCE_RPC` 和 `LF_DESTINATION_RPC`。只接收无用户信息的 HTTPS URL 或回环地址的 HTTP URL，不跟随重定向。保持端点和任何访问参数在审批计划、命令行与归档之外。下面的路径及摘要取自操作方，只有在已批准的节点上运行。

```sh
python3 -BS -m integrations.rpc.reconcile --root "$root" --books "$books" \
  --transactions "$selection" --iris "$iris" --live --canonical --bulk \
  --expect-intent "$owner_sha" --expect-selection "$tx_sha" --out "$work/reviewed"
```

[节点接口](provider.py)限于链 ID、按高度读取区块、按哈希读取交易与回执、整块回执及历史 `eth_call`。代币调用限 [ERC-20](https://eips.ethereum.org/EIPS/eip-20) 的 `balanceOf` 和 `decimals`。需要能读取历史状态的节点。`--canonical` 对代币读取使用 [EIP-1898](https://eips.ethereum.org/EIPS/eip-1898) 的块哈希与 `requireCanonical=true`。不支持时停止，不会自动改用高度。不加该选项时按高度读取。`--bulk` 使用 `eth_getBlockReceipts` 读取非空目标区块，省略后逐笔取回。详见[以太坊 JSON-RPC](https://ethereum.org/en/developers/docs/apis/json-rpc/)。

[采集器](capture.py)读取连续分支、目标窗口内的所有回执、选中交易及每个收款地址从锚点到截止高度的余额。最后重读两侧区块与选中回执。源链最多 64 个区块、4,096 笔交易，目标链最多 32 个区块、2,048 笔交易，均不计锚点。每个 RPC 响应最多 8 MiB。桥侧深度数后继块，商户确认数含所在块。选取能覆盖商户快照和两侧确认条件的短窗口。多次观察及冲正应使用[商户视图导入](../credit/README.zh-CN.md)。

## 失败时保留什么

* 退出 1 表示已有反证。若 `stage=iris`，保留 `iris-proof/Proof.lean` 与 `unmatched/`。此时没有可用的订单映射，不会生成入账报告。
* 退出 3 表示待补证据。采集阶段缺交易或回执（包括数组中的 `null` 结果）、未达到指定截止条件或缺最终 Iris 响应时不会发布半成品。已进入验收阶段时按 `collection.json` 查看可用明细。
* 退出 2 表示输入、节点能力或校验程序错误。端点变链、区块变化、回执位置不符、审批摘要错误均需重新核对。即使同时缺少记录，已有的重复项、格式错误和共有观察冲突仍会阻止重放。所有重试使用新路径。

使用[子仓本地运行环境](https://github.com/shencebebetterme/lean-cctp)后，`python3 -BS -m integrations.rpc.check --root .. --live` 会在本机启动隔离的 Ganache 链，分别运行钩子及普通 FiatToken 合约路径。实测各执行 52 次 HTTP 只读请求，使用按高度读取。按哈希和批量读取通过离线传输及单元测试覆盖。Iris 使用本地合成响应。示例没有访问主网、Circle 线上接口或真实商户数据。

证明以所给分支和账务导出为前提。节点完整性、链共识、跨系统同时性、签名效力和交易选择的完整性都须由外部保证。仅供验证与复核，不执行付款。
