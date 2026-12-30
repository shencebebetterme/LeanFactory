# 多个后端是否交付了同一版模型

[English](README.md) · [Lean 覆盖定理](Replicas.lean) · [vLLM 生成](../engine/README.zh-CN.md) · [TP 与缓存](../serving/README.zh-CN.md) · [发布审批](../ACCEPTANCE.zh-CN.md)

用一个发布单核对**同一个模型、两个版本、所有声明的层**。每个版本每层的 gate/up 投影在原生 vLLM CPU 生成和每组张量并行部署中必须相同。只要漏掉一层，即使剩余摘要一致，也不会放行。各后端可用各自事先批准的提示词和缓存策略。

## 先看三个可独立复验的结果

从 LeanFactory 根目录执行。使用同级锁定的 `lean-weight-sync` 和 `lean-kv-cache`。若只有总仓，先在[验收手册](../ACCEPTANCE.zh-CN.md)中准备 `setup rollout`。离线复验只需要项目工具链，样例无须下载模型。

```sh
set -eu
root=..
w=$(mktemp -d)
for k in matched collision gap; do
  python3 -BS -m integrations.replicas.demo --case "$k" --out "$w/$k"
  rc=0
  python3 -BS -m factory.acceptance rollout "$w/$k" --root "$root" --out "$w/$k-report" || rc=$?
  if [ "$k" = matched ]; then test "$rc" -eq 0; else test "$rc" -eq 1; fi
done
printf '%s\n' "$w/collision-report/report.html"
```

| 案例 | 两侧实际执行 | 结论 |
|---|---|---|
| `matched` | 同一初始模型和候选检查点，分别跑完整生成以及两进程 Gloo 交接、前向、KV 读写与调度重放。每侧检查 65,536 个 BF16 字。 | 两版各两层，发布四份标识。 |
| `collision` | TP 端从同一初始模型独立做一次 SGD 更新，再把它标为 42。原生端仍使用原定的第二版。 | 两侧各自通过，联合拒绝。版本 42 的第 0 和 1 层摘要不同。 |
| `gap` | 重用正确采集物，把审批要求调成三层。 | 两侧各自通过且共同键没有冲突。版本 41 的层 2 缺失，联合拒绝。 |

在 `report.html` 里点“各后端报告”查看版本、物理页、缓存命中和独立冷启动对照。每一份子报告都会重建。`proofs/Match.lean` 在新的批次证明上实例化 `everyLayer` 和 `everyBackend`，或给出 `denied`。同一层和版本的标识只交给登记库一次。

## 替换为真实系统

1. 用[完整生成采集器](../engine/README.zh-CN.md)获取 `native`，再按[TP 交接说明](../serving/README.zh-CN.md)得到 `tp_reset` 和可选的 `tp_salt`。每个目录需保留完整原始输入。使用相同模型 ID、层号和版本。`--serving` 可给一到七次，每个标签唯一。采集与组包都不需要生产发布权限。
2. 按发布单上的层数和版本组包。下方采用 30 层公开模型参数。使用自有模型时更换标识、层数和版本。分别审核 `runs/native/scheduler/vllm.json` 和各 TP 组的 `fleet.json`、`vllm.json`，在独立环境保管审批摘要。组包输出的 `replicas.json` 包含这些文件的字节摘要。可用 `--expect-order` 在组包时核对已审批的 `replicas.json`。
3. 在批量验收中用 `intent` 与 `seal` 分别固定审批和采集物。超过 1 GiB 的案例用 `--max-input-gib`。每个子组上限为 1 GiB。下面三组输入合计约 1.2 GiB。

```sh
python3 -BS -m integrations.replicas.pack --model HF/SmolLM2-135M --layers 30 --versions 41 42 \
  --native "$native" --serving tp-reset "$tp_reset" --serving tp-salt "$tp_salt" --out "$w/all"
python3 -BS -m factory.acceptance rollout "$w/all" --root "$root" --max-input-gib 2 --out "$w/review"
python3 -BS -m factory.acceptance rollout "$w/all" --root "$root" --max-input-gib 2 --verify "$w/review"
```

在 30 层实测中，原生生成、三进程清缓存切换和三进程按版本隔离三侧各检查 106,168,320 个 BF16 字。60 个逐层版本标识完全相同。实测不要求各路径的提示词、logits 或物理块号相同。每组内部的请求和缓存对应关系由其单项证明负责。模型其余参数、受信的运行时采集器和未观测的线上请求不在此结论范围内。名称不同也不能证明它们来自物理独立的机器。

`python3 -BS -m integrations.replicas.check --root ..` 复验三个结果、缺测与审批文件变化。加 `--live` 从固定种子重新跑三份原生及双进程采集，逐字节比较归档。实采依赖[两个 CPU 环境](../pretrained/README.zh-CN.md)。故障控制仅在隔离环境中使用。
