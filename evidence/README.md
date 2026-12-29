# Validation record · 验证记录

[Checked revisions and representative proofs](../PROJECTS.md) · [Library results](coverage.json) · [Joint replay](handoff.json)

## Reproducible local checks

Run `./scripts/reproduce.sh ../proof-run` from the root with a new output path. The two JSON files in this folder are deterministic outputs, compared byte for byte. They record the revision of every input repository. Counts include private and generated theorem declarations. The joint modules are separate from the sixteen library audits.

A clean checkout of each of the eight new or extended packages passed its own `scripts/check.sh` at the pinned revision. The tests check both successful and deliberately rejected cases. The reproduction script saves one log per project and leaves the generated Lean certificates in `case/`.

从总仓库运行以上命令会克隆所有锁定版本，构建各库，重放联合证明，并运行本批八套测试。命令会比较两份 JSON 文件，在输出目录保留日志和四份生成的证书。计数包含自动生成的引理，联测模块单独统计。

## Additional comparisons

These are observations from the local validation on 2026-12-29. Follow each linked project's instructions to rerun optional integrations with the corresponding dependencies. The default runner stays offline after cloning. No payment, public blockchain transaction or hosted deployment is required.

下列对照在本地单独运行，完整复现命令不自动下载第三方后端、权重或合约。数值描述的是指定测试集的观测结果。协议和硬件的证明边界见各项目说明。

| Experiment | Observation | Boundary |
|---|---|---|
| [GPT-OSS projection](https://github.com/shencebebetterme/lean-model-conversion/blob/main/examples/gpt_oss.json) | Converted and recovered 16,588,800 coefficients of layer 0, expert 0. Injecting the wrong scale layout changed 236,900 bytes. The Safetensors 0.8.0 check round-tripped all six fields of the test fixture. | A single projection and a specified layout. The incorrect layout was injected locally. |
| [DLPack](https://github.com/shencebebetterme/lean-dlpack/blob/main/tests/numpy_diff.py) | NumPy 2.2.3 transferred 910 capsules with 14 dtypes and 10,780 address comparisons. | Host-supplied CPU allocation bounds. Native deleter behavior is outside the proof. |
| [Deployment](https://github.com/shencebebetterme/lean-deployment-audit/blob/main/scripts/replay_quantization.py) | Six ONNX tests passed. Stored oneDNN prefill and decode increments matched after repair under all 24 primary orders. The MLAS comparison matched 2,002 recorded rows. | Local contributions from captured traces. Runtime fusion and kernel selection depend on the backend. |
| [Routing](https://github.com/shencebebetterme/lean-moe/blob/main/examples/onnx.json) | ONNX Runtime 1.24.4 CPU with optimizations both on and off and NumPy 2.4.3 matched 40 traces, 650 tokens and 2,470 assignments. | Integer scores and supplied responses. The error box is an input assumption. |
| [GGML](https://github.com/shencebebetterme/lean-microscaling/blob/main/Microscaling/GGML/README.md) | 2,781 finite prefixes matched the pinned generic CPU path. A separate explicit FMA variant matched 2,782. A scale sweep covered 63,488 finite binary16 encodings. | The two paths model different rounding schedules. Neither result certifies a deployed binary. |
| [Payments](https://github.com/shencebebetterme/lean-agent-payments/blob/main/docs/durable.md) | The SQLite comparison covered 300 histories, 4,629 steps and six process exits. The SDK replay for recovery covered 66 histories and 4,857 events. | Synthetic requests, simulated settlement, trusted log and atomic receiver-side deduplication. |
| [Vaults](https://github.com/shencebebetterme/lean-vault-standards/blob/main/docs/cancellation.md) | The ERC-7887 comparison covered 4,195 histories. The local Centrifuge v3.3.0 EVM run matched 130 calls, including 42 reverts. | Zero request ID and 1:1 rates, with local substitutes for external services. |
| [Academy](https://github.com/shencebebetterme/lean-factory-academy/blob/main/tests/reference.py) | Independent Python computations matched 2,647 sample rows. The suite checked 18 guides and eight bilingual Lean snippets. | The browser replays saved examples. Each lesson states its own simplified model. |
| [Router lab](../tests/browser.cjs) | Five viewport widths and both languages passed. The browser exercised 392,448 score cases and downloaded two Lean proofs. Both compiled. Changing the claimed winner caused a rejection. | JavaScript evaluates the display formulas. The downloaded Lean file checks its concrete row independently. |
