# 用真实 vLLM V1 调度器验收换权重后的前缀复用

[English](README.md) · [三方联合验收](../serving/README.zh-CN.md) · [发布与计划](../ACCEPTANCE.zh-CN.md) · [Lean 定理](Prefix.lean)

同一条请求换权重后再来，旧版块是否还会命中？本例在同一进程中切换第 7、8 版权重。两次发布都预期先提交 9 个新位置，第二次请求复用前 8 个位置并计算最后一个。正确的汇总为新算 20、复用 16。未清空也未按版本隔离时，新算降到 12，复用升到 24。额外的 8 个位置全部来自旧版本。

## 离线定位

从主仓根目录运行，`root` 为两个[已锁定子仓](../../projects.json)的父目录。只需要已安装的 Lean 与 Python 标准库。

```sh
root=..
d=$(mktemp -d)
python3 -BS -m integrations.vllm.demo --root "$root" --case stale --out "$d/evidence"
code=0
python3 -BS -m factory.acceptance rollout "$d/evidence" --root "$root" --out "$d/report" || code=$?
test "$code" -eq 1
cat "$d/report/cases/rollout/result.json"
python3 -BS -m integrations.vllm.tests --root "$root"
```

[原始记录](recordings/stale.json)的空闲队列、引用计数、KV 事件都与调度算法相符。结果里的 `first` 仍定位到请求 102 使用块 1，原写请求为 100、版本为 7。生成的 `proofs/Joint.lean` 中 `earlierOwner` 证明该条目确实来自更早的调度，`stale` 引出版本冲突。`reset` 和 `salt` 分别通过重置和按版设置 `cache_salt` 避免串用。`handoff` 的真实权重分片有误，`receipt` 人为修改了分片摘要，`pending` 缺少调度记录。

## 用自己的发布材料重采

按[子仓 CPU 安装说明](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md#本地重新采集)安装 vLLM 0.21.0+cpu。以下示例先准备一套无观测文件的输入，再让实际调度器在三种独立策略下执行同一请求计划。采用真实文件时，替换 `$d/order` 并从发布系统取得 `pin`。

```sh
python3 -BS -m integrations.vllm.demo --root "$root" --case pending --out "$d/order"
pin=72922412534130fbc9c2195821abf13389fe591e1fcee39c4a467135cd3fc811
python3 -BS -m integrations.vllm.capture --root "$root" --input "$d/order" \
  --expect-order "$pin" --case all --out "$d/v1"
python3 -BS -m factory.acceptance rollout "$d/v1/reset" --root "$root" --out "$d/reset"
python3 -BS -m factory.acceptance rollout "$d/v1/salt" --root "$root" --out "$d/salt"
python3 -BS -m integrations.vllm.tests --root "$root" --live
```

* `weights/` 与[实物交接](../fleet/README.zh-CN.md)相同。清单用 `probes=null`，各 rank 文件的 `weight_sync` 元数据记录版本、rank、并行数。采集器会按实际融合顺序拆出 gate 和 up，重新读取并摘要每一层的分片。
* [vllm.json 格式](recordings/order.json)固定模型名、清单原始字节的 SHA-256、块大小、含保留块 0 的总块数和预期请求。块大小可选 4、8、16、32、64、128。共 2 至 128 块。2 至 16 个发布版本按序执行，共 4 至 64 个唯一请求。每版先冷启动，再至少命中一次。每条请求给出完整的 1 至 256 个词元，`past` 必须是块长的整数倍且留有新词元。每个发布窗口只计新位置。
* `schedule.json` 是观测。可使用[采集脚本](native.py)记录原版 Scheduler，也可由自有探针按照[实测格式](recordings/reset.json)记录。按[总体验收](../ACCEPTANCE.zh-CN.md)固定 `intent` 和 `plan`，留存两者的独立摘要。单独调用 `pack` 或 `capture` 成功不等于已经取得验收证明。

## 能证明到哪里

实采使用单个全注意力缓存组、一次一个请求、确定的空池和 `sha256_cbor`。监测器记录 `get_computed_blocks`、`allocate_slots` 的原始返回值、`schedule()` 的派发、KV 事件、池索引和释放前后计数。调度后通过 `finish_requests(FINISHED_ABORTED)` 释放，不提交模型输出。Lean 对所有命中追溯原始写请求、完整逻辑前缀、版本与隔离域，检查重置、回收、交接清单与发布窗口。解码、文件读取、摘要和日志采集由外部程序负责。

该实验重放 CPU 调度决策，使用最小控制配置。单独通过无法说明模型算子实际写入或读取了相应 KV。要验证实物前向与缓存，请使用[联合入口](../serving/README.zh-CN.md)。多请求交错、分块预填充、滑动窗口、跨机缓存和 GPU 内核均超出本案例范围。
