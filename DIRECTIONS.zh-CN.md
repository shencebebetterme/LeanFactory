# 哪些方向值得继续投入

[项目索引](PROJECTS.md) · [跨项目实验](examples/README.zh-CN.md)

**三个优先方向已有[可接入自有数据的验收工具](integrations/ACCEPTANCE.zh-CN.md)。** [权重与 KV](integrations/serving/README.zh-CN.md)可按命中追溯写请求和发布版本，[Iceberg](integrations/iceberg/README.zh-CN.md)可按文件位置核对删除语义，[跨链对账](integrations/postgres/README.zh-CN.md)可读取 PostgreSQL 快照并与独立的双链 RPC 观测比对。

**已落地的工业案例**见[13 个项目与两项联合证明](examples/industrial.zh-CN.md)。这里保留选题时的研究背景与后续验证条件。新案例可从锁定输入离线复验，也可在独立的本地环境重新采集。

本次排序看三个问题。使用者能否交出真实文件或执行记录？失败时能否指出具体字节、坐标、配对或事件？最接近的公开工作是否已经证明相同输入、相同边界和相同结论？

2026 年 12 月 29 日核对了上游文档、公开仓库和论文。检索词包括 DLPack、MXFP4、VPMADDUBSW、MoE routing capacity、ERC-7887、x402 和 Lean。搜索能确认有相邻工作，无法排除其他项目、未公开实现或不同命名。下表的优先级是项目判断，不代表市场份额或首创声明。

## 已取得的实测证据

[对照表](evidence/COMPARISONS.md)把每组的两份正例和一份负例放在一起。[审计](evidence/README.md)另列可信输入与未覆盖范围。接下来可优先缩小下面三处记录与运行时之间的差距。

- [专家通信](examples/exchange.zh-CN.md)从三次 Gloo 交换追到实际槽位的输入、权重和激活。错读可能被 ReLU 掩盖。下一步可记录浮点内核的累加次序，检查哪些整数模型下的等式仍然成立。
- [链重组](PROJECTS.md#lean-reorg)用完整区块交易列表和逐笔收据核对过滤后的日志。Ganache 同块第二笔交易的收据从 0 重新编号，扫描则从 3 开始。下一步可用独立节点核对同一高度区间，降低两份记录同时漏报的风险。
- [Parquet](PROJECTS.md#lean-parquet)已在同样扫描 11 行的两个计划里定位到漏掉的行号 3。[联合证明](examples/scan.zh-CN.md)继续追踪到 Arrow 的子项地址。即使 8 个值都正确，也能识别 4 个错写的父行。DataFusion 的叶节点和整条查询仍分别执行。下一步可用查询执行过程本身输出的行组编号核对叶节点复跑结果。

## 分片恢复、序列打包和钱包回执

这三项已经接入真实实现。[两个跨项目实验](integrations/README.zh-CN.md)分别从加载结果追到损失与梯度，从调用数据追到代币和余额。后续可优先采集能够检验当前假设的独立记录。

| 投入建议 | 现有工作和边界 | 已经能重放的失败 | 下一步值得取的证据 |
|---|---|---|---|
| 1 · [分片重组](PROJECTS.md#lean-resharding) | [PyTorch DCP](https://docs.pytorch.org/docs/2.10/distributed.checkpoint.html) 支持更换加载布局。[实测](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/docs/hugging-face.zh-CN.md)连接 Hugging Face 索引、物理位置、读取计划和本地字节。 | 交换索引中的两项文件名，加载结果依然完全相同。恢复另一份合法 LoRA 权重也能通过单次探针。CPU 随机状态差一次抽样，AdamW 检查仍通过，首步 17 个更新值全部改变。 | 选取使用同一权重别名或切片存储的真实导出，确认哪些版本允许节省重复写入，再扩展当前每个张量完整落在一个文件的约束。 |
| 2 · [序列打包](PROJECTS.md#lean-seq-packing) | [TRL](https://huggingface.co/docs/trl/v0.26.2/en/sft_trainer) 和 [Llama 记录](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/docs/SFT.zh-CN.md)已覆盖提示词和助手掩码、注意力可见范围与 DDP。 | 只增加二维全 1 掩码就使 21 个张量的梯度全部改变。分块解码漏换末层缓存时，80 个 logit 变了 40 个，10 次贪心选择仍相同。 | 用同一批次比较另一注意力后端。分别记录位置重置、掩码构造、可见范围与梯度，先判断统一的因果区间模型是否适用。 |
| 3 · [钱包批次](PROJECTS.md#lean-wallet-calls) | [EIP-5792](https://eips.ethereum.org/EIPS/eip-5792) 定义能力和批次状态。[viem 与 Anvil](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/integration/evm/README.zh-CN.md)提供调用顺序、回滚和日志数据。 | SDK 可以实际逐笔提交被本地策略禁止的重试。同一 nonce 的替换交易可保持三次成功与总数 13，却把原定给条目 9 的 3 个单位记给条目 8。 | 用另一节点独立重放相同批次，比较内部调用与事件的排序，区分 Anvil 版本约定和通用协议约束。 |
| 与训练链一起维护 · [LoRA 合并](PROJECTS.md#lean-lora) | [Grassmann-LoRA](https://github.com/inSeas0n/grassmann-lora) 研究多适配器几何，[TVA](https://github.com/Infini-AI-Lab/TVA) 处理 Triton 内核。这里按 [PEFT](https://huggingface.co/docs/peft/en/package_reference/lora) 的存储方向和缩放规则检查合并，还追踪每一行实际分派的适配器。 | 精确输出为 6147 的输入，FP16 合并与分开计算得到 6144 和 6148。混批里两行错派可以保留全部 60 个输出值。 | 记录实际导出器每一步的 dtype 和舍入位置，再选择可证明的误差界。 |
| 跟踪接口 · [意图订单](PROJECTS.md#lean-erc7683) | [ERC-7683 草案](https://ercs.ethereum.org/ERCS/erc-7683) 提供 resolver 接口。本项目选用预存资金、单次交付的具体协议。 | 两个托管池使用相同订单号时，逐单历史全部通过，仍可能重复引用同一次交付。 | 先取得第二种 resolver 的 ABI 记录，再判断哪些条件可以跨协议复用。 |
| 继续扩展 · [多资产金库](PROJECTS.md#lean-erc-vaults) | [ERC-7575](https://ercs.ethereum.org/ERCS/erc-7575) 允许多个资产入口共享份额。价值等式还依赖模型额外指定的固定正价格。 | 提取时错误地向下取整，可以用价值 10 的份额取出价值 12 的资产。 | 逐步比对另一份实现的存入、铸造、取出与赎回，价格变化和费用单独建模。 |

## 模型部署方向的优先级

| 顺序 | 公开工作已涉及什么 | 这里可以实际验证什么 | 下一步怎样判断有价值 |
|---|---|---|---|
| 1 · [模型转换](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/adf09eec983af1bf45aac797054413572ec9c729) | [Transformers](https://huggingface.co/docs/transformers/quantization/mxfp4) 已支持 GPT-OSS 的 MXFP4 专家层，[cuBLAS](https://docs.nvidia.com/cuda/cublas/index.html) 描述了 128×4 缩放布局。[已有 Lean 证明](https://github.com/BIOSxDELIRIUM/mxfp4-silicon-proof) 涉及 FP4 算术。 | 校验交错 gate/up 到拆分布局的每个有效字节和填充。对于有限 BF16 向量，精确仿射值一致。目标格式是本项目定义的转换格式。 | 找独立转换器，对同一专家导出数据。先比较还原后的逻辑索引，再对首个分歧生成 Lean 证书。若对方布局不同，明确写出地址映射。 |
| 2 · [DLPack](https://github.com/shencebebetterme/lean-dlpack/tree/0ea83bacdbf1fd0cc48133157af08f76622c1d6e) | [Tensorlayouts](https://github.com/Nielius/Tensorlayouts) 证明视图可合并的条件。[DLPack 规范](https://dmlc.github.io/dlpack/latest/python_spec.html) 另有消费与释放义务。 | 同时核对分配范围、负步长切片和轴置换后的逐元素地址，并跟踪借用视图、独立拷贝和释放回调。用视图冒充拷贝时读数完全一致。 | 增加第二个真实 CPU 消费者。让同一组有界视图在两套实现间往返，保留不一致时的首个坐标或事件。需由宿主提供可信容量。 |
| 3 · [部署审计](https://github.com/shencebebetterme/lean-quant-audit/tree/f0189bc9d044d8d8f13e84469170fe7aa7c205be) | [ONNX Runtime](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html) 说明了部分 x86 路径的 U8S8 饱和问题及缩小范围等缓解方式。[现有量化项目](https://github.com/shencebebetterme/lean-quantization/tree/a879c06724a2625516683b784b7ccac313d7aac3) 已有模型测量与图修复。 | 证明固定整数权重对任意配对顺序是否安全。核对写回的两路操作数，并证明残差绝对值之和最小。该目标不等价于最少访存或最快执行。 | 优先比较相同输入、相同后端下的吞吐与额外内存，并检查融合之后的操作数是否仍满足证书前提。 |
| 4 · [MoE](https://github.com/shencebebetterme/lean-moe-routing/tree/1dfb99c121947d89104201c2a5a2b1c347bb621e) | [moe-routing-capacity](https://github.com/KawhiQaQ/moe-routing-capacity) 已用 Lean 研究相关负载下的容量与副本分配。[CertMoE](https://arxiv.org/abs/2610.29395) 研究带路由的平滑认证。 | 对一个给定批次、确定的并列规则和逐项独立整数误差，求所有允许扰动下无丢弃所需的最小统一容量。容量不足时生成实际溢出批次。 | 从真实量化投影提取逐列误差上界。对比独立误差假设与共享输入导致的相关误差，量化过度预留的槽位。 |

**最能体现组合价值的是同一条可重放反例。** [联合证明](examples/README.zh-CN.md) 把 16 位饱和、专家选择、缩放地址和仿射输出放进同一次检查。它适合解释误差怎样越过部署接口。演示只用合成路由器，真实权重的[独立实验](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/gpt_oss.json) 限于 GPT-OSS 20B 第 0 层的专家 0。

## 在现有项目中延伸

- **[智能体支付](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/docs/durable.zh-CN.md)** 已有 [Tamarin 研究](https://arxiv.org/abs/2609.00060) 覆盖 x402、AP2 等协议。这里重点验证共享预算的竞争、接收端去重、确认丢失与重启恢复。本地两个 SQLite 库实测了六个崩溃断点。拆分接收端扣款与去重提交后，重试能让实际记账超过预留额。可信串行快照和断电后的持久性仍需单独验证。
- **[异步金库](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/docs/cancellation.md)** [ERC-7887](https://ercs.ethereum.org/ERCS/erc-7887) 将撤销请求和领取分为不同阶段。部分履约与退款交错，是比接口签名更有用的验证对象。已有 1∶1 汇率的模拟托管记录。新增 Centrifuge 与 ERC-20 对账在每资产两份额的条件下跟踪 22 个前缀，在测试托管替身中重现了重复退款。后续价值取决于能否找到第二份独立实现做逐步对照。
- **[微缩放](https://github.com/shencebebetterme/lean-microscaling/tree/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/GGML)** 用固定版本的 GGML CPU 代码检验逐块舍入，区分分开运算与显式融合乘加。继续扩展时应保留上游函数、编译选项和最早分歧的比特记录。

## 归入教学的基础方向

[TensorLean](https://github.com/TensorLean/TensorLean) 已提供 PTX 语义、内核规格和证明。[TorchLean](https://lean-dojo.github.io/TorchLean/) 涵盖张量计算与机器学习验证。[FloatLib](https://leandojo.org/floatlib.html) 支持通用浮点、低精度和分块缩放格式。已有基础工作能降低新项目从头构造算术或内核语义的必要性。

[AI Labs](https://github.com/shencebebetterme/lean-ai-labs/tree/e194a367848575ab1649397b5c38721dad634e11) 的取舍是让每课都能单独运行，读者能改一个参数、看到具体反例，再用通用定理解释。GPU 课从 512 个地址中有 504 个错位却通过常量输入检查开始，最终证明九组二值测试足够且必要。张量课展示形状合法的轴错误，FP4 课展示两次舍入如何消掉增量。其他五课覆盖在线注意力、编译改写、集合通信、反向累积和 KV 缓存。
