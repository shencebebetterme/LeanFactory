# What can stay the same when a result changes?

[中文](#相同的观测能否支持不同的结论) · [Audit](README.md) · [Capture setup](SOURCES.md)

Run from the hub with the two pinned sibling checkouts. The first command checks out any missing projects and verifies the revisions of existing ones. Use a fresh output directory.

```sh
python3 factory.py --root .. clone --https lean-lora lean-wallet-calls
out=$(mktemp -d)
python3 factory.py --root .. --jobs 2 certify lean-lora lean-wallet-calls \
  --artifacts "$out/proofs" --report "$out/results.json"
```

Open `FactoryControl.lean` under `$out/proofs/lean-lora`, `lean-wallet-calls`, `wallet`, `viem-allowed` or `viem-blocked`. In each directory `ControlAudit.lean` checks the compiled propositions after substituting the edited record. The output also includes the projects' other certified paths.

## One bit in a PEFT layer

The [Conv1D capture](../PROJECTS.md#lean-lora) stores a 3 × 2 projection in FP32. The [file test](../factory/peft.py) copies all six inputs, finds the weight tensor in the Safetensors header, and flips the lowest bit of word 4 at file offset 160. Its coefficient changes from −5/2 to −5/2 − 2⁻²².

1. Keeping the original decoded model breaks the link to the bytes. That alone says little about the layer's output.
2. Updating the decoded model too restores the observation predicate. For the recorded input `[2, -1, 0]`, both branches still give `[-5.5, 14.5]`. The [typed control](../factory/peft_control.lean.in) proves that the error on output 0 for every rational input is −2⁻²² times input 2, counting from zero. The basis input `[0, 0, 1]` exposes the difference.
3. The normal project command rejects the edited file with `weight_mismatch`. The counterexample command issues and verifies [a different certificate](../examples/PeftOneBit.lean). Each command rejects the other certificate. Lean compares both the full payload and the decoded model of the new certificate with the typed edit. The [compiled check](../factory/peft_check.lean.in) verifies which declarations those equalities relate.

The optional [CPU comparison](../factory/peft_torch.py) reloads the freshly captured PEFT adapter and the original and edited weight files with Safetensors. It evaluates all triples in `{-2,-1,0,1,2}³`. The adapter, in-memory merge and saved original agree bit for bit. The edited projection changes output 0 on **56 of 125** inputs. The exact model predicts a difference on **100** inputs. On this CPU, independently evaluating the stored dyadic coefficients and rounding the final outputs once to FP32 reproduces all 3,500 bytes of inputs, baseline outputs and edited outputs. This comparison is specific to the recorded operation, layout, grid and execution environment. It supplies no general rounding guarantee.

With the [LoRA environment](SOURCES.md) installed in the sibling checkout, run the following to reproduce the CPU measurements. For environments stored separately, add `--venvs PATH` as described in the capture guide.

```sh
python3 -m factory.recapture --root .. --project lean-lora --check --out "$out/peft-live.json"
```

The [offline report](certificates.json) records the edit and certificate digests under `control.oneBit`. The [live report](recapture.json) records the measured words and output digest under `peftGrid`.

## Wallet observations and decisions

These are typed edits of pinned EVM and SDK records. A successful witness means the edited fields meet the named predicate. The examples do not assert that a new chain or SDK run produced those fields.

| Control | What remains fixed | What the proof distinguishes |
|---|---|---|
| [Native EVM](../factory/wallet_native.lean.in) | Wallet trace, full receipts, committed positions and confirmation | Move one log between frames and correct its position. Both traces pass the capture checks. Owners change from `[0,0,1,1]` to `[0,1,1,1]`. Attribution depends on the tracer. |
| [Wallet journal](../factory/wallet_recording.lean.in) | Batch, included calls, transaction hashes and counts | A consistent revert keeps the receipt count and removes confirmation and the call-to-transaction mapping. |
| [Viem execution](../factory/wallet_viem.lean.in) | SDK status 600, hashes and policy | Revert the last transaction and update its SDK receipt. The observed commits change from `[0,2]` to `[0]`. |
| [Viem retry](../factory/wallet_viem.lean.in) | Mined transactions, final SDK report and observed commits | Switching the RPC error and its message changes the fallback decision on both routes. |

The [second check](../factory/wallet_check.lean.in) requires the original positive witness on each consistent alternative and a negation of the original result on that very same alternative. In the viem examples the witness is execution consistency. A policy may block an internally consistent execution.

# 相同的观测能否支持不同的结论

在总仓根目录执行页首命令。程序会核对已有的同级子仓，补齐缺失的仓库。打开 `$out/proofs` 下相应目录中的 `FactoryControl.lean` 阅读反例。`ControlAudit.lean` 会在编译后核对替换了哪份记录、反驳了哪个命题。

## 一位权重变化

[Conv1D 样本](../PROJECTS.md#lean-lora)存有一个 3 × 2 的 FP32 矩阵。[检查器](../factory/peft.py)复制六份原件，从 Safetensors 头部找到权重张量，把文件偏移 160 处的最低位翻转。该权重从 −5/2 变为 −5/2 − 2⁻²²。

- 只改文件时，原来的解码值与字节不再对应。仅凭这一步还不能断定输出会变。
- 同步修正解码值后，Lean 重新证明了观测条件。输入 `[2, -1, 0]` 时两路输出仍为 `[-5.5, 14.5]`。[精确误差定理](../factory/peft_control.lean.in)证明，对任意有理数输入，第一个输出的误差恰为 −2⁻²² 乘以第三个输入分量。换成 `[0, 0, 1]` 就能看到差异。
- 普通命令拒绝改过的文件。反例命令从这六份文件重新生成并复验[反例证书](../examples/PeftOneBit.lean)，原件与反例交叉使用证书都失败。[独立检查](../factory/peft_check.lean.in)核对编译后的等式，确保反例里的载荷和模型恰好对应上述替换。

[CPU 对照](../factory/peft_torch.py)用 PEFT 和 Safetensors 重新加载适配器与权重。三个输入分量各取 −2 至 2 的整数。适配器、内存合并层与原始文件的输出逐位一致。改动后精确模型有 **100/125** 个输入的输出会变，实测 FP32 有 **56/125** 个。独立读取系数、精确求值并只在末尾舍入一次，能在本机逐字节复现全部 3,500 字节的输入与两组输出。此结果不推及其他算子、布局、取值或设备。

按[采集说明](SOURCES.md)准备 LoRA 环境后，可运行上文的 `factory.recapture` 命令。[离线报告](certificates.json)的 `control.oneBit` 记录改动和证书摘要，[实测报告](recapture.json)的 `peftGrid` 记录观测字节与核对摘要。

## 钱包观测与决策

以下对照修改了已采集记录中的类型化字段。通过检查表示相应模型接受该组字段。这里没有声称另一次真实链上交易或 SDK 调用产生了这些替换值。

| 对照 | 保持不变 | 能区分的结果 |
|---|---|---|
| [原生 EVM](../factory/wallet_native.lean.in) | 钱包记录、完整收据、提交位置和确认状态 | 将一条日志移到下一帧并修正位置，两份记录均有效。日志归属从 `[0,0,1,1]` 变成 `[0,1,1,1]`，归属判断依赖追踪器。 |
| [钱包日志](../factory/wallet_recording.lean.in) | 请求、纳入的调用、交易哈希和计数 | 一次自洽的回滚保留收据数量，确认状态和调用到交易的映射却改变。 |
| [Viem 执行](../factory/wallet_viem.lean.in) | SDK 状态码 600、哈希和策略 | 将末笔交易改为回滚并同步 SDK 收据，提交位置从 `[0,2]` 变成 `[0]`。 |
| [Viem 重试](../factory/wallet_viem.lean.in) | 交易、SDK 最终报告和提交位置 | 同步更换 RPC 错误码和消息，两条路径的降级决策均翻转。 |

[编译后审计](../factory/wallet_check.lean.in)要求每个自洽的替换值同时具备原类型的正向见证和对原结论的反证。Viem 的见证说明执行记录一致。策略仍可能阻止这次降级。
