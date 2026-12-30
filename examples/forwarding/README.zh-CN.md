# 在 CCTP 目标合约上完成商户支付

这组本地样例把同一次 EVM 运行中的铸造和后续转账分开记录。在 `lean-cctp` 的目标端 `LocalAsset` 上，两位收款人分别调用 `ERC20.transfer` 支付给两个新商户地址。`lean-stablecoin-ledger` 的原版 SQLite 商户程序依据这两次转账建账。两份商户账都能通过各自的 Lean 验证，只有一份能按订单号与桥接记录逐笔对上。

[English](README.md) · [联合定理](../Credit.lean) · [复验记录](../../evidence/credit.json) · [其余工业案例](../industrial.zh-CN.md)

## 运行

从本目录执行。两个参数是独立子仓的根目录。脚本会检查固定版本和已跟踪文件，使用现有的只读依赖。两个子库都应预先完成 `lake build`。

| 参数 | 固定提交 |
|---|---|
| `CCTP` | `9fd4e85d32d2a01bcb0083da1b2512a0fe117637` |
| `LEDGER` | `1074b1eae2fa5b598a7611bdb405cebb888cf927` |

```sh
CCTP=/absolute/path/to/lean-cctp
LEDGER=/absolute/path/to/lean-stablecoin-ledger
./check.sh "$CCTP" "$LEDGER"
./check.sh "$CCTP" "$LEDGER" --live
```

第一条用归档的原始转账、子库原始日志和独立 SQL 分录重建商户数据库，并比对全部输出。第二条另行运行两次本地 EVM 实验。实测 Node 24.15.0、Python 3.13.2、Lean 4.35.0。实采依赖 `lean-cctp` 的锁定 Node 依赖和已获取的合约源码。无需商户子库的 Node 依赖。脚本不会安装软件、下载合约或修改原脚本。

需要持久化新结果时，可以传入尚不存在的输出目录。

```sh
out=$(mktemp -d)
python3 -E -B -S forward.py "$CCTP" "$LEDGER" "$out/live"
python3 -E -B -S forward.py "$CCTP" "$LEDGER" "$out/replay" --recorded records
diff -ru records "$out/live"
diff -ru records "$out/replay"
```

## 实测路径

1. 原样执行 `lean-cctp/scripts/capture.mjs --raw`，检查正例的 `good.json`、`raw/good.calls.json` 和 `raw/good.journal.json` 都与基准逐字节相同。这条路径提供独立的 SQLite 桥接分录。
2. 在该子库目录通过 `node --input-type=module` 从标准输入运行 [forward.mjs](forward.mjs)，调用其原版 `scripts/evm.mjs` 的 `compile` 和 `network`。复现两笔销毁、反序铸造、过期／超费用／低确认三个拒绝控制以及两次重复提交回滚。验证此次全部桥接原始调用和步骤 1 字节一致，再用 `scripts/from_logs.py` 配合步骤 1 的原始分录独立导入，检查生成的归一化结果与子库 `examples/good.json` 字节一致。
3. 保留步骤 2 的同一个 `dst.token` 对象，分别用两位受益人作 `caller` 调用 `transfer`。核对每次唯一的 `Transfer` 日志、支付前后双方余额、费用账户和总量。只把这两次从非零付款人发出的转账交给商户。
4. [forward.py](forward.py) 直接调用商户子库的 `scripts/merchant.py`。每个样例用独立 SQLite 库，先 `initialize`，每次 `refresh` 后用 `readback` 读取真实分录与余额，再次刷新确认幂等。使用默认精确查找，不走按金额匹配的故障分支。两份样例只在建库前采用不同订单号分配。
5. 用两个子库各自的 `scripts/verify.py --write` 和 `--verify` 验证桥接正例和两份商户记录。脚本根据已记账的完整事件键查找最终合格转账，按目标链、资产、订单号、桥接受益人等于后续付款人、净额执行独立的 Python 联合对照。

## 观察值

链 ID 为 31337，代币地址为 `0x1303d5d36fec896138173b6ad694554c490e0a11`。销毁 2,000,027 个最小单位，费用 27，净到账及商户入账合计各为 2,000,000。两次转账前后供应量恒为 2,000,027，费用余额恒为 27。

| 订单 | 销毁 | 费用 | 受益人及付款人 | 商户入账地址 | 转账 |
|---|---:|---:|---|---|---:|
| 4101 | 1,000,027 | 27 | `0x22d491bde2303f2f43325b2108d26f1eaba1e32b` | `0x6666666666666666666666666666666666666666` | 1,000,000 |
| 4102 | 1,000,000 | 0 | `0xe11ba2b4d45eaed5996cd0823791e0c93114882d` | `0x7777777777777777777777777777777777777777` | 1,000,000 |

| 合成视图高度 | 付款人余额 | 商户钱包余额 | SQLite 已入账 | 本轮新增行 |
|---:|---|---|---|---:|
| 101 | [1000000,1000000] | [0,0] | 尚未刷新 | 0 |
| 102 | [0,1000000] | [1000000,0] | [0,0] | 0 |
| 103 | [0,0] | [1000000,1000000] | [1000000,0] | 1 |
| 104 | [0,0] | [1000000,1000000] | [1000000,1000000] | 1 |

[正例](records/good.json)和[负例](records/bad.json)的两个订单按相同付款人与商户地址顺序排列，负例注册时对调 4101 和 4102。两份记录只有两个 `policy.orders[].id` 及两条实际产生的 `batch[].orderId` 不同。账本核验均返回 0。逐笔联合对照时，正例零处错误，负例两处错误。[转付证据](records/forward.json)包含原始日志与余额，[对照结果](records/comparison.json)包含桥接输入摘要和错配详情。

## 本地测试假设

- 两个内存 EVM 运行实际编译的 CCTP V2 合约及六位小数测试代币。签发者是进程内临时生成的本地测试账户。
- EthereumJS `runCall` 显式提供调用人地址与执行高度。没有用户交易签名、公开链交易、外部资金或共识终局性证明。
- 商户检查从 101 后开始。两笔调用分别归到 102 与 103，104 为空的后续视图，确认深度设为 2。区块分组、父子关系、日志序号 0 和通知队列为空均为测试输入。`hash` 及 `txHash` 字段是以 `LOCAL-CCTP-` 开头、零填充至 32 字节的可读测试标识。
- ERC-20 日志没有业务订单号。订单与付款人的绑定来自应用登记。单账有效不保证跨账关联正确。Python 先独立对照，两侧的证书交给总仓的 Lean 联合定理再次核验。


## 联合定理

在总仓运行 `python3 -m factory.joins Credit --root ..`。它从归档的原始转账重建 SQLite 账本，重新签发六份证书并调用 Lean。两份商户记录的子库判定都为通过。`bad.json` 的错误发生在跨库关联。

[Credit.forwarded](../Credit.lean) 对任意已结清的账本截面给出结论。前提包括两侧各自的有效性、订单与付款人的全量对应、桥接回执不晚于商户观测锚点，以及这个截面逐订单足额。从累计净额为正推出存在一笔已满足确认深度的支付，沿其身份核对资产、金额、付款人和商户地址，最后证明按日志与按订单两种方式计算的分录净额都等于跨链净到账。`paidOrders` 将结论用到本次正例。`neitherPaid` 证明互换登记后两个订单都不能建立这种关联。

这里证明的是有记录可核对的收付对应关系。代币可替代，仅靠等额收付不能追踪具体的单个代币。调用方身份、测试链视图和记录完整性仍需外部保证。
