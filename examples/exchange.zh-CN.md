# 收发数据完全相同，专家结果还会错吗？

[English](exchange.md) · [Lean 证明](Exchange.lean) · [验证记录](../evidence/exchange.json)

两个 CPU 进程为四个 token 各选两个专家，共派发八项任务。第一次 Gloo AllToAll 传递任务编号，第二次反向传回整数结果。进程 1 只向进程 0 返回一个结果。它在发送端的下标是 0，在接收端排在三个本地结果后面，下标是 3。

| 发送值 | 接收值 | 通信检查 | 专家检查 |
|---:|---:|---|---|
| −6 | −6 | 通过 | 通过，合并输出为 `[-16, 18, -11, -18]` |
| −6 | −5 | 第 1 轮从进程 1 到进程 0 的传输失败 | 拒绝 |
| −5 | −5 | 通过 | 拒绝 |

后两行是人为修改的反例。两端一起改时，每个元素仍满足收发相等。[专家检查器](../PROJECTS.md#lean-moe-routing)会根据路由输入和给定的稠密响应表独立重建预期结果，因此还能发现错误。

[联测脚本](../factory/exchange.py)将每份记录同时交给专家与[通信检查器](../PROJECTS.md#lean-collectives)，把六份证书放入独立命名空间，编译后做公理审计并运行 `leanchecker`。[联合证明](Exchange.lean)把同一份专家记录映射到通信模型，证明逐元素交付、逆置换和单进程加权和的一致性。两种反例都保留原始路由输入。

模型假定采集忠实、专家响应表可信、进程编号从零连续递增，整数计算在传输范围内精确。未证明通信一定完成、网络实现正确、浮点内核或专家模型本身正确。

从总仓库执行，工作区和输出文件使用新路径。

```sh
python3 factory.py --root ../work clone --https parallel
python3 -m factory.exchange --root ../work --out ../exchange.json
cmp evidence/exchange.json ../exchange.json
```
