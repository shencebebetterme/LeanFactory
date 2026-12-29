# 复制错了一列，为什么首个输入还能通过？

[English](training.md) · [一般性证明](Training.lean) · [具体反例](TrainingCase.lean) · [数据记录](../evidence/gallery.json) · [项目黄页](../README.zh-CN.md)

把权重矩阵的第三列误从第二列复制。全部六个位置仍各写一次。输入 `[2, −1, 0]` 时，恢复后的投影得到正确的两个输出。下一个位置的输入是 `[2, −1, 1]`，第一个输出从 **−8 变成 −13/2**。检查复制计划时就能发现错误，无需等到运行这两个输入。

## 从样例看原因

1. 取 [LoRA 的 Conv1D 记录](../PROJECTS.md#lean-lora)。适配器秩为 2，缩放为 3/2。权重按转置布局存储。合并后还原成逻辑顺序，两行是 `[−7/2, −1, −5/2]` 和 `[15/2, −1/2, −1/2]`，偏置是 `[1/2, −1]`。
2. 分别保存两行。[DCP 风格复制计划](../PROJECTS.md#lean-resharding)让一个进程读取第 0、1 列，另一个读取第 2 列。把后者的两次读取都改为源列 1，仍然满足目的位置全覆盖和源地址不越界。
3. 使用[打包记录](../PROJECTS.md#lean-seq-packing)里的三个样本 `[11, 12, 13]`、`[21]`、`[31, 32]`。在样本内位置 `p` 读取投影输入 `[2, −1, p]`。这个探针只依赖位置。一般性定理允许编码器读取完整可见前缀。

| 输入词元 | 样本内位置 | 下一个目标 | 正确输出 0 | 错列输出 0 |
|---:|---:|---:|---:|---:|
| 11 | 0 | 12 | −11/2 | −11/2 |
| 12 | 1 | 13 | −8 | −13/2 |
| 13 | 2 | 忽略 | −21/2 | −15/2 |
| 21 | 0 | 忽略 | −11/2 | −11/2 |
| 31 | 0 | 32 | −11/2 | −11/2 |
| 32 | 1 | 忽略 | −8 | −13/2 |

[`first_vector_agrees`](TrainingCase.lean) 证明首个输入的两个分量都相同。[`changed_supervised_events`](TrainingCase.lean) 遍历所有六个事件，证明三个有监督的事件中，只有可见前缀为 `[11, 12]`、目标为 `13` 的事件改变了第一个输出。每到新样本，位置归零，错误列的系数也随之归零。各样本末尾仍然有投影结果，但下一词元目标已屏蔽，不会跨到下一个样本。

## 联合证明

[`gather_eq`](Training.lean) 为每个合法全局坐标找到唯一的目标分片，证明换算成局部坐标后可以读回原矩阵的值。[`resume`](Training.lean) 据此证明，在两种权重存储方向下，对任意输入和固定偏置，恢复出的合并投影与单独计算的适配器分支输出相同。

[`packed_resume`](Training.lean) 进一步证明，对移位目标和投影结果做**任意确定性的从左到右累积**，两边得到相同结果。一边使用检查过的打包记录和恢复后的权重，另一边在未合并的适配器上逐个处理原始样本。累积器可以依赖事件顺序。前提是样本、合并权重和重分片计划均通过检查，保存的缓冲区保持不变并且与候选权重的逻辑矩阵一致。写入 checkpoint 前先还原逻辑布局。

本例沿用真实 Conv1D 工件的字段和 Transformers 样本边界。两个进程的分片布局和探针为合成数据。[重放脚本](../factory/gallery.py) 逐项核对导出字段和锁定文件。文件真实性、框架解析、随机层、梯度更新和浮点执行不在这条证明内。可在 [LoRA 仓库](../PROJECTS.md#lean-lora) 运行 `lake exe lora --rounding` 查看 binary16 反例。

## 复现

准备 Lean 4.35.0 和 Python 3.11 以上。在总仓库根目录执行以下命令。

```sh
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

完整重放黄页时，再克隆其余三个交互案例的依赖。

```sh
python3 factory.py --root ../work clone --https lean-wallet-calls lean-stablehlo lean-quantization
python3 -m factory.gallery --root ../work --out ../gallery-run.json
cmp evidence/gallery.json ../gallery-run.json
```

脚本编译两个训练证明模块，审计传递公理依赖并执行 `leanchecker`。[结果导出程序](EmitDirectory.lean) 还读取钱包日志，计算 StableHLO 与 INT8 案例。浏览器只切换已记录的结果，不在本地页面里运行 Lean。
