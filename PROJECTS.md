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
| `finetune` | Pack examples, merge a LoRA adapter and reload the checkpoint<br>打包样本、合并 LoRA 适配器，再换分片加载权重 | [packing](#lean-packing) → [lora](#lean-lora) → [reshard](#lean-reshard) |
| `release` | Follow a checkpoint through conversion, repair and routing<br>从权重文件一路读到格式转换、修复与路由 | [safetensors](#lean-safetensors) → [mxfp4-convert](#lean-mxfp4-convert) → [quant-audit](#lean-quant-audit) → [moe-routing](#lean-moe-routing) |
| `ledger` | Read wallet traces, orders and share accounting<br>从钱包批次读到订单结算、预算与金库份额 | [wallet](#lean-wallet) → [intents](#lean-intents) → [agent-payments](#lean-agent-payments) → [erc-vaults](#lean-erc-vaults) |
| `source` | Go from finite tables to an implementation proof<br>从有限查表读到实现正确性证明 | [crypto-automation](#lean-crypto-automation) → [ml-dsa-codec](#lean-ml-dsa-codec) → [ml-kem-ntt](#lean-ml-kem-ntt) |

## Training & teaching · 训练与教学

### lean-ai-labs

[`4c1f2dc7a`](https://github.com/shencebebetterme/lean-ai-labs/tree/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e) · [中文](https://github.com/shencebebetterme/lean-ai-labs/blob/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e/README.zh-CN.md) · Existing · 已有 · 27 modules · 530 declarations

Eight short labs. See why 512 GPU addresses need at least nine binary probes.<br>
八个教学实验。从 512 个 GPU 地址入手，证明至少需要九组二值探针。

[`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e/MiniGPU/LowerBound.lean#L51) · [`MiniGPU/Demo.lean`](https://github.com/shencebebetterme/lean-ai-labs/blob/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e/MiniGPU/Demo.lean)

```sh
lake exe academy MiniGPU
```

Exit 0 · 退出码 0 · `different_addresses = 504`

### lean-packing

[`40dcd75c2`](https://github.com/shencebebetterme/lean-packing/tree/40dcd75c2bd843bf999dbeee76994bfb82c2f802) · [中文](https://github.com/shencebebetterme/lean-packing/blob/40dcd75c2bd843bf999dbeee76994bfb82c2f802/README.zh-CN.md) · New · 新建 · 6 modules · 148 declarations

Check cu_seqlens, position resets, causal attention and shifted loss against separate unpadded samples.<br>
检查 cu_seqlens 和位置重置，验证打包后的注意力与移位损失不会越过样本边界。

[`packing_equivalence`](https://github.com/shencebebetterme/lean-packing/blob/40dcd75c2bd843bf999dbeee76994bfb82c2f802/Packing/Equivalence.lean#L58) · [`examples/transformers.json`](https://github.com/shencebebetterme/lean-packing/blob/40dcd75c2bd843bf999dbeee76994bfb82c2f802/examples/transformers.json)

```sh
lake exe packing examples/transformers.json
```

Exit 0 · 退出码 0 · `"supervised":3`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-packing/blob/40dcd75c2bd843bf999dbeee76994bfb82c2f802/examples/unmasked-boundary.json) · The first token of the next sample becomes a training target across the boundary.<br>下一个样本的首 token 被当作上一个样本的预测目标。

```sh
lake exe packing examples/unmasked-boundary.json
```

Expected exit 1 · 预期退出码 1 · `"expected":-100`

### lean-lora

[`8672d04ab`](https://github.com/shencebebetterme/lean-lora/tree/8672d04ab10740c70f4638162dc808b8775cea96) · [中文](https://github.com/shencebebetterme/lean-lora/blob/8672d04ab10740c70f4638162dc808b8775cea96/README.zh-CN.md) · New · 新建 · 7 modules · 81 declarations

Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.<br>
检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。

[`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/8672d04ab10740c70f4638162dc808b8775cea96/Lora/Merge.lean#L136) · [`examples/conv1d/case.json`](https://github.com/shencebebetterme/lean-lora/blob/8672d04ab10740c70f4638162dc808b8775cea96/examples/conv1d/case.json)

```sh
lake exe lora examples/conv1d/case.json
```

Exit 0 · 退出码 0 · `"scale":"3/2"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-lora/blob/8672d04ab10740c70f4638162dc808b8775cea96/examples/bad/hidden-weight.json) · The supplied input hides a wrong coefficient. A basis vector exposes it.<br>给定输入未触及错误权重，换成基向量就能发现。

```sh
lake exe lora examples/bad/hidden-weight.json
```

Expected exit 1 · 预期退出码 1 · `"witness_input":["0","0","1"]`

### lean-reshard

[`725b22ea4`](https://github.com/shencebebetterme/lean-reshard/tree/725b22ea4f2636a3c09579db333473e5e878832a) · [中文](https://github.com/shencebebetterme/lean-reshard/blob/725b22ea4f2636a3c09579db333473e5e878832a/README.zh-CN.md) · New · 新建 · 11 modules · 157 declarations

Reconstruct checkpoint shards by global coordinate. Replay six PyTorch DCP reads from two writers to three readers.<br>
按全局坐标重组分布式权重。重放两个进程写入、三个进程加载时的六条 PyTorch DCP 复制记录。

[`checkRanks_local_reassembles`](https://github.com/shencebebetterme/lean-reshard/blob/725b22ea4f2636a3c09579db333473e5e878832a/Reshard/Distributed.lean#L72) · [`examples/dcp.json`](https://github.com/shencebebetterme/lean-reshard/blob/725b22ea4f2636a3c09579db333473e5e878832a/examples/dcp.json)

```sh
lake exe reshard replay examples/dcp.json examples/values.json
```

Exit 0 · 退出码 0 · `"values_checked":35`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-reshard/blob/725b22ea4f2636a3c09579db333473e5e878832a/examples/shifted.json) · Every destination has one writer, but the second shard copies the wrong source cells.<br>每个位置都只写了一次，第二个分片却重复读取了源数据的前半段。

```sh
lake exe reshard check examples/shifted.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"changed_read"`

## Data & weights · 数据与权重

### lean-apache-arrow

[`03ec77e92`](https://github.com/shencebebetterme/lean-apache-arrow/tree/03ec77e92d0355669540bbee49064ad977bda4b6) · [中文](https://github.com/shencebebetterme/lean-apache-arrow/blob/03ec77e92d0355669540bbee49064ad977bda4b6/README.zh-CN.md) · Existing · 已有 · 39 modules · 1,485 declarations

Compare Arrow results by ID. All four rows move but the predictions still match.<br>
按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。

[`alignment`](https://github.com/shencebebetterme/lean-apache-arrow/blob/03ec77e92d0355669540bbee49064ad977bda4b6/Arrow/Keyed.lean#L211) · [`examples/keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/03ec77e92d0355669540bbee49064ad977bda4b6/examples/keyed-shuffled.json)

```sh
.lake/build/bin/arrow-slice --by-id examples/keyed-shuffled.json
```

Exit 0 · 退出码 0 · `"moved_count":4`

### lean-safetensors

[`1b64edc6d`](https://github.com/shencebebetterme/lean-safetensors/tree/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5) · [中文](https://github.com/shencebebetterme/lean-safetensors/blob/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5/README.zh-CN.md) · Existing · 已有 · 37 modules · 1,515 declarations

Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63.<br>
核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。

[`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5/SafeTensors/BF16Matrix.lean#L213) · [`examples/qwen_int8_excerpt.py`](https://github.com/shencebebetterme/lean-safetensors/blob/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5/examples/qwen_int8_excerpt.py)

```sh
python3 -S examples/qwen_int8_excerpt.py
```

Exit 0 · 退出码 0 · `1,075 supplied half-peak positions`

### lean-dlpack

[`c742add9a`](https://github.com/shencebebetterme/lean-dlpack/tree/c742add9a1c9fc9d29d5ae0cb5897301df544469) · [中文](https://github.com/shencebebetterme/lean-dlpack/blob/c742add9a1c9fc9d29d5ae0cb5897301df544469/README.zh-CN.md) · Existing · 已有 · 9 modules · 387 declarations

Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds.<br>
检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。

[`every_read`](https://github.com/shencebebetterme/lean-dlpack/blob/c742add9a1c9fc9d29d5ae0cb5897301df544469/DLPack/Exchange.lean#L80) · [`examples/square.json`](https://github.com/shencebebetterme/lean-dlpack/blob/c742add9a1c9fc9d29d5ae0cb5897301df544469/examples/square.json)

```sh
.lake/build/bin/dlpack-check examples/square.json
```

Exit 1 · 退出码 1 · `address_mismatch` · Expected rejection / 预期拒绝

### lean-mxfp4-convert

[`25e2f4383`](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe) · [中文](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe/README.zh-CN.md) · Existing · 已有 · 8 modules · 265 declarations

Verify GPT-OSS gate/up repacking preserves the exact affine map on finite BF16 inputs.<br>
核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。

[`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe/ModelConversion/Activation.lean#L49) · [`examples/GptOss.lean`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe/examples/GptOss.lean)

```sh
lake env lean examples/GptOss.lean
```

Exit 0 · 退出码 0

## Inference & compilers · 编译与推理

### lean-stablehlo

[`7f0b43051`](https://github.com/shencebebetterme/lean-stablehlo/tree/7f0b4305106b8c9bcb384eb9efc404fb68674446) · [中文](https://github.com/shencebebetterme/lean-stablehlo/blob/7f0b4305106b8c9bcb384eb9efc404fb68674446/README.zh-CN.md) · Existing · 已有 · 40 modules · 1,308 declarations

Check static StableHLO rewrites. Find when a grouped-query attention layout selects the wrong head.<br>
核对 StableHLO 静态改写，判断分组查询注意力在哪些布局下会取错头。

[`compatible_iff`](https://github.com/shencebebetterme/lean-stablehlo/blob/7f0b4305106b8c9bcb384eb9efc404fb68674446/StableHLO/GQA.lean#L117) · [`tests/GQA.lean`](https://github.com/shencebebetterme/lean-stablehlo/blob/7f0b4305106b8c9bcb384eb9efc404fb68674446/tests/GQA.lean)

```sh
lake env lean tests/GQA.lean
```

Exit 0 · 退出码 0

### lean-microscaling

[`3b2e745df`](https://github.com/shencebebetterme/lean-microscaling/tree/3b2e745df3eb725bef56ff640f32a79d9219e107) · [中文](https://github.com/shencebebetterme/lean-microscaling/blob/3b2e745df3eb725bef56ff640f32a79d9219e107/README.zh-CN.md) · Existing · 已有 · 54 modules · 1,562 declarations

Bound the difference between two successful MXFP4 × Q8_0 reductions of the same blocks.<br>
比较 GGML 中同一批 MXFP4 × Q8_0 分块的两种求和方式，给出结果差异上界。

[`drift`](https://github.com/shencebebetterme/lean-microscaling/blob/3b2e745df3eb725bef56ff640f32a79d9219e107/Microscaling/GGML/Reduce.lean#L165) · [`examples/ggml.batch`](https://github.com/shencebebetterme/lean-microscaling/blob/3b2e745df3eb725bef56ff640f32a79d9219e107/examples/ggml.batch)

```sh
.lake/build/bin/mx demo ggml
```

Exit 0 · 退出码 0 · `abs_error`

### lean-quantization

[`8344cfbba`](https://github.com/shencebebetterme/lean-quantization/tree/8344cfbba8ccc2520caba4788a80451295a5ef85) · [中文](https://github.com/shencebebetterme/lean-quantization/blob/8344cfbba8ccc2520caba4788a80451295a5ef85/README.zh-CN.md) · Existing · 已有 · 78 modules · 3,053 declarations

Prove that a single modeled TOSA rescale cannot reproduce ONNX rounding at scale ½ for every INT8 input.<br>
证明在比例 ½ 时，模型中的单次 TOSA 缩放无法对所有 INT8 输入复现 ONNX 舍入。

[`no_single_rescale`](https://github.com/shencebebetterme/lean-quantization/blob/8344cfbba8ccc2520caba4788a80451295a5ef85/Quantization/Obstruction.lean#L49) · [`examples/tosa/Half.lean`](https://github.com/shencebebetterme/lean-quantization/blob/8344cfbba8ccc2520caba4788a80451295a5ef85/examples/tosa/Half.lean)

```sh
lake env lean examples/tosa/Half.lean
```

Exit 0 · 退出码 0

### lean-quant-audit

[`6b4f5a413`](https://github.com/shencebebetterme/lean-quant-audit/tree/6b4f5a4131ea8ff3b807cea388a33871bb00a807) · [中文](https://github.com/shencebebetterme/lean-quant-audit/blob/6b4f5a4131ea8ff3b807cea388a33871bb00a807/README.zh-CN.md) · Existing · 已有 · 9 modules · 296 declarations

Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal.<br>
核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。

[`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/6b4f5a4131ea8ff3b807cea388a33871bb00a807/DeploymentAudit/Plan.lean#L236) · [`examples/fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/6b4f5a4131ea8ff3b807cea388a33871bb00a807/examples/fanout.repaired.json)

```sh
./lean-audit verify examples/fanout.json examples/fanout.repaired.json
```

Exit 0 · 退出码 0 · `"replayed": true`

### lean-moe-routing

[`a03dabbf1`](https://github.com/shencebebetterme/lean-moe-routing/tree/a03dabbf1db480d0878d4504c966c22efe106fdc) · [中文](https://github.com/shencebebetterme/lean-moe-routing/blob/a03dabbf1db480d0878d4504c966c22efe106fdc/README.zh-CN.md) · Existing · 已有 · 10 modules · 211 declarations

Find the minimum expert capacity that prevents drops under bounded integer score changes.<br>
给定整数分数扰动范围，求保证路由不丢任务的最小统一专家容量。

[`robust_capacity_iff`](https://github.com/shencebebetterme/lean-moe-routing/blob/a03dabbf1db480d0878d4504c966c22efe106fdc/Moe/RobustCapacity.lean#L175) · [`examples/tie.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/a03dabbf1db480d0878d4504c966c22efe106fdc/examples/tie.json)

```sh
lake exe moe examples/tie.json
```

Exit 0 · 退出码 0 · `"epsilon":1`

## Wallets & Web3 · 钱包与 Web3

### lean-wallet

[`bae4f45a8`](https://github.com/shencebebetterme/lean-wallet/tree/bae4f45a8aef89a80aba58b74dd02c41698d0629) · [中文](https://github.com/shencebebetterme/lean-wallet/blob/bae4f45a8aef89a80aba58b74dd02c41698d0629/README.zh-CN.md) · New · 新建 · 7 modules · 209 declarations

Check EIP-5792 capability negotiation, atomicRequired and fallback. Account for three calls across two receipts.<br>
核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪三次调用如何对应两份回执。

[`confirmed_attribution`](https://github.com/shencebebetterme/lean-wallet/blob/bae4f45a8aef89a80aba58b74dd02c41698d0629/Wallet/Audit.lean#L172) · [`examples/atomic.json`](https://github.com/shencebebetterme/lean-wallet/blob/bae4f45a8aef89a80aba58b74dd02c41698d0629/examples/atomic.json)

```sh
lake exe wallet examples/atomic.json
```

Exit 0 · 退出码 0 · `"receipts":2`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet/blob/bae4f45a8aef89a80aba58b74dd02c41698d0629/examples/unsafe-fallback.json) · A client attempts separate transactions despite a mandatory atomic batch.<br>调用方要求原子执行，客户端却尝试拆成独立交易。

```sh
lake exe wallet examples/unsafe-fallback.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"serial_fallback"`

### lean-intents

[`222207204`](https://github.com/shencebebetterme/lean-intents/tree/222207204c40b384bba2683387e1d78ae1d270a9) · [中文](https://github.com/shencebebetterme/lean-intents/blob/222207204c40b384bba2683387e1d78ae1d270a9/README.zh-CN.md) · New · 新建 · 6 modules · 334 declarations

Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints.<br>
重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。

[`checked_accounting`](https://github.com/shencebebetterme/lean-intents/blob/222207204c40b384bba2683387e1d78ae1d270a9/Intents/Check.lean#L48) · [`examples/filled.json`](https://github.com/shencebebetterme/lean-intents/blob/222207204c40b384bba2683387e1d78ae1d270a9/examples/filled.json)

```sh
lake exe intents examples/filled.json
```

Exit 0 · 退出码 0 · `"outcome":"fulfilled"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-intents/blob/222207204c40b384bba2683387e1d78ae1d270a9/examples/wrong-recipient.json) · The amounts balance, but the payment goes to the wrong recipient.<br>金额平衡，收款人却与订单不符。

```sh
lake exe intents examples/wrong-recipient.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"invalidTransition"`

### lean-agent-payments

[`5501a774b`](https://github.com/shencebebetterme/lean-agent-payments/tree/5501a774bbc9aad4153cfcb392d9194a3593a262) · [中文](https://github.com/shencebebetterme/lean-agent-payments/blob/5501a774bbc9aad4153cfcb392d9194a3593a262/README.zh-CN.md) · Existing · 已有 · 18 modules · 752 declarations

Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit.<br>
重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。

[`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/5501a774bbc9aad4153cfcb392d9194a3593a262/Payments/Recovery.lean#L178) · [`examples/durable.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/5501a774bbc9aad4153cfcb392d9194a3593a262/examples/durable.json)

```sh
lake exe payments examples/durable.json
```

Exit 0 · 退出码 0 · `"acked"`

### lean-erc-vaults

[`7936bd2d5`](https://github.com/shencebebetterme/lean-erc-vaults/tree/7936bd2d533bdd9139b15c63b218673132c588af) · [中文](https://github.com/shencebebetterme/lean-erc-vaults/blob/7936bd2d533bdd9139b15c63b218673132c588af/README.zh-CN.md) · Extended · 扩展 · 29 modules · 1,276 declarations

Track one ERC-7575 share token across two asset entries. Separate quantity conservation from rounding value at fixed prices.<br>
追踪 ERC-7575 两种资产共用的份额，分别核对数量守恒和固定价格假设下的舍入差额。

[`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7936bd2d533bdd9139b15c63b218673132c588af/Vault/Multi/Accounting.lean#L226) · [`examples/multi.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7936bd2d533bdd9139b15c63b218673132c588af/examples/multi.json)

```sh
lake exe vault examples/multi.json
```

Exit 0 · 退出码 0 · `"dust":"12"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/7936bd2d533bdd9139b15c63b218673132c588af/examples/multi-invalid.json) · The second asset entry advertises a different share token.<br>第二种资产的入口声明了不同的份额代币。

```sh
lake exe vault examples/multi-invalid.json
```

Expected exit 2 · 预期退出码 2 · `inconsistent ERC-7575 entry`

### lean-eth-requests

[`15bbf1a95`](https://github.com/shencebebetterme/lean-eth-requests/tree/15bbf1a95b05a923cb984df86a4631a6bbd81953) · [中文](https://github.com/shencebebetterme/lean-eth-requests/blob/15bbf1a95b05a923cb984df86a4631a6bbd81953/README.zh-CN.md) · Existing · 已有 · 11 modules · 420 declarations

Locate the first malformed Prague request and see how a type-only entry affects the commitment input.<br>
定位首个格式错误的 Prague 请求，比较只有类型字节的记录在 RPC 与承诺输入中的处理。

[`first_fault`](https://github.com/shencebebetterme/lean-eth-requests/blob/15bbf1a95b05a923cb984df86a4631a6bbd81953/Prague/Diagnostics.lean#L57) · [`examples/tag-only.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/15bbf1a95b05a923cb984df86a4631a6bbd81953/examples/tag-only.json)

```sh
lake exe requests examples/tag-only.json
```

Exit 0 · 退出码 0 · `EmptyExecutionRequest`

## Implementation correctness · 实现正确性

### lean-crypto-automation

[`4d69a254e`](https://github.com/shencebebetterme/lean-crypto-automation/tree/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82) · [中文](https://github.com/shencebebetterme/lean-crypto-automation/blob/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82/docs/zh.md) · Existing · 已有 · 11 modules · 214 declarations

Turn a finite table check into a proof and test the first row where a bad claim fails.<br>
把有限查表转成证明，并用反例检查错误断言最先在哪一行失败。

[`range`](https://github.com/shencebebetterme/lean-crypto-automation/blob/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82/CryptoAutomation/Table.lean#L10) · [`tests/Tables.lean`](https://github.com/shencebebetterme/lean-crypto-automation/blob/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82/tests/Tables.lean)

```sh
lake env lean tests/Tables.lean
```

Exit 0 · 退出码 0

### lean-ml-dsa-codec

[`e6bac7889`](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/e6bac7889a4038b31dcdde55cb76b3a418100e12) · [中文](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/e6bac7889a4038b31dcdde55cb76b3a418100e12/docs/zh.md) · Existing · 已有 · 19 modules · 468 declarations

Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte.<br>
证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。

[`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/e6bac7889a4038b31dcdde55cb76b3a418100e12/MlDsa/Rust.lean#L146) · [`tests/HintDemo.lean`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/e6bac7889a4038b31dcdde55cb76b3a418100e12/tests/HintDemo.lean)

```sh
lake env lean tests/HintDemo.lean
```

Exit 0 · 退出码 0 · `rejected at row 0`

### lean-ml-kem-ntt

[`a8ce5015f`](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/a8ce5015f7f4da270cf409a3c4158a788dd3d18e) · [中文](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/a8ce5015f7f4da270cf409a3c4158a788dd3d18e/docs/zh.md) · Existing · 已有 · 64 modules · 1,602 declarations

Check that the modeled ML-KEM multiplication routine agrees with its polynomial specification.<br>
核对 ML-KEM 乘法的对象代码模型，证明结果符合多项式规格。

[`product_correct`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/a8ce5015f7f4da270cf409a3c4158a788dd3d18e/MlKem/Object/Refinement.lean#L74) · [`tests/Smoke.lean`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/a8ce5015f7f4da270cf409a3c4158a788dd3d18e/tests/Smoke.lean)

```sh
lake env lean tests/Smoke.lean
```

Exit 0 · 退出码 0
