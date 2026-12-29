# Project reference · 项目运行手册

[Validation](README.md) · [复现说明](README.zh-CN.md) · [Examples](evidence/examples.json) · [Library audit](evidence/coverage.json)

**24 repositories · 536 modules · 17,236 theorem declarations**

Run `lake build` in the linked revision before each command. A Lean file may pass silently. The examples below were checked locally. You can also run `python3 factory.py demo start` from the hub after cloning that route.

在对应版本的项目根目录先执行 `lake build`，再运行示例。Lean 文件通过时可以没有输出。克隆入门路线后，也可在总仓库执行 `python3 factory.py demo start`。

Counts cover all audited library modules, including generated and private lemmas. The hub’s [joint proof](examples/README.md) is separate. 计数含自动生成和私有引理，[联合证明](examples/README.zh-CN.md)单列。声明数量无法衡量标准覆盖率。

## Selected runs · 按路线复现

| Selector | Example group · 组合 | Run order · 顺序 |
|---|---|---|
| `replay` | Recheck a packed Llama batch and a local ERC-20 delivery<br>重放 Llama 打包训练和本地 ERC-20 交付 | [lora](#lean-lora) → [safetensors](#lean-safetensors) → [resharding](#lean-resharding) → [seq-packing](#lean-seq-packing) → [wallet-calls](#lean-wallet-calls) → [erc7683](#lean-erc7683) |
| `parallel` | From gradient normalization to expert dispatch and return<br>从梯度归一化读到专家分发与回传 | [seq-packing](#lean-seq-packing) → [collectives](#lean-collectives) → [moe-routing](#lean-moe-routing) |
| `scan` | Check row group pruning and then match results by ID<br>先核对行组剪枝，再按 ID 比较查询结果 | [parquet](#lean-parquet) → [apache-arrow](#lean-apache-arrow) |
| `start` | Start with a wrong address, then follow a token to an expert<br>从读错地址开始，跟着一个 token 找到专家 | [ai-labs](#lean-ai-labs) → [dlpack](#lean-dlpack) → [moe-routing](#lean-moe-routing) |
| `finetune` | Pack examples, merge a LoRA adapter and reload the checkpoint<br>打包样本、合并 LoRA 适配器，再换分片加载权重 | [seq-packing](#lean-seq-packing) → [lora](#lean-lora) → [resharding](#lean-resharding) |
| `release` | Follow a checkpoint through conversion, repair and routing<br>从权重文件一路读到格式转换、修复与路由 | [safetensors](#lean-safetensors) → [mxfp4-convert](#lean-mxfp4-convert) → [quant-audit](#lean-quant-audit) → [moe-routing](#lean-moe-routing) |
| `ledger` | Read wallet traces, orders and share accounting<br>从钱包批次读到订单结算、预算与金库份额 | [wallet-calls](#lean-wallet-calls) → [erc7683](#lean-erc7683) → [agent-payments](#lean-agent-payments) → [reorg](#lean-reorg) → [erc-vaults](#lean-erc-vaults) |
| `source` | Go from finite tables to an implementation proof<br>从有限查表读到实现正确性证明 | [crypto-tactics](#lean-crypto-tactics) → [ml-dsa-codec](#lean-ml-dsa-codec) → [ml-kem-ntt](#lean-ml-kem-ntt) |

## Training & teaching · 训练与教学

### lean-collectives

[`a8795bda1`](https://github.com/shencebebetterme/lean-collectives/tree/a8795bda17b7d92183354ff49cd317f109af79d3) · [中文](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/README.zh-CN.md) · New · 新建 · 1 modules · 52 declarations

Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery.<br>
重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。

[`accepted_transfer`](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/Collectives.lean#L166) · [`examples/gloo.json`](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/examples/gloo.json)

```sh
.lake/build/bin/collectives examples/gloo.json
```

Exit 0 · 退出码 0 · `"rounds":6`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/examples/bad-split.json) · The sender and receiver disagree on the size of one transfer.<br>同一条传输的收发两端记录了不同的元素数。

```sh
.lake/build/bin/collectives examples/bad-split.json
```

Expected exit 1 · 预期退出码 1 · `send/recv count`

### lean-ai-labs

[`ddec1e795`](https://github.com/shencebebetterme/lean-ai-labs/tree/ddec1e7951b26320e1d7d94256e63846ae31e6ec) · [中文](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/README.zh-CN.md) · Existing · 已有 · 27 modules · 530 declarations

Eight short labs. See why 512 GPU addresses need at least nine binary probes.<br>
八个教学实验。从 512 个 GPU 地址入手，证明至少需要九组二值探针。

[`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/MiniGPU/LowerBound.lean#L51) · [`MiniGPU/Demo.lean`](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/MiniGPU/Demo.lean)

```sh
lake exe academy MiniGPU
```

Exit 0 · 退出码 0 · `different_addresses = 504`

### lean-seq-packing

[`f683b1d27`](https://github.com/shencebebetterme/lean-seq-packing/tree/f683b1d27d9a5ab514bdf566a95797afd31eba9e) · [中文](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/README.zh-CN.md) · Extended · 扩展 · 18 modules · 381 declarations

Check TRL packing, Llama attention isolation and shifted supervision. Compare DDP loss and gradients.<br>
检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 窗口的损失与梯度归一化。

[`normalized`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/Packing/Accumulation.lean#L139) · [`examples/ddp.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/examples/ddp.json)

```sh
lake exe window examples/ddp.json
```

Exit 0 · 退出码 0 · `"global_count":5`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/examples/local-mean.json) · A local mean gives the wrong weight to ranks with fewer supervised tokens.<br>按本地均值计算使监督 token 较少的进程权重偏高。

```sh
lake exe window examples/local-mean.json
```

Expected exit 1 · 预期退出码 1 · `denominator`

**Implementation replay · 实现重放**

Replay TRL packing, assistant labels and shifted targets across three bins.<br>
重放 TRL 打包、助手掩码和标签移位，核对三个窗口各自的监督项。

[`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/Packing/SFT/Objective.lean#L115) · [`examples/sft/trl.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/examples/sft/trl.json)

```sh
.lake/build/bin/packing --sft examples/sft/trl.json
```

Exit 0 · 退出码 0 · `"bin_supervised":[4,3,0]`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/examples/sft/all-ones.json) · An all-ones mask lets position 6 attend to the previous sample.<br>全 1 掩码让位置 6 看到了前一条样本。

```sh
.lake/build/bin/packing --sft examples/sft/all-ones.json
```

Expected exit 1 · 预期退出码 1 · `"field":"trace.first_key"`

### lean-lora

[`2440b53f8`](https://github.com/shencebebetterme/lean-lora/tree/2440b53f886183afd0c0aa5fbded9b5e34cfcef4) · [中文](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/README.zh-CN.md) · Existing · 已有 · 7 modules · 81 declarations

Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.<br>
检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。

[`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/Lora/Merge.lean#L136) · [`examples/conv1d/case.json`](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/examples/conv1d/case.json)

```sh
lake exe lora examples/conv1d/case.json
```

Exit 0 · 退出码 0 · `"scale":"3/2"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/examples/bad/hidden-weight.json) · The supplied input hides a wrong coefficient. A basis vector exposes it.<br>给定输入未触及错误权重，换成基向量就能发现。

```sh
lake exe lora examples/bad/hidden-weight.json
```

Expected exit 1 · 预期退出码 1 · `"witness_input":["0","0","1"]`

### lean-resharding

[`b7c6b19c2`](https://github.com/shencebebetterme/lean-resharding/tree/b7c6b19c23743e6c135f1b636ffd075be9ce1afa) · [中文](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/README.zh-CN.md) · Extended · 扩展 · 18 modules · 312 declarations

Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name.<br>
核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。

[`next_step`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/Reshard/Optimizer.lean#L189) · [`examples/optimizer/adam.json`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/examples/optimizer/adam.json)

```sh
.lake/build/bin/resume check examples/optimizer/adam.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/examples/optimizer/positional.json) · Positional loading swaps the states of equal-shaped parameters.<br>按位置加载时，同形参数的优化器状态被互换。

```sh
.lake/build/bin/resume check examples/optimizer/positional.json
```

Expected exit 1 · 预期退出码 1 · `optimizer state came from`

**Implementation replay · 实现重放**

Follow a rank-local PyTorch DTensor value to a byte of a Hugging Face shard.<br>
把 PyTorch DTensor 的进程局部值追溯到 Hugging Face 分片里的具体字节。

[`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/Reshard/Dense.lean#L177) · [`examples/hf/restore.json`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/examples/hf/restore.json)

```sh
.lake/build/bin/reshard restore examples/hf/restore.json examples/hf/model.safetensors.index.json
```

Exit 0 · 退出码 0 · `"values_checked":85`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/examples/hf/swapped.index.json) · The reader still loads the weights after two index entries trade files.<br>索引把两项权重指向了对方的文件，读取器依然能恢复原值。

```sh
.lake/build/bin/reshard restore examples/hf/restore.json examples/hf/swapped.index.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"index_mismatch"`

## Data & weights · 数据与权重

### lean-parquet

[`b2c92434a`](https://github.com/shencebebetterme/lean-parquet/tree/b2c92434aeed64c4a3417876f69767e52be7996e) · [中文](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/README.zh-CN.md) · New · 新建 · 1 modules · 148 declarations

Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight.<br>
按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。

[`accepted_preserves_scan`](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/Parquet.lean#L164) · [`examples/midnight-safe.json`](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/examples/midnight-safe.json)

```sh
.lake/build/bin/parquet-prune examples/midnight-safe.json
```

Exit 0 · 退出码 0 · `"accepted":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/examples/midnight-unsafe.json) · Casting the timestamp bounds to time of day hides the midnight match.<br>只转换时间戳上下界会漏掉午夜的匹配行。

```sh
.lake/build/bin/parquet-prune examples/midnight-unsafe.json
```

Expected exit 1 · 预期退出码 1 · `"lost":[[0,1]]`

### lean-apache-arrow

[`96947a5c1`](https://github.com/shencebebetterme/lean-apache-arrow/tree/96947a5c10e0ac3f07822fca166af0af57b7e282) · [中文](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/README.zh-CN.md) · Existing · 已有 · 39 modules · 1,485 declarations

Compare Arrow results by ID. All four rows move but the predictions still match.<br>
按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。

[`alignment`](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/Arrow/Keyed.lean#L211) · [`examples/keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/examples/keyed-shuffled.json)

```sh
.lake/build/bin/arrow-slice --by-id examples/keyed-shuffled.json
```

Exit 0 · 退出码 0 · `"moved_count":4`

### lean-safetensors

[`ad8c72bbc`](https://github.com/shencebebetterme/lean-safetensors/tree/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32) · [中文](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/README.zh-CN.md) · Existing · 已有 · 37 modules · 1,515 declarations

Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63.<br>
核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。

[`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/SafeTensors/BF16Matrix.lean#L213) · [`examples/qwen_int8_excerpt.py`](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/examples/qwen_int8_excerpt.py)

```sh
python3 -S examples/qwen_int8_excerpt.py
```

Exit 0 · 退出码 0 · `1,075 supplied half-peak positions`

### lean-dlpack

[`bc24607f0`](https://github.com/shencebebetterme/lean-dlpack/tree/bc24607f0ff4c15b8fbbe6db9dc956db68373586) · [中文](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/README.zh-CN.md) · Existing · 已有 · 9 modules · 387 declarations

Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds.<br>
检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。

[`every_read`](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/DLPack/Exchange.lean#L80) · [`examples/square.json`](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/examples/square.json)

```sh
.lake/build/bin/dlpack-check examples/square.json
```

Exit 1 · 退出码 1 · `address_mismatch` · Expected rejection / 预期拒绝

### lean-mxfp4-convert

[`28c0c5486`](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/28c0c548601608b700dffde6c69e7c9c037223bf) · [中文](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/README.zh-CN.md) · Existing · 已有 · 8 modules · 265 declarations

Verify GPT-OSS gate/up repacking preserves the exact affine map on finite BF16 inputs.<br>
核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。

[`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/ModelConversion/Activation.lean#L49) · [`examples/GptOss.lean`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/examples/GptOss.lean)

```sh
lake env lean examples/GptOss.lean
```

Exit 0 · 退出码 0

## Inference & compilers · 编译与推理

### lean-stablehlo

[`0d2bb3498`](https://github.com/shencebebetterme/lean-stablehlo/tree/0d2bb3498c9cd3ab375d5350a267b07316dbc0da) · [中文](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/README.zh-CN.md) · Extended · 扩展 · 41 modules · 1,334 declarations

Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export.<br>
核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。

[`Request.inputs`](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/StableHLO/Profile.lean#L97) · [`examples/profile/aligned.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/examples/profile/aligned.json)

```sh
python3 tools/check_profile.py examples/profile/aligned.json
```

Exit 0 · 退出码 0 · `preserved`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/examples/profile/dense.json) · The dense profile admits a shape outside the export guards.<br>连续取值的部署范围允许不满足导出约束的形状。

```sh
python3 tools/check_profile.py examples/profile/dense.json
```

Expected exit 1 · 预期退出码 1 · `rejected`

### lean-microscaling

[`8a2569929`](https://github.com/shencebebetterme/lean-microscaling/tree/8a2569929a7d27fdabb7b46f2fc50120944d687f) · [中文](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/README.zh-CN.md) · Existing · 已有 · 54 modules · 1,562 declarations

Bound the difference between two successful MXFP4 × Q8_0 reductions of the same blocks.<br>
比较 GGML 中同一批 MXFP4 × Q8_0 分块的两种求和方式，给出结果差异上界。

[`drift`](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/Microscaling/GGML/Reduce.lean#L165) · [`examples/ggml.batch`](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/examples/ggml.batch)

```sh
.lake/build/bin/mx demo ggml
```

Exit 0 · 退出码 0 · `abs_error`

### lean-quantization

[`e5de9909e`](https://github.com/shencebebetterme/lean-quantization/tree/e5de9909e497565362a5014043924a3bdb13fd01) · [中文](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/README.zh-CN.md) · Existing · 已有 · 78 modules · 3,053 declarations

Prove that a single modeled TOSA rescale cannot reproduce ONNX rounding at scale ½ for every INT8 input.<br>
证明在比例 ½ 时，模型中的单次 TOSA 缩放无法对所有 INT8 输入复现 ONNX 舍入。

[`no_single_rescale`](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/Quantization/Obstruction.lean#L49) · [`examples/tosa/Half.lean`](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/examples/tosa/Half.lean)

```sh
lake env lean examples/tosa/Half.lean
```

Exit 0 · 退出码 0

### lean-quant-audit

[`87ad7cc9e`](https://github.com/shencebebetterme/lean-quant-audit/tree/87ad7cc9e0e500799b4b9714ab12a296ae9e048b) · [中文](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/README.zh-CN.md) · Existing · 已有 · 9 modules · 296 declarations

Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal.<br>
核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。

[`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/DeploymentAudit/Plan.lean#L236) · [`examples/fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/examples/fanout.repaired.json)

```sh
./lean-audit verify examples/fanout.json examples/fanout.repaired.json
```

Exit 0 · 退出码 0 · `"replayed": true`

### lean-moe-routing

[`9691529fb`](https://github.com/shencebebetterme/lean-moe-routing/tree/9691529fb3138c0881cd81b7399a6e767c94df5f) · [中文](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/README.zh-CN.md) · Extended · 扩展 · 12 modules · 243 declarations

Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference.<br>
追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。

[`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/Moe/Parallel.lean#L165) · [`examples/ep.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/examples/ep.json)

```sh
lake exe moe --ep examples/ep.json examples/ep-transport.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/examples/ep-transport-bad.json) · The exchange disagrees with the expected expert jobs or responses.<br>通信记录与应分发的任务或返回的专家结果不一致。

```sh
lake exe moe --ep examples/ep.json examples/ep-transport-bad.json
```

Expected exit 1 · 预期退出码 1 · `transport`

## Wallets & Web3 · 钱包与 Web3

### lean-reorg

[`b8fbc6f79`](https://github.com/shencebebetterme/lean-reorg/tree/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838) · [中文](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/README.zh-CN.md) · New · 新建 · 4 modules · 56 declarations

Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs.<br>
重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。

[`recovery`](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/Reorg/Model.lean#L83) · [`examples/fork-replay.json`](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/examples/fork-replay.json)

```sh
.lake/build/bin/reorg examples/fork-replay.json
```

Exit 0 · 退出码 0 · `"indexed":3`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/examples/missing-backfill.json) · An interrupted backfill misses the third canonical log.<br>断线后的补扫漏掉了第三条规范链日志。

```sh
.lake/build/bin/reorg examples/missing-backfill.json
```

Expected exit 1 · 预期退出码 1 · `"firstDifference":2`

### lean-wallet-calls

[`03863c797`](https://github.com/shencebebetterme/lean-wallet-calls/tree/03863c797846a91dc1256088c254e9879e1966eb) · [中文](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/README.zh-CN.md) · Extended · 扩展 · 13 modules · 414 declarations

Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks.<br>
核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。

[`confirmed_attribution`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/Wallet/Audit.lean#L172) · [`examples/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/examples/atomic.json)

```sh
lake exe wallet examples/atomic.json
```

Exit 0 · 退出码 0 · `"receipts":2`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/examples/unsafe-fallback.json) · A client attempts separate transactions despite a mandatory atomic batch.<br>调用方要求原子执行，客户端却尝试拆成独立交易。

```sh
lake exe wallet examples/unsafe-fallback.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"serial_fallback"`

**Implementation replay · 实现重放**

Bind viem requests to Anvil Multicall frames and four logs, including identical calls.<br>
核对 viem 请求、Anvil 的 Multicall 执行帧及四条日志，区分内容相同的调用。

[`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/Wallet/Evm.lean#L254) · [`examples/evm/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/examples/evm/atomic.json)

```sh
.lake/build/bin/wallet --evm examples/evm/atomic.json
```

Exit 0 · 退出码 0 · `"logOwners":[0,0,1,1]`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/examples/evm/mismatch.json) · The request changed while its receipt and journal stayed the same.<br>回执和执行日志保持不变，请求数据却被改写。

```sh
.lake/build/bin/wallet --evm examples/evm/mismatch.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"calldata"`

### lean-erc7683

[`5b8b0978c`](https://github.com/shencebebetterme/lean-erc7683/tree/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a) · [中文](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/README.zh-CN.md) · Existing · 已有 · 6 modules · 334 declarations

Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints.<br>
重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。

[`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/Intents/Check.lean#L48) · [`examples/filled.json`](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/examples/filled.json)

```sh
lake exe intents examples/filled.json
```

Exit 0 · 退出码 0 · `"outcome":"fulfilled"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/examples/wrong-recipient.json) · The amounts balance, but the payment goes to the wrong recipient.<br>金额平衡，收款人却与订单不符。

```sh
lake exe intents examples/wrong-recipient.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"invalidTransition"`

### lean-agent-payments

[`e809b365f`](https://github.com/shencebebetterme/lean-agent-payments/tree/e809b365ff69dbd5a5b9d5009b689841844f954e) · [中文](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/README.zh-CN.md) · Existing · 已有 · 18 modules · 752 declarations

Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit.<br>
重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。

[`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/Payments/Recovery.lean#L178) · [`examples/durable.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/examples/durable.json)

```sh
lake exe payments examples/durable.json
```

Exit 0 · 退出码 0 · `"acked"`

### lean-erc-vaults

[`42c70b13c`](https://github.com/shencebebetterme/lean-erc-vaults/tree/42c70b13cd907595ad81131832e0b057145636ef) · [中文](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/README.zh-CN.md) · Extended · 扩展 · 31 modules · 1,332 declarations

Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark.<br>
重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。

[`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/Vault/Accrual/Ledger.lean#L123) · [`examples/accrual.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/examples/accrual.evm.json)

```sh
.lake/build/bin/vault examples/accrual.evm.json
```

Exit 0 · 退出码 0 · `"checked":8`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/examples/accrual-invalid.json) · The reported accounting differs from the policy at step index 3.<br>下标为 3 的会计记录不符合计费策略。

```sh
.lake/build/bin/vault examples/accrual-invalid.json
```

Expected exit 1 · 预期退出码 1 · `"mismatch":3`

### lean-eth-requests

[`16db986a4`](https://github.com/shencebebetterme/lean-eth-requests/tree/16db986a4c34341e9855d50a67a7202b607c8d96) · [中文](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/README.zh-CN.md) · Existing · 已有 · 11 modules · 420 declarations

Locate the first malformed Prague request and see how a type-only entry affects the commitment input.<br>
定位首个格式错误的 Prague 请求，比较只有类型字节的记录在 RPC 与承诺输入中的处理。

[`first_fault`](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/Prague/Diagnostics.lean#L57) · [`examples/tag-only.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/examples/tag-only.json)

```sh
lake exe requests examples/tag-only.json
```

Exit 0 · 退出码 0 · `EmptyExecutionRequest`

## Implementation correctness · 实现正确性

### lean-crypto-tactics

[`80bd3902a`](https://github.com/shencebebetterme/lean-crypto-tactics/tree/80bd3902a5379a50b438d66328c0f3707ede5fdf) · [中文](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/docs/zh.md) · Existing · 已有 · 11 modules · 214 declarations

Turn a finite table check into a proof and test the first row where a bad claim fails.<br>
把有限查表转成证明，并用反例检查错误断言最先在哪一行失败。

[`range`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/CryptoAutomation/Table.lean#L10) · [`tests/Tables.lean`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/tests/Tables.lean)

```sh
lake env lean tests/Tables.lean
```

Exit 0 · 退出码 0

### lean-ml-dsa-codec

[`4eec41f6f`](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/4eec41f6f2059e4f4f1165deed1429eb821396c2) · [中文](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/docs/zh.md) · Existing · 已有 · 19 modules · 468 declarations

Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte.<br>
证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。

[`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/MlDsa/Rust.lean#L146) · [`tests/HintDemo.lean`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/tests/HintDemo.lean)

```sh
lake env lean tests/HintDemo.lean
```

Exit 0 · 退出码 0 · `rejected at row 0`

### lean-ml-kem-ntt

[`f5e8c42d8`](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2) · [中文](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/docs/zh.md) · Existing · 已有 · 64 modules · 1,602 declarations

Check that the modeled ML-KEM multiplication routine agrees with its polynomial specification.<br>
核对 ML-KEM 乘法的对象代码模型，证明结果符合多项式规格。

[`product_correct`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/MlKem/Object/Refinement.lean#L74) · [`tests/Smoke.lean`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/tests/Smoke.lean)

```sh
lake env lean tests/Smoke.lean
```

Exit 0 · 退出码 0
