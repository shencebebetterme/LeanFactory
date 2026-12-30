# 权重交接验收，追踪到首个跨请求缓存命中

[English](README.md) · [联合验收定理](Handoff.lean) · [四份输入](sample/) · [项目索引](../../README.zh-CN.md)

训练端和推理端各自通过检查，仍可能在交接时用错权重。这个入口对照发布方批准的第 0 层 BF16 权重、训练快照、张量并行各 rank 的实际缓冲区、推理端加载结果，以及**每次前向执行时回读的矩阵**。最后还核验热请求实际读到的缓存页由指定冷请求写入。

实测中，版本 8 的 rank 1 在 `up[4,1]` 存放 `15944`。在 worker 与推理端之间，仅把这个字替换成版本 7 的 `16072`，全部 48 个 logit 仍与对照一致，两份本地证明也都通过。联合 Lean 证明拒绝发布，将差异定位到 rank 1 融合矩阵的第 4 行、第 1 列。行列和事件编号都从 0 开始。

## 离线运行

在 LeanFactory 仓库根目录运行。`--root` 指向可信工作区，其中并排放置 [lean-weight-sync](https://github.com/shencebebetterme/lean-weight-sync) 与 [lean-kv-cache](https://github.com/shencebebetterme/lean-kv-cache)。建议使用[锁定的子仓版本](../../projects.json)、Linux、Python 3.11 以上及[指定的 Lean 工具链](../../lean-toolchain)。本入口会自行编译两个库。直接运行时由操作者核对代码版本。

```sh
d=$(mktemp -d)
python3 -BS -m integrations.rollout.run --root .. \
  --input integrations/rollout/sample --out "$d/accepted"
python3 -BS -m integrations.rollout.demo --case misroute --out "$d/wrong"
python3 -BS -m integrations.rollout.run --root .. --input "$d/wrong" --out "$d/rejected"
# 预期退出码 1。查看 details.finding 与证明 Window.divergentWord。
```

正例覆盖版本 7、8，两个 TP rank 和四次前向。请求 12 在版本 8 写入物理块 7，分配代次为 8。请求 13 复用了它的前四个词元。报告中的 21 次读与 12 次写按词元位置累计。复用的 9 个位置还包括先前分叉时保留的 5 个词元。

| 退出码 | 状态 | 建议处理 |
|---|---|---|
| 0 | `accepted` | 计划窗口完整通过。仅此状态会输出 `releases`。 |
| 1 | `refuted` | 暂停本次发布。检查 `details.local`、`details.finding` 和本地故障位置。 |
| 2 | 输入无效或工具失败 | 查看标准错误。此次没有验收结论。 |
| 3 | `pending` | 保留原版本，补齐文件或完成计划中的请求。 |

输出目录必须是输入目录之外的新目录，父目录需已存在。`result.json` 同时输出到标准输出。证据齐备时还会生成 `RolloutAcceptance.lean`，其中包括两份本地重放、类型化发布计划和联合定理。程序只运行在本地可信代码中重新生成的证明，使用 `lean --trust=0` 编译，审计传递公理依赖，再用 `leanchecker` 复验。相同输入字节和相同代码产生逐字节一致的结果。证明包含模型权重与请求记录，请为产物设置相应的访问权限。

## 接入自己的发布窗口

把以下四份常规文件放在同一个目录中，不要加入子目录、软链接、日志或可执行文件。单文件上限 4 MiB，使用 UTF-8 JSON，不允许重复键或浮点数。计划有效但证据文件缺失时返回 `pending`，此时只提示缺少哪些文件，未签发任何证明。证据齐备后才验证本地与联合命题。

| 文件 | 提供方 | 所需信息 |
|---|---|---|
| [release.json](sample/release.json) | 发布负责人 | 在检查推理结果前固定的模型标识、权重、版本及请求计划。 |
| [weights.json](sample/weights.json) | 训练端与 TP worker | 权重工具生成的 `weight-sync-v1`，包括各 rank 融合权重、拷贝轨迹及探针。 |
| [cache.json](sample/cache.json) | 推理进程 | `hf-paged-v2`，包含安装读数、每次前向实际投影、页租约、K/V、分页与无缓存分数。 |
| [audit.json](sample/audit.json) | 分配器与设备观测器 | 配套的 `hf-pool-v1`，包含分配与释放、调度票据、复制、前缀命中、ATen 物理读写地址和池快照。 |

计划的 `schema` 为 `rollout-release-v1`。`model` 使用发布方分配的稳定 ASCII 标识，`layer` 固定为 0，`world` 是 TP 并行度。`rows`、`cols` 分别为投影输出、输入维度。`vocabSize` 是词表宽度，`page` 是每个全注意力页容纳的词元数。

* `approved` 至少含两个严格递增版本，每项包含 `version`、`gate`、`up`。将两个逻辑矩阵分别按行展平，导出 BF16 原始位模式对应的无符号整数。应从独立批准的权重制品生成，直接把推理端实测值填成预期值会掩盖版本标错的情况。
* `requests` 按实际前向顺序列出 `request`、`version`、`adapter`、包含新增查询的完整 `tokens`，以及复用长度 `past`。版本分组依次覆盖所有批准版本。每个新版本第一次计算须冷启动。最后两次请求使用同一版本和适配器，且编号不同。先执行冷请求，再执行至少复用其首个整页的热请求。检查器核对这两次请求之间的物理块、代次、因果前缀和 K/V 内容。
* 当前上限为 16 个 rank、每个 rank 64 行、128 列、每个投影 512 个字、词表 512 项。计划最多含 32 个版本、64 次前向，批准权重与计划词元合计不超过 4,096 个整数。两个本地验证器也各自限制证据规模。截取现场窗口时，要保留从空池开始的所有相关历史。

证据完整仍可能返回 `pending`。此时本地检查均已通过，worker 发布、推理端安装、实际连续使用的权重和请求序列都与计划相应前缀一致。仅登记或加载、尚未执行前向的版本不能完成验收。已观测到的矛盾会被拒绝。

## 真实 CPU 路径

按[权重项目](https://github.com/shencebebetterme/lean-weight-sync#recapture-locally)和[缓存项目](https://github.com/shencebebetterme/lean-kv-cache#record-a-new-run)中的 CPU 安装说明，在对应子仓各自建立 `.venv`。实测环境为 Linux x86-64、支持 BF16 的 CPU、回环 Gloo 和 CPython 3.13。无需下载模型或启动服务器。

```sh
python3 -BS -m integrations.rollout.capture --root .. --out "$d/captured"
python3 -BS -m integrations.rollout.run --root .. --input "$d/captured" --out "$d/live-proof"
```

[采集入口](capture.py)在实验前独立计算两次确定性 SGD 更新的预期权重。它调用训练端的 `capture_release.py` 和 `accept.py`，在两个 Gloo 进程上实际加载 vLLM LlamaMLP，并检查导出的 safetensors。程序**只用各 worker 的实测行**按 rank 顺序重建两个投影，核对全层摘要，再交给另一个 Python 环境里的 `capture_external.py`。后者把收到的权重安装到两层 Transformers Llama 中，执行分页前向，并与独立的无缓存参考模型比较。跨进程交接的是这两个实测投影。TP 一侧的输入为基向量探针，不要求它与缓存请求的词元序列对应。

实采时，推理端通过另一组钩子分别计算加载时、每次前向执行时及两个逻辑分片的权重摘要。采集器在写出文件前用 BF16 原字复核摘要。离线证明直接使用这些原字。单进程推理侧的逻辑分片不能证明训练侧物理 rank 的位置。

若已有两个版本、每个投影 8 行 4 列的现场 `weights.json`，可传入独立批准的 `--plan` 进行 CPU 消费端演练。保留示例的请求安排，按实际版本、并行度和权重填写其余字段。

```sh
python3 -BS -m integrations.rollout.capture --root .. --weights "$d/export/weights.json" \
  --plan "$d/release.json" --out "$d/candidate"
python3 -BS -m integrations.rollout.run --root .. --input "$d/candidate" --out "$d/decision"
```

验收已有部署时，请把该部署实际采集的缓存和审计记录交给 `run`。将现场权重交给演示模型重放，只能验证这次重放。

## 证明与摘要的范围

`Ready.chain` 核验批准版本、各 rank 重建结果、实际使用的矩阵与计划请求。`Ready.forward` 对每行给出唯一负责的 rank 及融合矩阵偏移。`Ready.launch` 从设备事件定位同一位置的前向与实际物理地址。`Ready.reuse` 把分叉复制在内的缓存页写入者和读取者都追溯到 TP 来源。`Ready.shared` 单独核验最后的跨请求复用。通过验收还要求 `KVCache.Isolated` 成立，包括物理审计。

每个通过的 `(model, layer, version)` 都有与权重项目一致的 `weightsSHA256`。先分别对按行排列、小端序的 gate 与 up BF16 字节流取 SHA-256。再依次拼接 `weight-sync-layer-v1`、一个零字节、`BF16`、另一个零字节、分别按小端无符号 64 位编码的行数与列数、gate 和 up 两个二进制摘要，取 SHA-256。TP 并行度和请求顺序不参与内容标识。

假定采集器、解析器、记录来源、声明的模型身份、顺序、完整性及字节摘要计算可信。该模型只检查一个串行全注意力缓存池。K/V 和分数以 10⁻⁵ 为单位记录，投影经 BF16 无损往返。未证明其他层、采集方身份、算子数值计算、模型质量或 GPU 并发访存正确。

## 发现同一版本的两次发布不一致

两个窗口即使各自通过，仍可能重复使用版本号。合成对照 `reissue` 将发布单、训练快照、worker 和探针都改成与错交后的推理端一致，因此单窗验收会通过。[组合验收入口](../../factory/acceptance/)会比较各窗口内容。若两个子仓均处于锁定版本且工作区干净，以下命令会因版本 8 第 0 层的权重不同而拒绝这批记录。

```sh
mkdir "$d/inputs"
python3 -BS -m integrations.rollout.demo --case good --out "$d/inputs/first"
python3 -BS -m integrations.rollout.demo --case reissue --out "$d/inputs/second"
echo '{"schema":1,"cases":[{"id":"first","direction":"rollout"},{"id":"second","direction":"rollout"}]}' > "$d/plan.json"
python3 -BS -m factory.acceptance batch "$d/plan.json" --root .. --out "$d/review"
# 预期退出码 1，report.json 中有且仅有一处冲突。
```

## 回归测试

```sh
python3 -BS -m integrations.rollout.tests --root ..
python3 -BS -m integrations.rollout.tests --root .. --live
```

`demo --case` 还支持 `pending`（缺最后一次请求）、`missing`（缺审计）、`stale`（安装后局部回滚）、`alias`（实测读到父请求的私有尾页）、`aba`（同块号旧代次票据）、`request`（计划中的请求号错误）、`invalid` 和 `good`。实测回归会逐字节对照六份窗口，在真实 CPU 消费端重放合成的第二份发布记录，再验证驱逐成功与遗漏失效两种场景。
