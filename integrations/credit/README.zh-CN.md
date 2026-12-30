# 从 CCTP 铸币到商户入账

[English](README.md) · [七文件样例](sample) · [联合证明](Binding.lean) · [账务守恒](Contract.lean) · [回执取数](Projection.lean) · [双节点复核](../corroborate/README.zh-CN.md)

[两条链只读取证](../rpc/README.zh-CN.md) · [PostgreSQL 账簿](../postgres/README.zh-CN.md) · [历史防重与重试](../REGISTRY.zh-CN.md)

当商户核验因流水不匹配失败时，`details.local.merchant.journal` 保留第一个不一致观察窗口的多记或漏记样本。先比较链、代币、区块、交易和日志序号，再看带符号最小单位和订单号。若两份记录除订单号外均相同，`wrongOrder` 会证明这项具体差异。该样本只定位第一组差异，不能代替整账核对。可复验[两笔等额订单逆序到账](../anvil/README.zh-CN.md)。

**这两张订单能一起放行吗？** 订单 4101 在源链销毁 1,000,027 个最小单位，手续费上限 40，实收手续费 27，净到账 1,000,000。订单 4102 销毁 1,000,000，免手续费，先到账。两个 32 字节 nonce 的低 64 位相同。把商户登记的两个收款地址对调，存款、每单余额和总额完全相同。桥侧和商户各自都能验过，联合检查会拒绝，并标出无法匹配的订单。

适用范围为同一路由、同一种六位小数代币，每单通过一次 CCTP V2 铸币直接汇入专属 EVM 地址，地址期初余额为零。核验入口只读本地材料，不签名、不广播交易，也不写入线上账本。

## 在 LeanFactory 根目录运行

准备 Python 3.11 或更新版本、[Lean 4.35.0](../../lean-toolchain) 和 Lake。把可信的 `lean-cctp`、`lean-stablecoin-ledger` 与本仓库放在同级目录。空工作区可使用 `python3 -BS -m factory.acceptance setup credit --root ..` 拉取并构建锁定的项目版本。准备完毕后以下命令可以离线运行，Python 只需标准库。请在输入之外选择一个尚不存在的输出目录。

```sh
work=$(mktemp -d)
python3 -BS -m integrations.credit.run --root .. \
  --input integrations/credit/sample --out "$work/review"
```

入口会构建两个本地库，输出 `result.json`。证据足够时还会输出 `CreditRelease.lean`。单独运行时使用指定工作区的代码，不核对 Git 提交号。如需核对锁定版本并留存批次报告，可运行 `python3 -BS -m factory.acceptance credit integrations/credit/sample --root .. --out "$work/report"`。把 `--out` 替换为 `--verify` 可重新生成并逐字节比对报告。

| 退出码 | 决策 | 操作建议 |
|---:|---|---|
| 0 | `accepted` | 按订单核对输出的 `credits`，确认此前没有消费过这些标识再放行。 |
| 1 | `refuted` | 停止放行。Lean 已证明这组证据不能满足联合条件。查看 `details.local` 以及有值时的 `failed`、`unmatchedOrders`。 |
| 2 | 输入无效或工具错误 | 检查标准错误输出，修复导出文件、仓库或工具链。此时没有可用决策。 |
| 3 | `pending` | 整批暂缓。补回执或采集达到确认要求的最新分支，保留所需冲正，再次核验。 |

`details.entries` 列出每笔完整 nonce、源交易、销毁额、费用上限、费用、终局性字段、目标区块及交易位置、受益人、登记地址、确认深度和**指定订单在指定事件上的净入账**。`details.snapshots` 给出每次提交的增减与累计金额。`details.merchantTransfers` 给出当前分支涉及收款地址的转账。报告金额均为最小单位，请用能精确读取大整数的工具。

仅退出码 0 返回可用的 `credits`。结算事务应持久化检查 `(sourceDomain, nonce)` 和 `(chainId, transactionHash, logIndex)` 两套唯一标识。Hub 批量入口还会比较同一审核批次内的标识。单次命令不保存历次运行状态。链重组后需要重新核验。

## 准备客户材料

请独立保留订单登记表、桥侧入账记录和商户实际提交的账本。用待核验数据反推另一方会掩盖串单。输入目录只接受以下文件，要求普通文件且路径不含软链接。凭证、数据库和可执行代码请留在目录之外。JSON 使用 UTF-8、唯一键和整数数值。每个文件上限 4 MiB，`merchant/views.json` 单独允许 32 MiB。

```text
bridge/
  deployment.json
  source.json
  destination.json
  journal.json
merchant/
  policy.json
  journal.csv
  balances.csv
  views.json          可选
iris/                 可选目录
  registration.json
  orders.json
  responses/
    manifest.json
    001.json          每次查询的 JSON 响应
```

1. 按[桥侧导出说明](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/rpc.zh-CN.md)准备。[部署配置](sample/bridge/deployment.json)指定 Circle 域、EVM 链 ID、合约地址和后继区块要求。`depositForBurnWithHook` 使用八字节订单号。普通 `depositForBurn` 需要独立的 `links`，逐笔保留订单号、源交易哈希和完整目标 nonce。[桥侧记录](sample/bridge/journal.json)中保留受益人 Transfer 的区块哈希、高度、交易哈希、交易在区块中的位置和**区块内全局日志序号**。手续费转账有自己的独立位置。
2. 导出[源链](sample/bridge/source.json)与[目标链](sample/bridge/destination.json)的 RPC 结果。保留锚点、含空块和全部交易哈希的连续区块头、选定的直接调用及 calldata、完整交易回执、锚点的 `decimals()`，以及目标链从锚点到观察末端每个区块的 `balanceOf`。源链 `balances` 为空。地址用 20 字节，哈希和 ABI 字用 32 字节，RPC 数量使用规范十六进制。
3. 按[商户导出说明](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/docs/rpc.zh-CN.md)准备。[订单策略](sample/merchant/policy.json)要求 `kind = "mint"`，订单号为唯一正整数，每单使用不同的收款地址，付款人为零地址，净应收额用十进制文本，退款上限为零。每个案例最多八单、八次有序观察。每次保留共同商户锚点之后的全部区块，最多 32 个区块，每个区块的**所有回执**以及每个地址的期初、期末余额。提供 `transactions` 时要包含全部交易。所有观察合计最多 2,048 份回执和 8,192 条日志。
4. 当 `bridge/destination.json` 已经覆盖商户窗口内全部交易时，省略 `merchant/views.json` 即可共用相同字节。繁忙区块含有无关交易时，桥侧文件仅列所选直接调用，在 `merchant/views.json` 另给完整分支。多次刷新按事务提交顺序提供 `{"views":[…]}`。重组后从共同锚点导出替换分支，同时保留旧视图和冲正记录。
5. [journal.csv](sample/merchant/journal.csv) 的表头为 `view,chain_id,token,block_hash,tx_hash,log_index,order_id,delta`。每次只列新提交的有符号增量，冲正使用旧事件标识。[balances.csv](sample/merchant/balances.csv) 的表头为 `view,order_id,balance`，每次列出每单实际存储的余额。`view` 从零开始。编号用无符号十进制整数，金额用普通十进制文本，最多六位小数。最小单位金额应在有符号 64 位范围内，避免浮点数。

采用[参考 SQLite 表结构](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/scripts/export_sqlite.py)时，可按提交顺序导出隔离的只读备份。以下命令向新目录写入四个商户文件，同时核对后一次备份是否保留此前的完整账务前缀。

```sh
python3 -BS ../lean-stablecoin-ledger/scripts/export_sqlite.py \
  policy.json views.json "$work/merchant" cut0.sqlite cut1.sqlite
```

也可以对样例保存的 RPC 响应运行[只读采集器](../rpc)。采集请求列出交易哈希和区块边界。这里使用单次商户观察。

```sh
python3 -BS -m integrations.rpc plan integrations/credit/sample --out "$work/request"
python3 -BS -m integrations.rpc capture "$work/request" \
  --recorded integrations/credit/sample --out "$work/export"
python3 -BS -m integrations.credit.run --root .. --input "$work/export" --out "$work/recheck"
```

## 用 Iris 归档核对无 Hook 订单

`iris/` 目录可选。一旦提供，本次核验必须通过归档检查。[离线样例](sample-iris)包含两笔 FiatToken 普通 `depositForBurn`、一次待确认轮询和两次完成响应。第一条命令直接核验完整样例。后面的命令用[只读采集器](../iris)把已有响应保存为编号文件再核验。

```sh
example=integrations/credit/sample-iris
python3 -BS -m integrations.credit.run --root .. --input "$example" --out "$work/iris-review"
mkdir "$work/collected"
cp -R "$example/bridge" "$example/merchant" "$work/collected"
python3 -BS -m integrations.iris "$example/iris/registration.json" "$example/iris/orders.json" \
  "$work/collected/iris" --archive "$example/iris/responses"
python3 -BS -m integrations.credit.run --root .. --input "$work/collected" --out "$work/checked"
```

采用 [CCTP Iris 格式](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.zh-CN.md)。`registration.json` 固定路由和区块深度，不带 `links`。`orders.json` 独立记录订单、源交易哈希、存款人、手续费上限、受益人、净应收额、链 ID 和代币。`responses/manifest.json` 按顺序列出每次 GET 的来源域路径、交易哈希、HTTP 状态和响应文件名。另附各次原始 JSON 响应，最多 64 次查询，含清单合计不超过 4 MiB。文件名使用字母或数字开头的简单 ASCII 名称，以 `.json` 结尾。请勿放入鉴权材料。

入口在同一份源链、目标链和桥侧账本字节上重新运行 `lean-cctp/scripts/iris.py`，核对每个归档文件的摘要。归档生成的部署配置必须与桥侧配置一致，包括有序的订单关联表。JSON 排版和地址大小写不影响核验。[IrisRelease](Iris.lean) 还要求整个类型化 RPC 窗口相等。`CreditBatch.everyIrisOrder` 证明同一笔源订单、目标调用实际使用的完整消息及证明字节、铸币和商户入账相互对应。`details.local.iris.matched` 的行列分别对应 `completedResponses` 和 `destinationTransactions`。重复的已完成查询不会增加入账笔数。

错单、目标调用未使用归档中的消息与证明组合、部署配置冲突，都会阻止放行。缺少最终响应或最后一次查询仍待确认时整批暂缓。格式错误的归档视为无效输入。上述路径均不返回 `credits`。仅在使用独立订单关联表或 Hook 作为证据时省略 `iris/`。普通 RPC 采集器只覆盖链侧文件，需要 Iris 审核时请在封存批次前补齐归档。演练响应来自隔离的本地调用，HTTP 来源、时间顺序与完整性需要独立保证。

## 证书具体保证什么

### 同一笔交易的两侧观测

[共享回执检查](Receipts.lean)覆盖所有视图中具有相同 `(chainId, blockHash, transactionHash)` 的记录，包括已回退分支。Lean 从商户区块头的全部交易位置和桥侧调用推导必需的覆盖集合。[导入器](receipts.py)逐笔保留商户回执状态和完整有序日志，包括交易位置、区块内序号、移除标志、合约地址、主题、数据长度和全部字节。若已提供，还会核对回执的发送方和接收方，以及交易的发送方、接收方、转账值和输入。`CreditBatch.coverage` 将重新生成的商户投影和每笔交易的日志总数同账务证据核对。`everyShared` 证明每笔重叠回执与桥侧观测一致，稀疏模式也须满足。

对照组把商户两份回执都截断到受益人 Transfer。各单余额和 2,000,000 总额保持不变。商户侧投影收录了它收到的全部两条日志，因此本地 `allReceipts` 仍为真。桥侧两份回执分别有三条和四条日志。联合核验返回 1 并证明 `¬ Agrees`。`details.sharedReceipts` 给出两侧日志数、状态、元数据和 `firstDifferentLog`。该字段是交易内从零开始的首个差异位置，日志序列相等时为 −1。事件的区块全局 `logIndex` 另行核对。此检查能识别提交材料中的矛盾。双方同时遗漏的内容仍受导出完整性和桥侧已支持事件列表限制。

[联合证明](Binding.lean)使用本次重新生成并验证的两侧证据。`CreditBatch.everyBurn` 对每笔源链销毁同时给出桥侧铸币位置、链上余额观测、商户侧同一笔成功回执中的零地址至受益人 Transfer、对应订单、手续费上限和该订单在该事件上的符号净额。桥侧还核对订单号、nonce、净额、最高费用、接收合约、代币、消息、执行终局性字段和分支证据。两侧同一区块哈希的高度、父哈希和交易顺序必须一致，重叠的期初及期末余额读取也必须一致。

同一证明还给出源链的 MessageSent 和 DepositForBurn，以及包含受益人 Transfer 的目标调用中的 MintAndWithdraw 和 MessageReceived。`CreditBatch.consumed` 逐笔核对对外输出的五个字段，包括来源域和完整 nonce。`everyCredit` 从每条输出反向证明存在源链销毁及对应的商户入账。`uniqueKeys` 排除已通过窗口内重复的 nonce 标识和转账标识。

[EveryCut](Contract.lean)证明任意一次提交后、任意订单子集在每个被跟踪事件上的累计净额。`Reviewed.change` 给出任意两次提交间的有符号差额。`Reviewed.reversal` 要求已符合入账条件的事件消失时对该事件足额冲正。账本对齐时，销毁总额等于商户净入账、商户分支待确认金额和费用之和。放行时待确认金额为零。

桥侧按后继区块数计数。商户确认数包含交易所在区块。最新商户分支必须**同时满足两套门槛**。即使商户账面已经全额入账，链头回退也可能触发暂缓。可查看 `bridgeDepthMet`。存在矛盾时证书给出 `¬ Release`，能定位订单时另给 `orderWithheld`。账目一致但仍须等待时给出对账证明和 `withheld`。缺少 RPC 证据时可能返回 3 且没有证书。任一侧能证明本地错误时已足以拒绝。

报告的数值表和判断标记从 Lean 回读，再由内核归约复核。新证书通过 `--trust=0` 编译、定理依赖审计和 `leanchecker` 重放。复核流程通过输入摘要绑定原始字节。只执行本次重新生成的证明。证书包含交易和业务数据，应妥善保管。

**信任边界。** 部署配置、订单映射、RPC 观测、分支选择和 SQL 快照的真实性由提交方保证，解析和导出程序属于信任边界。商户窗口超过 128 份回执或 512 条日志时，导入器扫描全部数据，Lean 保留关注事件、交易哈希顺序和每笔交易日志数。`details.local.merchant.coverage` 给出已扫描和进入内核的数据量。`allReceipts = false` 时，关注事件是否选全依赖导入器。证明核对给定材料的内部一致性，不认证 RPC、签名、状态树包含关系、共识终局性、窗口外完整性或未来执行。中转钱包、共用收款地址、分期到账和退款超出此直接铸币方案的范围。

## 重采与回归

```sh
python3 -BS -m integrations.credit.capture --root .. --out "$work/cases"
python3 -BS -m integrations.credit.check --root ..
```

离线生成器使用固定的 RPC 记录和新提交的 SQLite 数据。若要在内存中重新部署，请准备 Node 24、npm 和 Git。以下第一行联网获取公开依赖源码。演练不连接公共 RPC，无需提供外部密钥或真实资金。

```sh
(cd ../lean-cctp && npm ci --ignore-scripts --no-audit --no-fund && ./scripts/fetch.sh)
python3 -BS -m integrations.credit.capture --root .. --live --out "$work/live"
python3 -BS -m integrations.credit.check --root .. --live
```

[演练程序](capture.mjs)使用子仓锁定的 Circle V2 合约、Ganache 和公开的合成测试向量。普通转账路径还运行 FiatTokenV2_2 实现及代理。[导出程序](capture.py)读取实际提交后的 SQLite 备份。实时重采测试逐字节比对 15 组共有案例，另测三组繁忙区块。

| `cases/` 或 `live/` 下的目录 | 预期结果 |
|---|---|
| `accepted`、`fiat` | 两组均通过。带钩子的测试代币和普通 FiatToken 在单交易区块内的受益人日志序号分别为 0、1。 |
| `iris`、`iris-swapped` | 同一份 Iris 观测在订单对应正确时通过，登记受益人对调时拒绝。 |
| `reassigned`、`transaction`、`block`、`chain`、`token` | 两侧单独通过。联合拒绝地址对调、替换交易、同一交易重新打包、错链或错币。商户总额均保持 2,000,000。 |
| `wrong-sql` | 拒绝仅按金额分配同额到账的 SQLite 记账程序。 |
| `partial`、`unconfirmed`、`rollback` | 暂缓。已入账金额分别为 1,000,000、零、零。旧分支撤回时必须冲正。 |
| `restored` | 三次变动分别为 +2,000,000、−2,000,000、+2,000,000，恢复后每笔有效事件仅净入账一次。 |
| `receded` | 两侧单独通过。商户链头少了一个空的后继区块，订单 4101 不满足桥侧确认要求，联合暂缓。 |
| `busy`、`busy-offset`、`busy-local`，仅重采 | 依次通过、反驳和输入无效，具体观测见下文。 |

固定版本 Ganache 7.9.2 的本地演练在同一区块的铸币前执行 128 次 ERC-20 授权。对同一笔 Transfer，`eth_getTransactionReceipt` 返回交易内序号 0，`eth_getLogs` 返回区块序号 128。演练程序按顺序核对每条日志的其他字段后采用区块观测。完整视图含 130 份回执、135 条日志，商户稀疏投影保留两笔相关 Transfer 的真实位置。联合证明另保留这两笔调用的全部七条日志，能检出变长事件中单个字节的变化。桥侧使用 0、商户使用 128 时两侧单独通过，联合指出订单 4102 不匹配。把每笔交易内的重复序号交给完整商户区块导入器时返回 2。客户入口不会自动改写提交的日志序号。这些结论只来自隔离演练，不涉及线上桥部署。

## 识别跨批次重复消费

在锁定版本的工作区中，可以把上述离线样例的首次到账历史和重组恢复历史分别作为结算请求。两份输入摘要不同，单独核验都通过，但对应相同的两笔经济入账。批量审核预期返回 1，列出两处 nonce 重用和两处转账重用。实际重组后复核同一批款项时，应只提交一次包含恢复过程的完整历史。

```sh
mkdir "$work/inputs"
cp -R "$work/cases/accepted" "$work/inputs/first"
cp -R "$work/cases/restored" "$work/inputs/restored"
cat > "$work/plan.json" <<'JSON'
{"schema":1,"cases":[{"id":"first","direction":"credit"},{"id":"restored","direction":"credit"}]}
JSON
python3 -BS -m factory.acceptance seal "$work/plan.json" --out "$work/sealed.json"
python3 -BS -m factory.acceptance batch "$work/sealed.json" --root .. --out "$work/repeated"
```
