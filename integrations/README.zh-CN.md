# 从训练权重和钱包回执核对实际结果

[English](README.md) · [项目黄页](../README.zh-CN.md) · [逐项结果](../evidence/implementation.json)

**[接入自有系统](ACCEPTANCE.zh-CN.md)** 可从[模型服务](serving/README.zh-CN.md)、[Iceberg](iceberg/README.zh-CN.md) 或[跨链入账](rpc/README.zh-CN.md)中选一项，跨批防重见[历史登记](REGISTRY.zh-CN.md)。下文保留早期训练和钱包联合实验。

两份记录可以各自通过检查，放在一起却互相矛盾。这里用小规模合成输入运行真实框架，保留可执行反例，并在 Lean 中证明拒绝这些反例的依据。

## 离线复查

在总仓库根目录准备 Git、Bash、Python 3.11 以上版本、C 编译器和 [Lean 4.35.0](../lean-toolchain)。选择新的报告路径。装好工具链后，只有第一条命令需要访问 GitHub。

```sh
python3 factory.py --root ../work clone --https replay
python3 factory.py --root ../work demo replay
python3 -m factory.implementation --root ../work --out ../replayed.json
cmp evidence/implementation.json ../replayed.json
```

[验证脚本](../scripts/implementation.sh)编译跨仓库证明，从样例生成四个 Lean 模块，默认对九个新增模块进行公理审计，再逐个交给 `leanchecker` 复查。[重放程序](../factory/implementation.py)调用六个项目的命令行工具，核验反例、数值和文件摘要。无需下载模型、安装机器学习框架或启动区块链节点。

## 恢复的是哪个适配器

两份 LoRA 适配器 A 和 B 使用相同的基座权重、秩 2 和缩放系数 3/2。它们只在第一个低秩因子的第 0 行第 2 列不同，合并后输出层的 64 个权重中有 **14 处不同**。探针 `[1, -2, 0, 1]` 得到的输出完全相同。改用 `[0, 0, 1, 0]`，两边第一个输出分别为 **−17/32** 和 **19/32**。[具体证明](../examples/ResumeCases.lean)由内核直接核对这两项结果。

1. [PEFT](https://huggingface.co/docs/peft/en/developer_guides/checkpoint) 保存适配器并合并到线性层。[Hub](https://huggingface.co/docs/huggingface_hub/v1.6.0/en/package_reference/serialization) 导出索引和两份 safetensors 分片。SafeTensors 和 Reshard 分别核对索引。[PyTorch DCP](https://docs.pytorch.org/docs/2.10/distributed.checkpoint.html) 用两个 CPU 进程按行切分输出层，复制最后一层归一化向量，跳过整数步数标记。每份 checkpoint 核对 68 个不同元素，含副本共 72 次观测。
2. [TRL](https://huggingface.co/docs/trl/v0.26.2/en/sft_trainer) 把 5 条样本打包。检查注意力可见范围、标签移位、回答和助手掩码后，让微型 Llama 使用恢复的权重。未合并的 PEFT 分支则读取逐样本运行得到的隐藏状态。[独立验证程序](../factory/observed.py)重新计算 logits 和 7 个有效位置的平均交叉熵。
3. 第二批分成四个微批次，有效目标数依次为 **2、4、3、0**。两个 Gloo 进程各读取本地记录，再集合通信拼回输出层。累积两步，每个微批次的总损失先乘 **2/9**，之后 DDP 平均梯度。两份模型各有 12 个参数张量，逐个和独立运行的梯度比对。离线时还会从隐藏状态和交叉熵的导数重新计算输出层梯度。

| CPU 实测 | A | B |
|---|---:|---:|
| 第一批平均损失 | 3.1209476 | 3.9842644 |
| PEFT 与 Llama 的最大 logit 绝对差 | 2.38e−7 | 4.10e−7 |
| 第二批平均损失 | 2.8694501 | 3.7616284 |
| DDP 与逐样本运行的最大梯度绝对差 | 2.98e−8 | 5.96e−8 |

[ResumeSFT](../examples/ResumeSFT.lean) 找到每个元素所属的进程，读取对应的本地位模式，将有限 binary32 解释为精确有理数，逐个与指定适配器的合并结果核对。两次交叉配对都在这里被拒绝，尽管独立的合并、恢复和打包检查均通过。另有两个对照分别翻转本地数据的一位、替换候选矩阵。[CheckResume](../examples/CheckResume.lean) 直接执行定理使用的判定。

精确证明假设两次执行使用相同的确定性因果编码器和逐事件评分函数。评分可以是一个有理数梯度分量。浮点差异落在 `2e-6` 容差内是实验结果。证明范围不含自动微分、注意力内核、解析器、随机性或完整优化器恢复。微型 Llama 使用一层、一个注意力头、四维隐藏状态、大小为 16 的词表和 CPU eager 后端。只有输出层和末端归一化权重来自 DCP。

## 受益人是否收到 1000 个单位

[测试合约](wallet/Profile.sol)实现一个具体的 [ERC-7683](https://ercs.ethereum.org/ERCS/erc-7683) resolver、一个基于 [OpenZeppelin Multicall](https://github.com/OpenZeppelin/openzeppelin-contracts/blob/v5.6.1/contracts/utils/Multicall.sol) 的网关和测试代币。[viem](https://viem.sh/docs/actions/wallet/sendCalls) 向本地 EIP-1193 适配器提交两次调用，适配器发送一笔原子交易。采集状态 100、200、已上链回执及调用轨迹。三条日志对应的请求下标是 `[0, 1, 1]`。

| 目标链运行 | 请求 | 实收 | 剩余额度 | 交付检查 |
|---|---:|---:|---:|---|
| [Gateway](wallet/fixtures/full.json) | 1000 | 1000 | 0 | 通过 |
| [ShortGateway](wallet/fixtures/short.json) | 1000 | 999 | 1 | 拒绝 |

两条独立的本地链在同一地址放置不同网关实现。交易哈希相同，区块哈希不同。两份回执都显示成功，原来的调用数据检查都能匹配第 1 号请求。[EvmLink](../examples/EvmLink.lean) 进一步要求该位置存在成功的嵌套 `transferFrom`，且回执中只有一条来自交付代币的日志，内容与订单吻合。[EvmCases](../examples/EvmCases.lean) 将解析后的值交给内核，证明两份钱包记录都显示确认成功，订单履约后托管金额全部结清，少付时任何下标都无法通过。内核还核验 resolver 请求与返回值的 ABI 编码，并证明两份记录都匹配同一个调用和交易哈希。默认由 [CheckEvm](../examples/CheckEvm.lean) 执行完整 EVM 检查及 ABI 比对。另有四个**人工改动**的反例，分别改变嵌套参数、事件金额、事件归属和跟踪器日志。

仅足额记录被转交给另一条本地结算链。Solidity resolver 返回的 3840 字节与独立的 viem 样例一致。[订单](wallet/fixtures/order.json)托管 110，支付 101，退款 9。另行核验[结算日志](wallet/fixtures/origin.json)和[目标链余额](wallet/fixtures/destination.json)。将少付记录和成功订单配对只用于反例，未实际结算该记录。

实验假设采集、转发、代币行为和最终性可信。网关及交付判定属于本例的附加条件。[EIP-5792](https://eips.ethereum.org/EIPS/eip-5792) 和 ERC-7683 均未规定这套网关实现。测试用 `anvil_setCode` 在固定地址注入运行时代码，全程使用本地 IPC、临时账户、零手续费和合成代币。没有连接公链、真实钱包或跨链桥。

### 完整确认与单字节反例

[EvmEnvelope.delivery](../examples/EvmEnvelope.lean) 没有未满足的前提。默认复验两份完整确认、324 字节请求和 3,840 字节回包。读入器根据 ABI 字段宽度切分实测回包，检查拼接后能还原原字符串，再嵌入每段原始字符。Lean 将各段与应有编码逐一比较，进而证明拼接后的字符串相等。钱包与订单项目的校验器还从三份原始 JSON 分别重建证书。解析与 RPC 采集仍属可信输入。

加 `--evm-envelope` 会在临时副本中只改回包末字节，要求解析成功、内核在逐段比较处拒绝证明。完整复现默认运行这个反例，九模块报告保持一致。

```sh
python3 -m factory.implementation --root ../work --evm-envelope --out ../envelope.json
cmp evidence/implementation.json ../envelope.json
```

## 重新采集

按[环境与命令](SETUP.md)准备可选的 Python 和 Node 环境。[CPU 采集](training/cpu_capture.py)、[双进程测试](training/ddp.py)和 [Anvil 采集](wallet/capture.mjs)均写入新目录，保留原始样例。
