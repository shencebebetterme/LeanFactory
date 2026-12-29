# Project reference · 项目运行手册

[Validation](README.md) · [复现说明](README.zh-CN.md) · [Examples](evidence/examples.json) · [Library audit](evidence/coverage.json)

**21 repositories · 500 modules · 16,273 theorem declarations**

Run `lake build` in the linked revision before each command. A Lean file may pass silently. The examples below were checked locally. You can also run `python3 factory.py demo start` from the hub after cloning that route.

在对应版本的项目根目录先执行 `lake build`，再运行示例。Lean 文件通过时可以没有输出。克隆入门路线后，也可在总仓库执行 `python3 factory.py demo start`。

Counts cover all audited library modules, including generated and private lemmas. The hub’s [joint proof](examples/README.md) is separate. 计数含自动生成和私有引理，[联合证明](examples/README.zh-CN.md)单列。声明数量无法衡量标准覆盖率。

## Selected runs · 按路线复现

| Selector | Example group · 组合 | Run order · 顺序 |
|---|---|---|
| `start` | Start with a wrong address, then follow a token to an expert<br>从读错地址开始，跟着一个 token 找到专家 | [ai-labs](#lean-ai-labs) → [dlpack](#lean-dlpack) → [moe-routing](#lean-moe-routing) |
| `finetune` | Pack examples, merge a LoRA adapter and reload the checkpoint<br>打包样本、合并 LoRA 适配器，再换分片加载权重 | [seq-packing](#lean-seq-packing) → [lora](#lean-lora) → [resharding](#lean-resharding) |
| `release` | Follow a checkpoint through conversion, repair and routing<br>从权重文件一路读到格式转换、修复与路由 | [safetensors](#lean-safetensors) → [mxfp4-convert](#lean-mxfp4-convert) → [quant-audit](#lean-quant-audit) → [moe-routing](#lean-moe-routing) |
| `ledger` | Read wallet traces, orders and share accounting<br>从钱包批次读到订单结算、预算与金库份额 | [wallet-calls](#lean-wallet-calls) → [erc7683](#lean-erc7683) → [agent-payments](#lean-agent-payments) → [erc-vaults](#lean-erc-vaults) |
| `source` | Go from finite tables to an implementation proof<br>从有限查表读到实现正确性证明 | [crypto-tactics](#lean-crypto-tactics) → [ml-dsa-codec](#lean-ml-dsa-codec) → [ml-kem-ntt](#lean-ml-kem-ntt) |

## Training & teaching · 训练与教学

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

[`d10e733dc`](https://github.com/shencebebetterme/lean-seq-packing/tree/d10e733dc3bb9fb8bb8a98c7c45d95556f78bd09) · [中文](https://github.com/shencebebetterme/lean-seq-packing/blob/d10e733dc3bb9fb8bb8a98c7c45d95556f78bd09/README.zh-CN.md) · New · 新建 · 6 modules · 148 declarations

Check cu_seqlens, position resets, causal attention and shifted loss against separate unpadded samples.<br>
检查 cu_seqlens 和位置重置，验证打包后的注意力与移位损失不会越过样本边界。

[`packing_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/d10e733dc3bb9fb8bb8a98c7c45d95556f78bd09/Packing/Equivalence.lean#L58) · [`examples/transformers.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/d10e733dc3bb9fb8bb8a98c7c45d95556f78bd09/examples/transformers.json)

```sh
lake exe packing examples/transformers.json
```

Exit 0 · 退出码 0 · `"supervised":3`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/d10e733dc3bb9fb8bb8a98c7c45d95556f78bd09/examples/unmasked-boundary.json) · The first token of the next sample becomes a training target across the boundary.<br>下一个样本的首 token 被当作上一个样本的预测目标。

```sh
lake exe packing examples/unmasked-boundary.json
```

Expected exit 1 · 预期退出码 1 · `"expected":-100`

### lean-lora

[`2440b53f8`](https://github.com/shencebebetterme/lean-lora/tree/2440b53f886183afd0c0aa5fbded9b5e34cfcef4) · [中文](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/README.zh-CN.md) · New · 新建 · 7 modules · 81 declarations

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

[`6e13f6ffa`](https://github.com/shencebebetterme/lean-resharding/tree/6e13f6ffad96d5d778f5e8294478ebeed001d1f7) · [中文](https://github.com/shencebebetterme/lean-resharding/blob/6e13f6ffad96d5d778f5e8294478ebeed001d1f7/README.zh-CN.md) · New · 新建 · 11 modules · 157 declarations

Reconstruct checkpoint shards by global coordinate. Replay six PyTorch DCP reads from two writers to three readers.<br>
按全局坐标重组分布式权重。重放两个进程写入、三个进程加载时的六条 PyTorch DCP 复制记录。

[`checkRanks_local_reassembles`](https://github.com/shencebebetterme/lean-resharding/blob/6e13f6ffad96d5d778f5e8294478ebeed001d1f7/Reshard/Distributed.lean#L72) · [`examples/dcp.json`](https://github.com/shencebebetterme/lean-resharding/blob/6e13f6ffad96d5d778f5e8294478ebeed001d1f7/examples/dcp.json)

```sh
lake exe reshard replay examples/dcp.json examples/values.json
```

Exit 0 · 退出码 0 · `"values_checked":35`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-resharding/blob/6e13f6ffad96d5d778f5e8294478ebeed001d1f7/examples/shifted.json) · Every destination has one writer, but the second shard copies the wrong source cells.<br>每个位置都只写了一次，第二个分片却重复读取了源数据的前半段。

```sh
lake exe reshard check examples/shifted.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"changed_read"`

## Data & weights · 数据与权重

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

[`8ce6efa60`](https://github.com/shencebebetterme/lean-stablehlo/tree/8ce6efa609569a7c08135e06b6bbecbf3f85600f) · [中文](https://github.com/shencebebetterme/lean-stablehlo/blob/8ce6efa609569a7c08135e06b6bbecbf3f85600f/README.zh-CN.md) · Existing · 已有 · 40 modules · 1,308 declarations

Check static StableHLO rewrites. Find when a grouped-query attention layout selects the wrong head.<br>
核对 StableHLO 静态改写，判断分组查询注意力在哪些布局下会取错头。

[`compatible_iff`](https://github.com/shencebebetterme/lean-stablehlo/blob/8ce6efa609569a7c08135e06b6bbecbf3f85600f/StableHLO/GQA.lean#L117) · [`tests/GQA.lean`](https://github.com/shencebebetterme/lean-stablehlo/blob/8ce6efa609569a7c08135e06b6bbecbf3f85600f/tests/GQA.lean)

```sh
lake env lean tests/GQA.lean
```

Exit 0 · 退出码 0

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

[`17709e7da`](https://github.com/shencebebetterme/lean-moe-routing/tree/17709e7dafcd98d0a5112b86d830fdf0bfa07dd5) · [中文](https://github.com/shencebebetterme/lean-moe-routing/blob/17709e7dafcd98d0a5112b86d830fdf0bfa07dd5/README.zh-CN.md) · Existing · 已有 · 10 modules · 211 declarations

Find the minimum expert capacity that prevents drops under bounded integer score changes.<br>
给定整数分数扰动范围，求保证路由不丢任务的最小统一专家容量。

[`robust_capacity_iff`](https://github.com/shencebebetterme/lean-moe-routing/blob/17709e7dafcd98d0a5112b86d830fdf0bfa07dd5/Moe/RobustCapacity.lean#L175) · [`examples/tie.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/17709e7dafcd98d0a5112b86d830fdf0bfa07dd5/examples/tie.json)

```sh
lake exe moe examples/tie.json
```

Exit 0 · 退出码 0 · `"epsilon":1`

## Wallets & Web3 · 钱包与 Web3

### lean-wallet-calls

[`5921a26eb`](https://github.com/shencebebetterme/lean-wallet-calls/tree/5921a26eb3374214fce9998dd92a405fdb7ea1fa) · [中文](https://github.com/shencebebetterme/lean-wallet-calls/blob/5921a26eb3374214fce9998dd92a405fdb7ea1fa/README.zh-CN.md) · New · 新建 · 7 modules · 209 declarations

Check EIP-5792 capability negotiation, atomicRequired and fallback. Account for three calls across two receipts.<br>
核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪三次调用如何对应两份回执。

[`confirmed_attribution`](https://github.com/shencebebetterme/lean-wallet-calls/blob/5921a26eb3374214fce9998dd92a405fdb7ea1fa/Wallet/Audit.lean#L172) · [`examples/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/5921a26eb3374214fce9998dd92a405fdb7ea1fa/examples/atomic.json)

```sh
lake exe wallet examples/atomic.json
```

Exit 0 · 退出码 0 · `"receipts":2`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/5921a26eb3374214fce9998dd92a405fdb7ea1fa/examples/unsafe-fallback.json) · A client attempts separate transactions despite a mandatory atomic batch.<br>调用方要求原子执行，客户端却尝试拆成独立交易。

```sh
lake exe wallet examples/unsafe-fallback.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"serial_fallback"`

### lean-erc7683

[`5b8b0978c`](https://github.com/shencebebetterme/lean-erc7683/tree/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a) · [中文](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/README.zh-CN.md) · New · 新建 · 6 modules · 334 declarations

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

[`e3bea58dc`](https://github.com/shencebebetterme/lean-erc-vaults/tree/e3bea58dc6956408bee24e02692bdebd50f62761) · [中文](https://github.com/shencebebetterme/lean-erc-vaults/blob/e3bea58dc6956408bee24e02692bdebd50f62761/README.zh-CN.md) · Extended · 扩展 · 29 modules · 1,276 declarations

Track one ERC-7575 share token across two asset entries. Separate quantity conservation from rounding value at fixed prices.<br>
追踪 ERC-7575 两种资产共用的份额，分别核对数量守恒和固定价格假设下的舍入差额。

[`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/e3bea58dc6956408bee24e02692bdebd50f62761/Vault/Multi/Accounting.lean#L226) · [`examples/multi.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/e3bea58dc6956408bee24e02692bdebd50f62761/examples/multi.json)

```sh
lake exe vault examples/multi.json
```

Exit 0 · 退出码 0 · `"dust":"12"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/e3bea58dc6956408bee24e02692bdebd50f62761/examples/multi-invalid.json) · The second asset entry advertises a different share token.<br>第二种资产的入口声明了不同的份额代币。

```sh
lake exe vault examples/multi-invalid.json
```

Expected exit 2 · 预期退出码 2 · `inconsistent ERC-7575 entry`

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
