# Projects · 项目索引

Each project name links to the checked revision. The short hash opens a proof or guide.
项目名链接到锁定的版本，短提交号链接到对应证明或指南。

## New repositories · 新仓库

| Repository | Coverage · 证明范围 | Modules | Theorems | Source |
|---|---|---:|---:|---|
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/365f083fe3f7102a5477e7e4f02c3518abba975d) | GPT-OSS gate/up layout and affine preservation<br>MXFP4 权重转换与有限 BF16 输入的仿射值保持 | 8 | 265 | [`365f083f`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/365f083fe3f7102a5477e7e4f02c3518abba975d/ModelConversion/Activation.lean) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/3542284be546ba3d8b6ccd4e1614f25b1a0ff2ec) | CPU tensor bounds, affine view comparison and capsule ownership<br>CPU 张量读边界、视图等价和胶囊所有权 | 9 | 387 | [`3542284b`](https://github.com/shencebebetterme/lean-dlpack/blob/3542284be546ba3d8b6ccd4e1614f25b1a0ff2ec/DLPack/Exchange.lean) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/5e2916c54c54075db0c81e67e76e8a0dfd82f538) | All-pairing U8 × S8 repair with minimum residual mass<br>任意配对下的量化投影修复与最小残差绝对值总和 | 9 | 296 | [`5e2916c5`](https://github.com/shencebebetterme/lean-quant-audit/blob/5e2916c54c54075db0c81e67e76e8a0dfd82f538/DeploymentAudit/Plan.lean) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/e45e104ff8598cbefed7cfc61754925bd7ce732d) | Top-k ties, lossless dispatch and exact capacity under perturbations<br>并列分数、无丢弃分发和扰动下的精确容量 | 10 | 211 | [`e45e104f`](https://github.com/shencebebetterme/lean-moe-routing/blob/e45e104ff8598cbefed7cfc61754925bd7ce732d/Moe/RobustCapacity.lean) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/194ab20060af5ef7f81ae9cb71bbd6b4a6f11552) | Eight independent systems lessons with guided proof exercises<br>八个独立教学实验，从 GPU 地址布局到 KV 缓存 | 27 | 530 | [`194ab200`](https://github.com/shencebebetterme/lean-ai-labs/blob/194ab20060af5ef7f81ae9cb71bbd6b4a6f11552/MiniGPU/LowerBound.lean) |

## New work in existing repositories · 现有仓库扩展

| Repository | Coverage · 证明范围 | Modules | Theorems | Source |
|---|---|---:|---:|---|
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/15e9ca3a3628e0a11fb74bd9a7d1fbfb91ade927) | GGML MXFP4 × Q8_0 and per-block CPU rounding<br>GGML 混合点积与逐块舍入 | 54 | 1,562 | [`15e9ca3a`](https://github.com/shencebebetterme/lean-microscaling/blob/15e9ca3a3628e0a11fb74bd9a7d1fbfb91ade927/Microscaling/GGML/README.md) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/b378a851d5b9bd05739b9b4e125639a93a4d18bf) | Offline AP2 and x402 with concurrent checkout and recovery<br>并发预算提交、崩溃恢复和接收端去重 | 18 | 752 | [`b378a851`](https://github.com/shencebebetterme/lean-agent-payments/blob/b378a851d5b9bd05739b9b4e125639a93a4d18bf/docs/durable.zh-CN.md) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/595b66cbd77f0c903ee75db850f835945b6fca70) | ERC-7887 cancellation accounting after partial fills<br>异步金库部分履约后的撤销、领取与退款 | 24 | 1,089 | [`595b66cb`](https://github.com/shencebebetterme/lean-erc-vaults/blob/595b66cbd77f0c903ee75db850f835945b6fca70/docs/cancellation.md) |

## Other pinned projects · 其他已纳入项目

| Repository | Coverage · 证明范围 | Modules | Theorems | Source |
|---|---|---:|---:|---|
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/45ff323dec83add9eb54ab21891c77b05d0556fa) | Record batches, nulls, zero-copy slices and inference outputs<br>列式数据、空值位图、零拷贝切片和推理结果 | 39 | 1,485 | [`45ff323d`](https://github.com/shencebebetterme/lean-apache-arrow/blob/45ff323dec83add9eb54ab21891c77b05d0556fa/docs/proofs.md) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/a8e603b370841984d7eee69e99dc934d49ef19a0) | Checkpoint layout, AWQ and BF16 to INT8 conversion<br>权重文件布局、AWQ 与 BF16 转 INT8 | 37 | 1,515 | [`a8e603b3`](https://github.com/shencebebetterme/lean-safetensors/blob/a8e603b370841984d7eee69e99dc934d49ef19a0/docs/int8.md) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/80cef0f1d41ecfbcf55c7584e9429d4aa438a95e) | Integer inference, ONNX and measured prediction changes<br>整数推理、ONNX 与预测差异 | 78 | 3,053 | [`80cef0f1`](https://github.com/shencebebetterme/lean-quantization/blob/80cef0f1d41ecfbcf55c7584e9429d4aa438a95e/docs/ONNX.md) |
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/5981f4281793019989172bf1db97633526814ff9) | Static rewrite validity and counterexample coordinates<br>静态图改写与反例坐标 | 40 | 1,308 | [`5981f428`](https://github.com/shencebebetterme/lean-stablehlo/blob/5981f4281793019989172bf1db97633526814ff9/docs/model.md) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/7d020d5bbf9df1ec214457e277c49e9a40d13c16) | Execution request lists, RPC validity and commitment inputs<br>执行层请求列表、RPC 校验与承诺输入 | 11 | 420 | [`7d020d5b`](https://github.com/shencebebetterme/lean-eth-requests/blob/7d020d5bbf9df1ec214457e277c49e9a40d13c16/docs/electra.md) |
| [lean-crypto-automation](https://github.com/shencebebetterme/lean-crypto-automation/tree/eca908af0d534398303a368f23ded719b04d2d5a) | Reusable register and table proof automation<br>寄存器与查表实现的正确性证明工具 | 11 | 214 | [`eca908af`](https://github.com/shencebebetterme/lean-crypto-automation/blob/eca908af0d534398303a368f23ded719b04d2d5a/docs/design.md) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/740f28dce89ea5c093f92fbc7d83dc9cbc47f135) | ML-DSA codec round trips and Rust correspondence<br>ML-DSA 编解码往返与 Rust 实现对应 | 19 | 468 | [`740f28dc`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/740f28dce89ea5c093f92fbc7d83dc9cbc47f135/docs/correspondence.md) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/5484c04f348f4c0524f49dde051c9c7212a1ebfd) | ML-KEM NTT implementation correctness<br>ML-KEM 数论变换实现正确性 | 64 | 1,602 | [`5484c04f`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/5484c04f348f4c0524f49dde051c9c7212a1ebfd/docs/proof.md) |

**16 repositories · 458 modules · 15,157 theorem declarations**

Counts cover each whole library at its pinned commit. They include generated and private lemmas and exclude the hub's [joint example](examples/README.md). See the [audit record](evidence/coverage.json).

数量按每个仓库的完整库统计，包含自动生成和私有引理。总仓库的[联测证明](examples/README.zh-CN.md)单独记录。声明数无法衡量标准覆盖率或新增工作量。
