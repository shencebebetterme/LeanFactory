# 核验 vLLM CPU 的完整生成与跨版本缓存命中

[English](README.md) · [Lean 定理](Engine.lean) · [小型实采样例](sample) · [30 层实测摘要](recordings/smollm2.json) · [V1 前缀缓存规则](../vllm/README.zh-CN.md) · [批量验收与 JUnit](../ACCEPTANCE.zh-CN.md) · [跨后端逐层核对](../replicas/README.zh-CN.md)

本目录验证两种会漏过单项检查的发布故障。调度器可能复用含有旧数据的物理块，worker 也可能在确认收到新权重后回滚。实验直接调用原版 vLLM 的 `LLM.generate`、V1 调度器、CPU 模型执行器和 `reload_weights`。每种场景都由同一个驱动进程和**同一个常驻 CPU worker** 完成两版模型的全部请求。另起两个独立引擎，各自直接加载对应版本并禁用前缀缓存，作为冷启动对照。

小样例是固定随机种子的两层 BF16 Llama，词表大小为 128。每版先发一次冷请求，再发共享前 32 个 token 的不同请求。每次真实生成两个贪心 token 后结束。

| 实采场景 | 请求 0 至 3 各自复用的 token 数 | 发现 |
|---|---|---|
| `reset` | 0、32、0、32 | 八行完整 logits 和两层前缀 KV 内容逐一匹配冷启动对照。 |
| `stale` | 0、32、32、32 | 换版时跳过清理。版本 42 的请求 2 读到版本 41 的请求 0 留在物理块 1 的数据，输出从冷启动的 `[18, 89]` 变为 `[18, 25]`。 |
| `drift` | 0、32、0、32 | 清空缓存并加载版本 42，实测交接成功后再加载旧版 41。权重交接和调度目录与 `reset` 逐字节相同。前向投影核对在请求 2 拒绝发布。 |

在 `stale` 中，请求 3 的两个引擎都输出了 `[38, 68]`，两行 logits 却分别有 126 和 127 个位置不同。验收器按完整的 BF16 字比较。

## 离线复核

从 LeanFactory 主仓目录执行。需要主仓的 [Lean 工具链](../../lean-toolchain) 和可信的 [lean-weight-sync 同级项目](../../projects.json)。离线复核只用 Python 标准库、Lake、Lean 与 `leanchecker`。样例已包含每份约 66 KB 的实测投影文件与原始轨迹，无需下载模型。

```sh
d=$(mktemp -d)
python3 -BS -m integrations.engine.run --input integrations/engine/sample --root .. --out "$d/pass"
python3 -BS -m integrations.engine.demo --case stale --out "$d/stale"
python3 -BS -m integrations.engine.run --input "$d/stale" --root .. --out "$d/reject"
# 预期退出码为 1。可将 stale 换成 drift，使用另一组新目录。
python3 -BS -m integrations.engine.tests --root ..
```

每次输出都需指定新目录。退出码 0 表示通过，1 表示已有反例，2 表示输入无效或核验出错，3 表示缺少调度或生成记录。通过后才会给出各版本的层级权重标识。查看 `result.json` 可定位首个故障、原写入请求、计算及复用数量、KV 不符的层、logits 差异数量和输出 token。退出码 0、1 均会新生成 Lean 证明，以信任级别零核验，审计公理并运行 `leanchecker`。测试还会分别篡改提示词后缀、物理槽位、读取前 KV 摘要、完成状态、解码输入及一个非最高分 logit，确认逐一拒绝。

## 在 CPU 上重采

使用 `../lean-weight-sync/.venv` 中锁定的 Linux CPU 环境。实测平台为支持 AVX-512 BF16 的 x86-64、Python 3.13.2、vLLM 0.21.0+cpu、PyTorch 2.11.0+cpu、Transformers 4.57.3 和 Safetensors 0.8.0。需要本机 Gloo 回环通信、共享内存和 CPU 即时执行模式。只在隔离的预发布环境做故障注入。

```sh
python3 -BS -m integrations.engine.capture --case plan --root ..
python3 -BS -m integrations.engine.capture --case all --root .. --out "$d/cpu" \
  --expect-order 1809f8815e7431e89916ec374fdfed1f3ad1aa7ad7b1c7b77157f3b2ec8a9839
python3 -BS -m integrations.engine.tests --compare "$d/cpu" --root ..
```

默认的 `--case reset` 直接生成可复核目录。`--case all` 生成 `reset/`、`stale/`、`drift/` 三个子目录。`tests --live` 一次完成重采、逐字节比对和验收。小模型以种子 166 从 Transformers 构造，第二版将第 0 层 gate 权重乘以 −2、up 权重乘以 2，故障由真实模型与调度器运行产生。

### 换用自己的 Llama

提供本地 `config.json` 和完整 BF16 Safetensors 权重，可使用单文件或分片。第二版模型只允许改变 MLP 的 gate/up。也可用 `--projections trainer-v317.safetensors` 替代 `--candidate`，要求文件恰好包含每层拆开的 `model.layers.I.mlp.gate_proj.weight` 和 `up_proj.weight`。控制器只读取允许的配置字段，独立复核张量字节范围，并重新序列化模型。引擎跳过分词器和远程代码。

可从[两路示例的原生请求](../replicas/native-requests.json)或[公开模型请求](smol-prompts.json)复制并修改模型名、两个递增的 31 位非负版本号和两组不同的整数 token。每个列表含 33 至 62 个合法词表 ID，前 32 个须相同。采集器在每版重复这两次请求，按运行顺序分配本地请求号 0 至 3，不能直接导入任意线上请求号。[TP 采集器](../replicas/README.zh-CN.md#用自有的两版模型运行)另用一份短提示词。

支持无偏置、SiLU、默认 RoPE 的普通 Llama，2 至 32 层，隐藏宽度不超过 1024，每个头的维度为 64 或 128，中间层宽度是 32 的倍数，位置数至少为 64，词表最多 65,536 项。还需满足[权重体积限制](../pretrained/common.py)。支持无标记 Safetensors。若含 `weight_sync`，版本必须与计划相符，训练端完整输入需为 `rank=null`。来源 `world` 为正整数，可以与单 rank 接收端不同。请勿传入 worker 分片。

替换下方两个模型路径，独立审核计划后再使用摘要。`--case plan --out DIR` 将计划写入 `DIR/scheduler/vllm.json`，路径与正式输入一致。如需[批量审批](../ACCEPTANCE.zh-CN.md)，请在 `inputs/案例名/scheduler/vllm.json` 冻结该文件，并在采集后保持同一案例名和相对路径。

```sh
d=$(mktemp -d)
base=/models/base
next=/models/next
order=integrations/replicas/native-requests.json
python3 -BS -m integrations.engine.capture --case plan --base "$base" --candidate "$next" \
  --requests "$order" --out "$d/approved"
pin=$(sha256sum "$d/approved/scheduler/vllm.json" | cut -d' ' -f1)
python3 -BS -m integrations.engine.capture --base "$base" --candidate "$next" --requests "$order" \
  --expect-order "$pin" --out "$d/owned"
python3 -BS -m integrations.engine.run --input "$d/owned" --expect-order "$pin" --out "$d/review"
```

计划摘要绑定提示词、版本及预期 gate/up 交接内容。验收时可用 `--expect-cold` 提供独立留存的 `cold.json` 文件 SHA-256。私有权重、输入输出 token、logits 和生成的证明文件都应留在本地。

只复验接入文件和计划路径可运行 `python3 -BS -m integrations.engine.tests --plans --root ..`，需要采集环境，无需启动生成引擎。

### 用 30 层 SmolLM2-135M 复现

使用[已锁定的公开模型和训练步骤](../pretrained/README.zh-CN.md)。下方第二版输入是训练后实采的投影。当前 CPU 引擎在一个 rank 上加载全部层，此前的权重交接使用三个张量并行 rank。两条链路的 60 份逻辑权重标识完全一致。请给 `/tmp` 留出数 GB 空间，每个采集场景另需约 430 MB。

```sh
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root .. --out "$d/trained"
python3 -BS -m integrations.fleet.run --input "$d/trained/good" --root .. --out "$d/fleet"
python3 -BS -m integrations.engine.capture --case all --root .. --base "$d/model" \
  --projections "$d/trained/good/weights/trainer-v42.safetensors" \
  --requests integrations/engine/smol-prompts.json --out "$d/smol" \
  --expect-order 2b8acbc499587a98497c5c3ebdd088b3201e8f7b92a3b26a7b95c0aa4c2f8442
python3 -BS -m integrations.engine.tests --smol "$d/smol" --training-report "$d/fleet/result.json" --root ..
```

正常路径比对了 106,168,320 个 BF16 权重字和 8 × 49,152 个 logits。预填充新计算 104 个位置，复用 64 个位置，解码另计算 4 个位置。跳过失效后，版本 42 的输出 token 仍与冷启动一致，第 1 至 29 层的缓存内容却已不同，版本 42 的首个预填充 logits 向量中有 47,919 个位置改变。交接后回滚时，输出 token 也全部相同，但这一行有 20,474 个分数改变。比对按位严格执行，更换硬件、内核或软件后应重新审阅基线。

## 证据与适用范围

- `scheduler/vllm.json` 是运行前制定的发布计划。`scheduler/weights/` 保存完整的拆分源投影和融合接收投影。CPU 内核可能会打包或丢弃原始参数，接收端通过全部单位基向量测量**实际线性算子的坐标响应**。预填充和解码时也会在真实调用的每层 gate/up 上重复测量。这里看不到内核私有的打包存储，有损算子或负零正规化会导致字节核对失败。
- `scheduler/schedule.json` 记录真实命中、分配、写入及删除事件、块表、空闲队列和引用计数。`generate` 返回后才记录释放状态，同时要求调度器状态 `FINISHED_LENGTH_CAPPED` 与 API 结束原因 `length`。发布区间只统计新计算的预填充位置，解码单列。
- `live.json`、`cold.json` 记录每个请求的两次模型调用。钩子读取实际 token、位置、CPU 注意力块表和槽位，在复用前、注意力执行后和请求完成后读取各层物理 KV 块并计算摘要，还原采样前完整的小端 BF16 logits。适配器对有限数值重新计算贪心最大值，遇到平分时取较小 ID。两个独立冷启动引擎都从请求 0、1 开始编号。
- [Verified.each 和 Verified.hit](Engine.lean) 将每次发布及原始写入者与运行观测、物理地址、内容摘要、提示词后缀、解码反馈、完成状态和冷启动对照关联。导入的交接证明覆盖 gate/up。采集器、原生数值运算、字节扫描、摘要计算和事实转换属于可信边界。Lean 验证给定事实之间的关系，不能证明采集来源真实、模型其余参数完整、注意力数值正确或未采集的线上部署也满足这些性质。
- 当前范围为单 CPU rank、一个全注意力组、两版串行发布、每次命中一个共享块、两个贪心输出 token。未覆盖 GPU、并发调度、适配器、滑动窗口、量化模型和吞吐量。基向量探测和同步物理块回读开销较大，适合发布前验证。
