# 把同一次权重交接和 KV 读取放进一份证明

[English](README.md) · [总体验收](../ACCEPTANCE.zh-CN.md) · [SmolLM2 完整实测](../pretrained/README.zh-CN.md) · [联合定理](Fleet.lean)

[将本次实物前向与 vLLM V1 调度放在一起验收](../serving/README.zh-CN.md)

发布负责人需要核对三份独立来源。训练进程给出原始投影和版本窗口，各 TP rank 在同步后导出实际参数，推理进程记录每次挂载、前向和物理缓存事件。控制器另行保存模型身份、认可的交接清单摘要和请求计划。只要某次调用跨越发布边界，或复用的前缀来自其他版本，就应暂停发布。

## 先跑一次

准备 [Lean 4.35.0](../../lean-toolchain)、Git、Linux、Python 3.11 以上版本和 C 编译器。在总仓库根目录运行。首次建库需要网络，已有同级锁定子仓时可以直接使用 `root=..` 并省略 setup。

```sh
set -eu
work=$(mktemp -d)
root="$work/repos"
python3 -BS -m factory.acceptance setup rollout --root "$root"
python3 -BS -m integrations.fleet.demo --root "$root" --out "$work/good"
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" --out "$work/pass"
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" --verify "$work/pass"
python3 -BS -m integrations.fleet.demo --case boundary --root "$root" --out "$work/cut"
rc=0
python3 -BS -m factory.acceptance rollout "$work/cut" --root "$root" --out "$work/blocked" || rc=$?
test "$rc" -eq 1
cat "$work/blocked/cases/rollout/result.json"
```

打开 `blocked/report.html`。生产端和消费端的局部证明都通过。第 102 号请求计算的位置是 `[6,11)`，版本 8 的发布窗口却是 `[7,12)`。查看 `cases/rollout/proofs/Joint.lean` 中的 `bothLocal`、`location` 和 `refuted`。

## 换成自己的进程

每个输入目录只放一个串行缓存池和一个张量并行组。使用独立目录区分副本。把副本放入同一个[批次](../ACCEPTANCE.zh-CN.md)时，使用相同的模型标识和版本号，便能发现两个副本声称使用同一版本却给出不同投影的问题。

| 路径 | 如何取得 |
|---|---|
| `weights/release.json` | 按[权重导出指南](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/docs/release.zh-CN.md)调用 `snapshot_layers` 或 `pin_release.py`。清单采用 `weight-sync-release-v1`，`probes` 设为 `null`，层 ID 严格升序，rank 从 0 起连续排列。 |
| `weights/**/*.safetensors` | 清单中引用的全部文件。冻结参数，等待在途复制完成，分别从训练张量和每个 worker 读回。支持 BF16、F16、F32 以及分离、gate 在前和 up 在前的行融合布局。只保留实际引用的文件，各端点使用独立的普通文件。 |
| `fleet.json` | 控制器从认可的清单摘要和独立请求计划生成。清单摘要按原始字节计算。稳定的模型名称由审批方确定。 |
| `audit.json` | 用[部署监测器](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/DEPLOYMENT.zh-CN.md)从实际推理进程导出 `hf-pool-v1`，记录地址、分配代次、授权、命中、复制和释放。 |
| `bindings.json` | 用同一指南中的 `Recorder` 导出 `hf-mount-v1`。记录挂载时和每次前向时各选定层的逻辑矩阵与分片摘要。参考[实际算子监测](../pretrained/observed.py)。 |

[请求示例](requests.jsonl)每行一次前向，按执行顺序列出 `request`、`version`、`adapter`、`past` 和完整 `tokens`。前 `past` 项是复用部分，剩下的才计入交接清单的半开位置区间。示例每版先算 5 个，再复用 4 个并新算 1 个，因此窗口长度为 6。`rollout-fleet-v2` 要求完整词元，旧版只有长度时需要回到原始请求计划补齐。不要从运行审计中反填期望值。

下面用单独保存的计划和固定的样例摘要演示审批。部署时替换名称、文件和摘要，并在有权限的发布系统中保存 `intent.json` 的 SHA-256。输入原始数据时，验收机只能从该系统取得预期摘要。

```sh
mkdir -p "$work/owner/inputs/rollout"
printf '%s\n' '{"schema":1,"cases":[{"id":"rollout","direction":"rollout"}]}' > "$work/owner/plan.json"
python3 -BS -m integrations.fleet.order --model demo/llama-cpu \
  --manifest-sha256 9e349b97b79e7b78c2ade7674474eff6773113dfa4f5774a73ab78691a50555f \
  --requests integrations/fleet/requests.jsonl --out "$work/owner/inputs/rollout/fleet.json"
python3 -BS -m factory.acceptance intent "$work/owner/plan.json" --out "$work/owner/intent.json"
approved=$(sha256sum "$work/owner/intent.json" | cut -d ' ' -f 1)
python3 -BS -m factory.acceptance rollout "$work/good" --root "$root" \
  --expect-intent "$approved" --out "$work/approved"
```

## 规模、故障与证明边界

输入预算默认每例 1 GiB，可用 `--max-input-gib N` 调整，预留同量的本地暂存空间。每份物理审计和绑定记录上限各 4 MiB。物理审计最多 64 个步骤，包括加载、释放和重置，最多 128 层、每次 256 个词元，总计不超过 32,768 个采集字段单元。选短窗口观察冷请求、命中、回收和发布切换。切分时应从已知空池起步，保留每个复用页的来源。

| `demo --case` | 预期结果 |
|---|---|
| `good`、`split` | 0。分别覆盖两次更新和两层 F16 分片。 |
| `handoff`、`bad`、`drift` | 1。分别是 worker 分片错误、旧版本缓存命中、挂载后前向权重变化。 |
| `rank`、`boundary`、`owner`、`prompt` | 1。两端分别通过。联合检查定位分片、发布边界、请求归属或同长度词元替换。 |
| `pending`、`invalid` | 3 等待挂载记录，或 2 输入类型错误。 |

运行 `python3 -BS -m integrations.fleet.tests --root "$root"` 可检查 14 个案例。另按缓存项目指南准备环境，加 `--live --python /path/to/python` 可重新执行 4 组 Transformers CPU 采集并逐字节对比原始记录。

`Ready.token` 证明每个新词元归属唯一已交接版本，同一调用的所有新词元使用相同版本。`Ready.forward` 和 `Ready.layer` 连接实际挂载、前向、分片与发布层。`Ready.active` 排除完全没有消费证据的版本。物理读取还需满足缓存项目的 `Deployed`。Lean 检查这些记录间的关系，采集代码、SHA-256 计算、模型名和批准清单的真实性仍由接入方保证。测量范围限声明的 gate/up 投影及给定缓存窗口。把训练文件切成几份充当 worker 证据无法验证真实交接。CPU 重播也无法证明 GPU 运行时的并发行为。审计及 Lean 源文件可能包含用户词元，请在受控环境保存。
