# 用一套发布计划验收权重、vLLM 调度与真实 KV 读写

[English](README.md) · [集成验收](../ACCEPTANCE.zh-CN.md) · [物理监测](../fleet/README.zh-CN.md) · [vLLM V1](../vllm/README.zh-CN.md) · [Lean 联合定理](Serving.lean) · [vLLM 完整生成](../engine/README.zh-CN.md) · [跨后端逐层核对](../replicas/README.zh-CN.md)

**换权重后，命中的前缀来自谁，用的是哪版参数？** 此入口把一个发布窗口的训练端矩阵、所有 TP rank 的实际交付、挂载与前向所用的矩阵、每一页的写入和复用记录，与 vLLM 调度器的独立回放放在一起核对。两个分配器的块号可以不同。对每次命中，必须能找回相同的原始写请求、位置、完整前缀和版本，且物理写、读持有同一页及其分配代次。

## 先验证接入是否正确

从主仓根目录执行。`root` 是两个[锁定子仓](../../projects.json)的父目录，准备方法见[统一入口](../ACCEPTANCE.zh-CN.md)。离线复验不需要 vLLM、PyTorch 或网络。

```sh
root=..
d=$(mktemp -d)
python3 -BS -m integrations.serving.demo --root "$root" --case reset --out "$d/good"
python3 -BS -m factory.acceptance rollout "$d/good" --root "$root" --out "$d/review"
python3 -BS -m factory.acceptance rollout "$d/good" --root "$root" --verify "$d/review"
python3 -BS -m integrations.serving.demo --root "$root" --case disagree --out "$d/mismatch"
rc=0
python3 -BS -m factory.acceptance rollout "$d/mismatch" --root "$root" --out "$d/stop" || rc=$?
test "$rc" -eq 1
cat "$d/stop/cases/rollout/proofs/Joint.lean"
```

打开 `review/report.html` 查看命中表。`stop` 的两个本地证明均通过，请求顺序、长度、命中数也完全一致。第四次请求的最后一个词元在物理执行中为 6，在独立回放中为 9。联合证明给出 `both`、`location` 和 `refuted`，分别确认两端通过、差异所在和否证结论。

| `--case` | 结果 | 先查哪里 |
|---|---|---|
| `reset`、`salt` | 0 | 两版都能找到各自的写请求。小样例中物理页 7 先后属于第 1、7 代。 |
| `stale` | 1 | 请求 102 在版本 8 命中了版本 7 请求 100 所写的块 1。 |
| `disagree` | 1 | 第 4 个请求的 `tokens` 不一致。 |
| `handoff` | 1 | 版本 8 的 rank 1 在 up 投影上交错了数据。定位到源行 4、第 1 列，编号从零起。 |
| `drift` | 1 | 请求 103 使用的 rank 1 分片摘要与挂载时不同。 |
| `pending` | 3 | 缺少 `schedule.json`，没有签发通过证明。 |

## 接入现有采集链

自有两版 Llama 可直接参照[两路请求示例](../replicas/README.zh-CN.md#用自有的两版模型运行)。TP 采集器可通过 `--second-version` 指定不相邻的第二版号。TP 侧用短提示词，原生引擎的 32 词元共享前缀样例另用一份文件。

1. 用[物理交接指南](../fleet/README.zh-CN.md)生成含 `fleet.json`、`audit.json`、`bindings.json`、`weights/release.json` 和所有本地 safetensors 的 `device` 目录。对真实服务应在发布前固定 `fleet.json` 的字节摘要。
2. 已有独立的 [vLLM 调度记录](../vllm/README.zh-CN.md)时，提供包含 `vllm.json`、`schedule.json` 与同一 `weights/` 的 `scheduler` 目录。两个清单和权重文件树须完全一致。事先批准两个订单文件，用 `--expect-fleet`、`--expect-order` 校验摘要。下例中的变量来自可信发布系统。
3. `pack` 仅组装材料。对新目录执行 `rollout`，并从审批系统传入[两个订单的联合摘要](../ACCEPTANCE.zh-CN.md)。验收后保留原始目录、报告及签批记录。

```sh
python3 -BS -m integrations.serving.pack --device "$device" --scheduler "$scheduler" \
  --expect-fleet "$fleet_sha" --expect-order "$vllm_sha" --out "$d/case"
python3 -BS -m factory.acceptance rollout "$d/case" --root "$root" \
  --expect-intent "$approved" --out "$d/decision"
```

如果还没有调度记录，可从批准的物理请求计划生成独立的 CPU 调度回放。块大小应与物理页长度相同。下面使用 30 层 [SmolLM2 实测](../pretrained/README.zh-CN.md)的 `capture/good`。安装该指南中的两个 CPU 环境后，可直接从公共检查点生成材料。

```sh
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root "$root" --out "$d/capture"
for mode in reset salt stale; do
  python3 -BS -m integrations.serving.pack --device "$d/capture/good" --root "$root" \
    --capture "$mode" --blocks 12 --block-size 4 --out "$d/$mode"
  rc=0
  python3 -BS -m factory.acceptance rollout "$d/$mode" --root "$root" --out "$d/review-$mode" || rc=$?
  if [ "$mode" = stale ]; then test "$rc" -eq 1; else test "$rc" -eq 0; fi
done
python3 -BS -m integrations.serving.tests --root "$root" --live
```

如需用小模型实采调度记录，先用 `fleet.demo` 生成纯物理记录。前面 `serving.demo` 生成的 `$d/good` 已包含调度记录，不能再次传给 `--device`。

```sh
python3 -BS -m integrations.fleet.demo --root "$root" --case good --out "$d/device"
python3 -BS -m integrations.serving.pack --device "$d/device" --root "$root" \
  --capture reset --blocks 6 --block-size 4 --out "$d/rescheduled"
python3 -BS -m factory.acceptance rollout "$d/rescheduled" --root "$root" --out "$d/rescheduled-review"
```

`--capture stale` 仅在本机隔离的实验调度器上重放，不能用于线上关闭缓存失效策略。保留权重的多份独立副本和临时文件时，请预留数 GiB 本地空间。真实采集和证明包含词元、矩阵摘要及地址，按内部资料处理。

## 实测与证明范围

30 层案例核对了 3 个 TP rank、两版共 106,168,320 个 BF16 元素。Transformers 的 ATen 监测记录到 2,400 行读取、1,920 行写入。重置或按版本隔离时，调度器均新算 32 个位置并复用 8 个。请求 102 命中调度块 1，对应请求 101 写入的物理页 13 第 1 代。请求 104 命中调度块 6，对应请求 103 写入的物理页 13 第 7 代。省略两种隔离措施时，调度器新算 20 个位置、复用 20 个，请求 103 首次误用上一版本的前缀。

[Serving.Certified.observed](Serving.lean)从调度器实际命中列表的任意索引出发，证明调度侧的块来源和物理侧的写、读调用能对应。两次调用使用一致的层记录，每层受训练端投影和各 rank 的交付约束。`proofs/Joint.lean` 将定理实例化到本次输入。Python 与子仓采集器承担文件解码、逐字扫描、摘要、探针和运行记录的真实性。

该结论是同一套材料和请求在两次独立执行中的一致性。vLLM 运行真实 V1 调度器，Transformers 单独运行实物前向。这里没有观察 vLLM GPU 模型执行器内部的写入。只验收已声明的 gate/up 层、标准基座适配器、单缓存组、串行全注意力请求。范围还受[物理记录](../fleet/README.zh-CN.md)和[调度记录](../vllm/README.zh-CN.md)两者限制。
