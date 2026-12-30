# 复现 30 层预训练 Llama 的权重交接

[English](README.md) · [实测摘要](measured.json) · [联合验收定理](../fleet/Fleet.lean) · [小型逐字核验](../rollout/README.zh-CN.md)

[将本次实物前向与 vLLM V1 调度放在一起验收](../serving/README.zh-CN.md)

训练端与推理端的本地检查都通过，推理进程仍可能装入另一份权重。本例在 CPU 上运行[公开的 SmolLM2-135M 检查点](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/tree/93efa2f097d58c2a74874c7e644dbc9b0cee75a2)，覆盖全部 30 层、两个发布版本和三个 Gloo 进程。vLLM 对每层 MLP 做张量并行，独立的 Transformers 进程读取各 rank **实际驻留的融合参数**，执行完整模型的分页推理。

| 输入目录 | TP 交接 | 推理端监测 | 联合判定 |
|---|---|---|---|
| `good` | 通过 | 通过 | 接受全部 60 个版本与层的组合 |
| `misroute` | 通过 | 通过 | 拒绝版本 42 第 29 层加载时的 `up` 摘要差异 |
| `worker` | 拒绝 | 通过 | 定位到 rank 2 融合矩阵的最后一个 BF16 字 |

两个故障分别在交接完成后和 worker 内部翻转同一个最低位。`up[1535,575]` 从 `15996` 变为 `15997`，对应融合矩阵第 1023 行。四次请求的首选词元都与正例相同。请求 103 最后一个位置的分数有 5,169 项改变，热请求 104 的分数完全没变。查看 `misroute` 证据中的 `proofs/Joint.lean`，可以同时看到两份局部通过证明和联合反证。

`rollout-fleet-v2` 发布计划还固定了每个输入词元的编号。测试保留两端实测记录，只修改请求 104 计划中的一个编号。一个对照改动第 7 号位置的新计算词元，另一个改动第 0 号位置的复用前缀。两例都仍然是 10 个词元、复用 4 个。两端本地验证仍通过，联合证明分别拒绝这两个同长度错配。详见[实测摘要](measured.json)的 `sameLengthControls`。

## 本机复现

在 LeanFactory 仓库根目录运行，准备[锁定的子仓](../../projects.json)与[指定 Lean 工具链](../../lean-toolchain)。按 [vLLM CPU 安装步骤](https://github.com/shencebebetterme/lean-weight-sync#recapture-locally)和 [Transformers 安装步骤](https://github.com/shencebebetterme/lean-kv-cache#record-a-new-run)分别在两个子仓建立 `.venv`。实测环境为 Linux x86-64、CPython 3.13、支持 BF16 的 CPU、回环 Gloo 和共享内存。为模型预留约 269 MB，每个场景约 425 MB，另计编译及临时文件。

```sh
d=$(mktemp -d)
python3 -BS -m integrations.pretrained.download --out "$d/model"
python3 -BS -m integrations.pretrained.run --checkpoint "$d/model" --root .. \
  --controls --out "$d/capture"
python3 -BS -m factory.acceptance rollout "$d/capture/good" --root .. --out "$d/accepted"
python3 -BS -m factory.acceptance rollout "$d/capture/misroute" --root .. --out "$d/rejected"
# misroute 预期退出码 1。worker 也应返回 1。
```

[下载器](download.py)只会从 HuggingFaceTB/SmolLM2-135M 的修订版 `93efa2f097d58c2a74874c7e644dbc9b0cee75a2` 获取 `config.json` 和 `model.safetensors`，并按[固定值](common.py)核验大小与 SHA-256。已有文件时使用 `download --check DIR` 离线检查。采集阶段不联网。去掉 `--controls` 只生成 `good/` 与 `summary.json`。输出目录必须是新目录。采集物包含实际训练权重、各 rank 矩阵、词元编号与物理记录，应按私有数据管理。

以下第一条命令在不加载 PyTorch 的情况下，对保存的三组输入重做 Lean 验证。第二条还会重新训练、实采，并另用一对本地生成的小型分片 Llama 检查点，测试自定义模型名、两个 rank 和版本 101、317。若需与[实测摘要](measured.json)逐字节比对，可加 `--exact`。不同硬件和依赖版本可能产生不同的 BF16 结果。

```sh
python3 -BS -m integrations.pretrained.tests --root .. --capture "$d/capture" --out "$d/recheck"
python3 -BS -m integrations.pretrained.tests --root .. --checkpoint "$d/model" --out "$d/live"
```

测试直接调用 `integrations.fleet.run`，需自行确认子仓版本可信。统一入口 `factory.acceptance` 会额外核对子仓 Git 锁。每个场景目录单独作为验收输入。旁边的摘要只作解释，不作为验收依据。两份同长错配的反证会保存在 `wrong-suffix/` 和 `wrong-prefix/`。

实采回归还会[直接在模型调用中注入故障](live_faults.py)。前置钩子在第四次分页前向时修改实际的末尾词元，本地分片案例会把 11 改为 12。其他对照分别替换缓存、位置或嵌入查表索引，跳过 up 投影，或仅在执行线性算子时改写权重。每种情况都须在出具审计和绑定文件前终止采集。

## 接入本地 Llama 分支

```sh
python3 -BS -m integrations.pretrained.run --root .. --model example/branch-a \
  --checkpoint /models/base --candidate /models/next --first-version 240 --second-version 317 --world 2 \
  --prompts integrations/replicas/tp-prompts.json --out "$d/local"
python3 -BS -m factory.acceptance rollout "$d/local/good" --root .. --out "$d/local-proof"
```

上例使用[两路示例的 TP 请求](../replicas/tp-prompts.json)，可替换为自己的词表 ID。两个版本号都是非负整数，须满足 `0 ≤ first < second < 2³¹`。省略 `--second-version` 时取首版号加一，默认仍为 41、42。若文件已有 `weight_sync` 标记，版本须与对应的输入版本一致，训练端 `rank` 必须为空。只测试小型分片模型、非相邻版本和前向故障可运行 `python3 -BS -m integrations.pretrained.tests --root .. --local --out "$d/local-tests"`。

每个模型目录需要 `config.json`，再放一份 `model.safetensors`，或放 `model.safetensors.index.json` 及其引用的同目录分片。采用只读常规文件，采集期间不要更改。程序显式构造环境中已安装的 Transformers `LlamaForCausalLM`，不从模型目录导入代码。默认模型名强制核验公开文件摘要。自备检查点、提示或候选版本请另取稳定的模型名。

* 当前支持 BF16、无偏置、SiLU、全注意力、普通未缩放 RoPE 的 Llama，最多 64 层。MLP 中间维需能均分给 1 到 8 个 rank。单份检查点和双版本验收包各自应在 1 GiB 以内，单层单 rank 融合矩阵不超过 24 MiB。更大部署可直接在服务内挂接监测器，并将产生的文件交给联合验收入口。
* 指定 `--candidate` 时，两个分支只有 gate/up 可以不同。程序核验模型几何参数和其余参数。省略该选项时，仅对 gate/up 做一次本机 SGD，源文件保持原样。
* `--prompts` 是含 `train`、`cold`、`warm` 三个整数词元序列的 JSON 对象。使用自己模型的词表，两个推理请求恰好共享起始一整页，即四个词元。训练序列长度为 2–128，每次推理为 5–20，同时不能超过模型上下文长度。以下是小词表也能使用的例子。

```json
{"train":[0,1,2,3],"cold":[6,7,8,9,10],"warm":[6,7,8,9,11]}
```

## 证据如何产生

1. 41、42 是本实验的本地版本号。版本 41 直接加载 134,515,008 个参数的公开检查点。版本 42 用预测下一词元的损失，对全部 53,084,160 个 gate/up 参数做一次 SGD。学习率 0.001，同一短训练序列上的损失从 5.389476 变为 5.231313。30 层合计改变 30,642 个 BF16 字。程序还从原始文件独立读取受测投影，与训练快照逐一比对。
2. [训练与加载入口](producer.py)实际调用 Gloo 广播、vLLM 的 `LlamaModel.load_weights`、`LlamaMLP` 及行并行归约。核对 360 次 `aten.copy_` 的源和目的行偏移。180 次分片 MLP 执行使用完整模型前向得到的真实隐藏状态。采集器将驻留 gate/up 导出为带版本与 rank 的 safetensors。Lean 权重验证器对应的扫描覆盖两版共 106,168,320 个 BF16 字。
3. [推理入口](consumer.py)从 worker 文件重建投影，装入完整 BF16 模型，执行 Transformers 分页注意力并记录 ATen 实际读写。[独立请求计划](common.py)使用[指定分词器](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/blob/93efa2f097d58c2a74874c7e644dbc9b0cee75a2/tokenizer.json)对 “The new model is ready for the first request.” 以及将 “first” 换成 “next” 的句子分词。每版先计算 10 个新词元，再复用 4 个并新算 6 个。计划覆盖的半开区间依次为 `[0,16)` 和 `[16,32)`。
4. ATen 实测覆盖 60 条 K/V 通道，共读 2,400 行、写 1,920 行。请求 101 与 102 共享块 13 的第 1 代。清空后，请求 103 与 104 使用块 13 的第 7 代。实测中四个请求最后一个位置的输出均与同一加载模型的无缓存计算一致。
5. 每个场景包含 `probes=null` 的 `weights/release.json`、引用的 14 份 safetensors、`fleet.json`、`audit.json` 和 `bindings.json`。控制器在推理前固定清单摘要，独立把预定提示写入 `fleet.json` 的每条请求。`tokens` 应含完整的前缀与后缀，列表长度等于 `total`，每个编号是 [0, 2³¹) 范围内的整数。联合证明核对两侧本地策略、请求的完整输入、每版词元区间，以及装入时和每次实测前向的全层、分片身份。从旧版 v1 迁移时应取得原始批准的提示。直接复制审计记录中的实测词元会失去独立对照。

[实际调用监测器](observed.py)在语言模型和解码器入口核对 `tokens[past:]`、缓存实例和从 `past` 到 `total - 1` 的位置。它还核对旋转位置编码、`aten.embedding` 实际使用的词元索引、每层解码器的执行完成情况，以及各 gate/up 的 `aten.linear` 实际使用的权重字节。每个场景核对 32 个新计算的词元编号、240 次投影算子调用及对应的模块读数。其余 8 个复用词元由前缀查找和缓存历史覆盖。每次无缓存参考前向前均移除钩子。当前监测限定 PyTorch 即时执行路径，编译图或其他内核需要另行接入观测。

证明依赖采集忠实、事件完整有序、源发布审批和二进制解析及摘要计算可信。实际部署时应保留独立审批记录并绑定受审目录。本例在单个串行 HF 缓存池上运行。三路 vLLM TP 覆盖 MLP，注意力在完整 HF 模型中执行。验证对象限于 gate/up。SGD 数值、logits、算子计算、其他模型参数、GPU 并发和模型质量均在 Lean 证明范围之外。重放私有检查点可以验证这次演练。若要验收线上服务，需从实际服务采集。
