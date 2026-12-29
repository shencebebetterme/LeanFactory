# 哪些方向值得继续投入

[项目索引](PROJECTS.md) · [跨项目实验](examples/README.zh-CN.md)

本次排序看三个问题。使用者能否交出真实文件或执行记录？失败时能否指出具体字节、坐标、配对或事件？最接近的公开工作是否已经证明相同输入、相同边界和相同结论？

2026 年 12 月 29 日核对了上游文档、公开仓库和论文。检索词包括 DLPack、MXFP4、VPMADDUBSW、MoE routing capacity、ERC-7887、x402 和 Lean。搜索能确认有相邻工作，无法排除其他项目、未公开实现或不同命名。下表的优先级是项目判断，不代表市场份额或首创声明。

## 优先做深

| 顺序 | 公开工作已涉及什么 | 这里可以实际验证什么 | 下一步怎样判断有价值 |
|---|---|---|---|
| 1 · [模型转换](https://github.com/shencebebetterme/lean-model-conversion) | [Transformers](https://huggingface.co/docs/transformers/quantization/mxfp4) 已支持 GPT-OSS 的 MXFP4 专家层，[cuBLAS](https://docs.nvidia.com/cuda/cublas/index.html) 描述了 128×4 缩放布局。[已有 Lean 证明](https://github.com/BIOSxDELIRIUM/mxfp4-silicon-proof) 涉及 FP4 算术。 | 校验交错 gate/up 到拆分布局的每个有效字节和填充。对于有限 BF16 向量，精确仿射值一致。目标格式是本项目定义的转换格式。 | 找独立转换器，对同一专家导出数据。先比较还原后的逻辑索引，再对首个分歧生成 Lean 证书。若对方布局不同，明确写出地址映射。 |
| 2 · [DLPack](https://github.com/shencebebetterme/lean-dlpack) | [Tensorlayouts](https://github.com/Nielius/Tensorlayouts) 证明视图可合并的条件。[DLPack 规范](https://dmlc.github.io/dlpack/latest/python_spec.html) 另有消费与释放义务。 | 同时核对分配范围、负步长切片和轴置换后的逐元素地址，并单独检查一个胶囊的生命周期。 | 增加第二个真实 CPU 消费者。让同一组有界视图在两套实现间往返，保留不一致时的首个坐标或事件。需由宿主提供可信容量。 |
| 3 · [部署审计](https://github.com/shencebebetterme/lean-deployment-audit) | [ONNX Runtime](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html) 说明了部分 x86 路径的 U8S8 饱和问题及缩小范围等缓解方式。[现有量化项目](https://github.com/shencebebetterme/lean-quantization) 已有模型测量与图修复。 | 证明固定整数权重对任意配对顺序是否安全。核对写回的两路操作数，并证明残差绝对值之和最小。该目标不等价于最少访存或最快执行。 | 优先比较相同输入、相同后端下的吞吐与额外内存，并检查融合之后的操作数是否仍满足证书前提。 |
| 4 · [MoE](https://github.com/shencebebetterme/lean-moe) | [moe-routing-capacity](https://github.com/KawhiQaQ/moe-routing-capacity) 已用 Lean 研究相关负载下的容量与副本分配。[CertMoE](https://arxiv.org/abs/2610.29395) 研究带路由的平滑认证。 | 对一个给定批次、确定的并列规则和逐项独立整数误差，求所有允许扰动下无丢弃所需的最小统一容量。容量不足时生成实际溢出批次。 | 从真实量化投影提取逐列误差上界。对比独立误差假设与共享输入导致的相关误差，量化过度预留的槽位。 |

**最能体现组合价值的是同一条可重放反例。** [联合证明](examples/README.zh-CN.md) 把 16 位饱和、专家选择、缩放地址和仿射输出放进同一次检查。它适合解释误差怎样越过部署接口。演示只用合成路由器，真实权重的[独立实验](https://github.com/shencebebetterme/lean-model-conversion/blob/main/examples/gpt_oss.json) 限于 GPT-OSS 20B 第 0 层的专家 0。

## 在现有项目中延伸

- **[智能体支付](https://github.com/shencebebetterme/lean-agent-payments/blob/main/docs/durable.zh-CN.md)** 已有 [Tamarin 研究](https://arxiv.org/abs/2609.00060) 覆盖 x402、AP2 等协议。这里重点验证共享预算的竞争、接收端去重、确认丢失与重启恢复。演示可用 SQLite 日志在本地重放，成立条件包含日志不回滚、接收端业务与去重原子提交。
- **[异步金库](https://github.com/shencebebetterme/lean-vault-standards/blob/main/docs/cancellation.md)** [ERC-7887](https://ercs.ethereum.org/ERCS/erc-7887) 将撤销请求和领取分为不同阶段。部分履约与退款交错，是比接口签名更有用的验证对象。当前实验使用零请求 ID、1∶1 汇率和模拟托管。后续价值取决于能否找到第二份独立实现做逐步对照。
- **[微缩放](https://github.com/shencebebetterme/lean-microscaling/tree/main/Microscaling/GGML)** 用固定版本的 GGML CPU 代码检验逐块舍入，区分分开运算与显式融合乘加。继续扩展时应保留上游函数、编译选项和最早分歧的比特记录。

## 归入教学的基础方向

[TensorLean](https://github.com/TensorLean/TensorLean) 已提供 PTX 语义、内核规格和证明。[TorchLean](https://lean-dojo.github.io/TorchLean/) 涵盖张量计算与机器学习验证。[FloatLib](https://leandojo.org/floatlib.html) 支持通用浮点、低精度和分块缩放格式。已有基础工作能降低新项目从头构造算术或内核语义的必要性。

[Academy](https://github.com/shencebebetterme/lean-factory-academy) 的取舍是让每课都能单独运行，读者能改一个参数、看到具体反例，再用通用定理解释。GPU 课从 512 个地址中有 504 个错位却通过常量输入检查开始，最终证明九组二值测试足够且必要。张量课展示形状合法的轴错误，FP4 课展示两次舍入如何消掉增量。其他五课覆盖在线注意力、编译改写、集合通信、反向累积和 KV 缓存。
