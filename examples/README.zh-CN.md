# 一个字节怎样改变专家路由

[English](README.md) · [完整记录](../evidence/handoff.json) · [训练重放](training.zh-CN.md) · [13 个工业案例](industrial.zh-CN.md)

设四个输入字节是 a、b、c、d，令 s = a + b。[示例路由器](router.json) 对三个专家的打分依次是 127s、64s + c 和 d。最高分获选，同分时选编号较小的专家。

当 a = b = 255 时，专家 0 的参考分数是 64,770。若先将一对乘积之和限制到有符号 16 位范围，得分只剩 32,767。此时 c = 127 恰好让专家 1 追平，c 加一就会让专家 1 反超。参考路径仍选专家 0。

修复把 127 拆成 64 和 63。两次配对计算的结果分别不超过 32,640 和 32,130，再用宽位整数相加就能保留准确结果。

## 复现

从总仓库根目录执行。需要锁定版本的 Lean、Bash、Git 和 Python 3.11 以上。输出目录须为新目录。

```sh
python3 factory.py --root ../work clone lean-mxfp4-convert lean-dlpack lean-quant-audit lean-moe-routing
python3 -m factory.handoff --root ../work --out ../case
cmp evidence/handoff.json ../case/report.json
```

若四个仓库已在同级目录且版本一致，可直接执行 `python3 -m factory.handoff`。程序会构建依赖并在临时目录中复核。只看最小证明时，执行 `lean examples/Handoff.lean` 即可。克隆后无需联网、下载模型或安装第三方 Python 包。

## 反例有多少

[Handoff.lean](Handoff.lean) 给出了完整条件。s = 509 且 c ≥ 192，或 s = 510 且 c ≥ 128。两种情况下 d 都可以任取。和为 509 的有两对有序输入，和为 510 的只有一对，因此反例数是 (2 × 64 + 128) × 256 = 65,536。

`Handoff.enumerated` 为每个反例给出唯一的 `Fin 65536` 编号，正向和反向映射都有证明。**1/65,536** 是这个路由器在固定配对顺序下，全部 256⁴ 个输入中选错专家的比例。它不能预测线上请求的出错频率。

[五条输入](inputs.json) 中，第 2、3 条都从专家 0 切到了专家 1。固定专家探针向量和单位门控系数后，输出由 15627/32 变为 −23022/32。修复后五条输入全部与参考值一致。完整数字见[逐行对照表](README.md#five-recorded-tokens)。

## 没被选中的响应也可能是错的

第一个 token 选中 E0。只把这个 token 对应的 E2 响应加 **1/32**，被选中的分数、工作节点读数、合并输出都不变。单独的分发检查仍然通过。联合检查还要求整张响应表与给定权重对应，因而能发现这个差异。[`Replay.unobserved`](Replay.lean) 证明了两种判定，输出目录中的 `Dispatch.json` 和 `Unobserved.json` 可直接对比。`Replay.reported` 将记录中的最终输出与转换后的仿射计算相连。

## 证明与实测的分界

- [Bridge.lean](Bridge.lean) 直接使用部署内核与 MoE 库证明上述得分和选择规则。对任意支持的形状，分块缩放数据的 DLPack 地址合法且与转换器一致。三个专家时，修复后的选择、仿射结果和有效缩放字节均与源数据一致。
- [Batch.lean](Batch.lean) 允许修复后的每次点积独立置换。任意长度批次、固定整数门控系数、逐 token 输入向量下，只要分发网格通过检查，允许槽位重排和留空，合并输出都与参考计算相同。
- [Checkpoint.lean](Checkpoint.lean) 从 FP4 编码、E8M0 缩放和 BF16 偏置构造样例。内核对交错布局的第 3 行（从零开始）和 `x[k] = k % 251 − 125` 求值，证明仿射输出变化的充要条件。表中的单位为 1/32，相当于转换库中的 2¹²⁸ 个最小单位。
- [联测程序](../factory/handoff.py) 检查 2,880 个有效系数与 90 个缩放地址，用有理数独立计算仿射值，并与 [Lean 生成器](Emit.lean) 逐字节比对六个字段及填充区。程序还检验两个拒绝场景，分别是翻转目标缩放字段偏移 24 的最低位和沿用旧分发表。
- [Replay.lean](Replay.lean) 导入四份生成的证书，核对修复方案、DLPack 视图、错误字节和分发网格。`Replay.final_values` 用转换后的实际仿射计算替换传给分发器的响应表。[脚本](../scripts/bridge.sh) 审计公理依赖并用 `leanchecker` 重放全部九个模块。

定理从有类型的输入开始，采用精确算术。文件解析、系统读写、编译器、实际硬件与后端选择、浮点累加、完整模型推理均在证明范围之外。工作节点响应及分发记录由本地实验生成。

## 实际替换证书

四仓库复现结束后，在总仓库运行 `./scripts/substitute.sh ../work ../case`。脚本用改过的记录导出一份能独立通过的 Lean 证书，再把它放入临时目录中替换原来的证书。只有联合证明在 `Replay.input_tables` 拒绝响应表时，测试才会通过。缺少工具或其他 Lean 报错都会让测试失败。
