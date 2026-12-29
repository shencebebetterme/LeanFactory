# 两份记录都通过了，能把订单归到哪笔交易？

[English](settlement.md) · [Lean 证明](SettlementLink.lean) · [钱包输入](delivery-wallet.json) · [验证结果](../evidence/settlement.json) · [项目黄页](../README.zh-CN.md)

订单 42 的付款为 101，退款为 9。支付和退款加起来恰好用完托管的 110。钱包也确认了三次调用。但若钱包把交付调用里的订单号写成 43，两个单独的检查器仍然会通过。**把调用和订单放在一起核对，才能看到两份记录说的是不同的交付。**

## 沿着一笔付款找到调用

1. [订单](../PROJECTS.md#lean-erc7683)中的求解器地址以 `dd` 结尾，交付前选定的收款地址以 `cc` 结尾。在链 10 上，它为受益人交付 1,000 个单位。另一条链上的托管合约向选定地址支付 101，退给下单人 9。两种资产分别记账。
2. [钱包](../PROJECTS.md#lean-wallet-calls)确认了编号 0、1、2 的三次调用。前两次共用一张回执，区块内交易序号为 5。第三次属于序号 6 的交易。批次中的调用序号和区块内的交易序号分别从零计数。
3. 本例检查链、发送者、合约地址、原生币金额为零，以及完整的 `deliver(uint256,address,uint256,address)` 调用数据。四个参数是订单号、受益人、交付数量和收款人。恰好调用 1 符合条件。钱包日志把它归入第一笔交易。

| 改动 | 钱包已确认 | 订单通过 | 候选调用 | 联合结果 |
|---|---|---|---|---|
| 原始示例 | 是 | 是 | 1 | 第一笔交易 |
| 将调用 1 和 2 调换 | 是 | 是 | 2 | 第二笔交易 |
| 把交付调用再放入位置 0 | 是 | 是 | 0 和 1 | 同一回执，无法唯一归属 |
| 把交付调用再放入位置 2 | 是 | 是 | 1 和 2 | 两张回执，无法唯一归属 |
| 将订单号从 42 改成 43 | 是 | 是 | 无 | 无匹配 |
| 仅改托管付款的收款人 | 是 | 否 | 1 | 订单无效 |
| 只保留等待中的状态 | 否 | 是 | 1 | 没有最终确认 |

[测试程序](../factory/settlement.py)重放 17 组记录，另对交付调用的 132 个字节分别翻转最低位，共 132 次。每次两份记录都单独通过，联合检查都不产生匹配。订单号 42 到 43 是其中一次。

## 定理与假设

[`located`](SettlementLink.lean) 证明命中的调用位置唯一，并且只有一条成功的日志记录包含这个位置。[`locate_singleton`](SettlementLink.lean) 证明已确认且候选唯一时一定能取得交易哈希。[`paid_delivery`](SettlementLink.lean) 同时给出履约条件、付款范围、托管守恒和回执归属。[`paid_address_in_calldata`](SettlementLink.lean) 进一步证明，匹配到的调用数据最后一个参数等于实际收款地址。

这里采用 [EIP-5792](https://eips.ethereum.org/EIPS/eip-5792) 批量调用记录和 [ERC-7683](https://ercs.ethereum.org/ERCS/erc-7683) resolver 的一种单次交付协议。要求唯一候选是本例的对账策略。过期、交付中止并完成退款的订单可以合法关闭，也没有已付款的交付可供匹配。

钱包输入是按项目样例编写的合成日志。交付参数来自锁定的 `lean-erc7683/examples/filled.json`。钱包侧的日志归属、交付是否真实发生和两条链上的最终性都依赖外部证据。两份记录中相同的数据也可能来自不同时间的重复调用。这个检查只证明记录间的一致性，没有连接钱包或发送交易。

## 本地运行

在总仓库根目录使用 Lean 4.35.0 和 Python 3.11 以上版本。输出文件须为新文件。

```sh
python3 factory.py --root ../work clone --https lean-wallet-calls lean-erc7683
python3 -m factory.settlement --root ../work --out ../settlement-run.json
cmp evidence/settlement.json ../settlement-run.json
```

构建后也可以只检查一对 JSON，或依次传入多对文件。

```sh
./scripts/settlement.sh ../work examples/delivery-wallet.json ../work/lean-erc7683/examples/filled.json
```

每对输入输出一行 JSON。`confirmed` 和 `accepted` 分别表示钱包确认和订单通过，`candidates` 列出符合调用字段的位置。`match` 给出唯一的调用序号和交易哈希，无法归属时为 `null`。读取或解析失败会以非零状态退出。
