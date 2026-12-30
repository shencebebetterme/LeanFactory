# Project reference · 项目运行手册

[Validation](README.md) · [复现说明](README.zh-CN.md) · [Examples](evidence/examples.json) · [Library audit](evidence/coverage.json)

**37 repositories · 694 modules · 25,234 theorem declarations**

Run each **Featured replay** from the LeanFactory root. The two commands fetch the pinned project and check the comparison on its home page. Exit 0 means the expected results, including the rejection, were reproduced. For **Library demo** and the commands that follow, change to the project root and run `lake build` first. A Lean file may pass silently.

每个项目的**首页案例**都从 LeanFactory 根目录执行。两条命令分别下载锁定版本、复验对照记录。退出码 0 表示复现了预期结果，包括反例被拒绝。要运行**库内演示**及后续命令，请进入对应的项目目录，先运行 `lake build`。Lean 文件通过时可以没有输出。

Each **L5** entry identifies one tested path, its assumptions, original files and the theorem used. See the [audit](evidence/README.md) for the grading criteria, [input substitution tests](evidence/certificates.json) and [live replays](evidence/SOURCES.md).

每个 **L5** 条目限定一条已复验的路径，列出假设、原始文件和所用定理。可查[评级依据](evidence/README.md)、[输入替换试验](evidence/certificates.json)和[重新采集方法](evidence/SOURCES.md)。

Counts cover all audited library modules, including generated and private lemmas. The hub’s [joint proof](examples/README.md) is separate. 计数含自动生成和私有引理，[联合证明](examples/README.zh-CN.md)单列。声明数量无法衡量标准覆盖率。

## Selected runs · 按路线复现

| Route · 路线 | Run order · 顺序 |
|---|---|
| `industrial`<br>Replay framework, storage and ledger handoffs<br>复验框架、数据存储和账本之间的交接 | [weight-sync](#lean-weight-sync) → [iceberg](#lean-iceberg) → [stablecoin-ledger](#lean-stablecoin-ledger) → [kv-cache](#lean-kv-cache) → [tensor-layout](#lean-tensor-layout) → [ai-metering](#lean-ai-metering) → [nccl-trace](#lean-nccl-trace) → [cctp](#lean-cctp) → [async-nav](#lean-async-nav) → [paid-inference](#lean-paid-inference) → [cdc](#lean-cdc) → [fix](#lean-fix) → [rosbag](#lean-rosbag) |
| `replay`<br>Recheck a packed Llama batch and a local ERC-20 delivery<br>重放 Llama 打包训练和本地 ERC-20 交付 | [lora](#lean-lora) → [safetensors](#lean-safetensors) → [resharding](#lean-resharding) → [seq-packing](#lean-seq-packing) → [wallet-calls](#lean-wallet-calls) → [erc7683](#lean-erc7683) |
| `parallel`<br>From gradient normalization to expert dispatch and return<br>从梯度归一化读到专家分发与回传 | [seq-packing](#lean-seq-packing) → [collectives](#lean-collectives) → [moe-routing](#lean-moe-routing) |
| `scan`<br>Follow Parquet row IDs through filtering and nested Arrow writes<br>从 Parquet 行号追到过滤与 Arrow 嵌套写回 | [parquet](#lean-parquet) → [apache-arrow](#lean-apache-arrow) |
| `branch`<br>Compare wallet confirmations with a receipt scan after a chain reorganization<br>链重组后，对照钱包确认与收据区间查询 | [wallet-calls](#lean-wallet-calls) → [reorg](#lean-reorg) |
| `start`<br>Start with a wrong address, then follow a token to an expert<br>从读错地址开始，跟着一个 token 找到专家 | [ai-labs](#lean-ai-labs) → [dlpack](#lean-dlpack) → [moe-routing](#lean-moe-routing) |
| `finetune`<br>Pack examples, merge a LoRA adapter and reload the checkpoint<br>打包样本、合并 LoRA 适配器，再换分片加载权重 | [seq-packing](#lean-seq-packing) → [lora](#lean-lora) → [resharding](#lean-resharding) |
| `release`<br>Follow a checkpoint through conversion, repair and routing<br>从权重文件一路读到格式转换、修复与路由 | [safetensors](#lean-safetensors) → [mxfp4-convert](#lean-mxfp4-convert) → [quant-audit](#lean-quant-audit) → [moe-routing](#lean-moe-routing) |
| `ledger`<br>Read wallet traces, orders and share accounting<br>从钱包批次读到订单结算、预算与金库份额 | [wallet-calls](#lean-wallet-calls) → [erc7683](#lean-erc7683) → [agent-payments](#lean-agent-payments) → [reorg](#lean-reorg) → [erc-vaults](#lean-erc-vaults) |
| `source`<br>Go from finite tables to an implementation proof<br>从有限查表读到实现正确性证明 | [crypto-tactics](#lean-crypto-tactics) → [ml-dsa-codec](#lean-ml-dsa-codec) → [ml-kem-ntt](#lean-ml-kem-ntt) |

## Training & teaching · 训练与教学

### lean-collectives

[`bdbca11a4`](https://github.com/shencebebetterme/lean-collectives/tree/bdbca11a4524680da9047789a8194b87769707af) · [中文](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/README.zh-CN.md) · New · 新建 · 2 modules · 276 declarations

**Featured replay · 首页案例** `overlap` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap-cycle.json) · [Scope](evidence/PREMISES.md#overlap) · [前提](evidence/PREMISES.zh-CN.md#overlap)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-collectives --https
python3 factory.py --root ../one-checkout \
  certify lean-collectives --profile overlap
```

**Library scope · 项目用途**

Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery.<br>
重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。

**Library demo · 库内演示**

[`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504) · [`examples/gloo.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/gloo.json)

```sh
.lake/build/bin/collectives examples/gloo.json
```

Exit 0 · 退出码 0 · `"rounds":6`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/bad-split.json) · The sender and receiver disagree on the size of one transfer.<br>同一条传输的收发两端记录了不同的元素数。

```sh
.lake/build/bin/collectives examples/bad-split.json
```

Expected exit 1 · 预期退出码 1 · `send/recv count`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Element semantics of six operations in one completed integer Gloo group. Assumes ordered, complete records and in-range sums. Progress and backend implementation are outside the proof.<br>
一个已完成 Gloo 进程组内六种整数通信的逐元素语义。假定记录有序完整、求和不溢出。未证明通信进度和后端实现。

[`Collectives.accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504) · 4 certificate declarations · 证书定理声明

[`examples/gloo.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/gloo.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/collectives --emit-lean examples/gloo.json > "$out"/Proof.lean &&
python3 scripts/verify.py examples/gloo.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increment one result on the first rank.<br>首个 rank 的一项输出加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Collectives.accepted_semantics : ∀ {t : Collectives.Trace}, Collectives.accept t = true → Collectives.Verified t

Replay.verdict : Collectives.accept Replay.capture = true

Replay.semantics : Collectives.Verified Replay.capture
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.capture with ranks := Replay.capture.ranks.modify 0 fun r =>
  { r with events := r.events.modify 0 fun e =>
    { e with output := e.output.modify 0 (· + 1) } } }
```

</details>

<details><summary>overlap · Collectives.Overlap.sound</summary>

Check progress across three overlapping Gloo groups under blocking waits. Rank 0 hits a 150 ms timeout, submits the missing call and retries. All six group observations match the good run.<br>
检查三个重叠 Gloo 子组在阻塞等待模型下能否推进。rank 0 等待 150 毫秒超时，补交缺失调用后重试，六次组内通信的观测与正例完全一致。

[`Collectives.Overlap.sound`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L446) · [Audit · 核验](evidence/profiles.json)

[`examples/overlap.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap.json) · [`examples/overlap-alt.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap-alt.json) · [`examples/overlap-cycle.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap-cycle.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/overlap.py examples/overlap.json --write "$out"/Proof.lean &&
python3 -S scripts/overlap.py examples/overlap.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Move one wait before rank 0's second asynchronous submission.<br>将一次等待移到 rank 0 的第二次异步提交之前。

```lean
Collectives.Overlap.sound : ∀ {s : Collectives.Overlap.Recording}, Collectives.Overlap.check s = true → Collectives.Overlap.Result s

OverlapReplay.checked : Collectives.Overlap.check OverlapReplay.sample = true

OverlapReplay.result : Collectives.Overlap.Result OverlapReplay.sample
```

**Assumptions and limits · 前提与边界**

Assume complete per-rank streams, independent buffers, nonblocking posts and accurate timeout reports. The blocking model gives no wall-clock progress or scheduler fairness guarantee.<br>
假定逐进程序列完整、缓冲区独立、提交非阻塞、超时记录准确。阻塞模型不保证实际耗时内的推进或调度公平性。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/overlap.py examples/overlap-alt.json --write "$out"/Proof.lean &&
python3 -S scripts/overlap.py examples/overlap-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `wait_cycle`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/overlap.py examples/overlap-cycle.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/overlap.py examples/overlap-cycle.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-ai-labs

[`e194a3678`](https://github.com/shencebebetterme/lean-ai-labs/tree/e194a367848575ab1649397b5c38721dad634e11) · [中文](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/README.zh-CN.md) · Existing · 已有 · 37 modules · 690 declarations

**Featured replay · 首页案例** `batchnorm` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/checkpoint.json) · [Scope](evidence/PREMISES.md#batchnorm) · [前提](evidence/PREMISES.zh-CN.md#batchnorm)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-ai-labs --https
python3 factory.py --root ../one-checkout \
  certify lean-ai-labs --profile batchnorm
```

**Library scope · 项目用途**

Explore eight labs, from nine GPU address probes to a seeded gradient check on PyTorch FX data.<br>
八个教学实验，从九组 GPU 地址探针到 PyTorch FX 带种子梯度复验。

**Library demo · 库内演示**

[`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/LowerBound.lean#L51) · [`MiniGPU/Demo.lean`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Demo.lean)

```sh
lake exe academy MiniGPU
```

Exit 0 · 退出码 0 · `different_addresses = 504`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/bad-gradient.json) · A backward hook changes a gradient from 47 to 5 while the value remains −24.<br>反向传播钩子把梯度从 47 改成 5，前向值仍为 −24。

```sh
python3 scripts/autodiff.py examples/bad-gradient.json
```

Expected exit 1 · 预期退出码 1 · `"observed": [5, -29]`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Seeded gradient increments for scalar FX addition and multiplication. Seven more CPU experiments test layout, strided views, E2M1, attention, signed division, Gloo and cache writes. Extraction and general floating-point rounding remain external.<br>
标量加乘 FX 图的带种子梯度增量。另有七组 CPU 实验核验布局、步长视图、E2M1、注意力、有符号除法、Gloo 和缓存写入。未证明导出、通用浮点舍入或 GPU 执行。

[`MiniAutodiff.Capture.check_iff`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/Capture.lean#L100) · 3 certificate declarations · 证书定理声明

[`examples/autodiff.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/autodiff.json)

```sh
out=$(mktemp -d) &&
python3 scripts/autodiff.py examples/autodiff.json --write "$out"/Proof.lean &&
python3 scripts/autodiff.py examples/autodiff.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Change a gradient while preserving the forward result.<br>改变梯度，保留前向结果。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
MiniAutodiff.Capture.check_iff : ∀ (c : MiniAutodiff.Capture.Record), MiniAutodiff.Capture.check c = true ↔ MiniAutodiff.Capture.Accurate c

Recorded.replay : MiniAutodiff.Capture.check Recorded.c = true

Recorded.valid : MiniAutodiff.Capture.Accurate Recorded.c
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Recorded.c with observed := Recorded.c.observed.modify 0 (· + 1) }
```

</details>

<details><summary>MiniGPU · MiniGPU.Capture.sound</summary>

Nine CPU tensor probes identify one fixed scale address per slot. Row-major reads displace 504 slots.<br>
九轮 CPU 张量探针确定每个位置的固定读取地址。按行读取导致 504 个位置错位。

[`MiniGPU.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Capture.lean#L26) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniGPU.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniGPU.json) · [`examples/observations/MiniGPU-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniGPU-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniGPU.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniGPU.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Use row-major reads.<br>按行读取。

```lean
MiniGPU.Capture.sound : ∀ {r : MiniGPU.Capture.Record}, MiniGPU.Capture.Matches r → MiniGPU.Capture.Spec r

Observed.checked : MiniGPU.Capture.Matches Observed.sample

Observed.conclusion : MiniGPU.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniTensor · MiniTensor.Capture.sound</summary>

Two basis queries determine all integer scores for the measured strided view.<br>
用两组基向量的观测推导给定步长视图的任意整数查询得分。

[`MiniTensor.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniTensor/Capture.lean#L23) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniTensor.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniTensor.json) · [`examples/observations/MiniTensor-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniTensor-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniTensor.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniTensor.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Transpose the observed basis output.<br>转置实测基向量输出。

```lean
MiniTensor.Capture.sound : ∀ {r : MiniTensor.Capture.Record}, MiniTensor.Capture.Matches r → MiniTensor.Capture.Spec r

Observed.checked : MiniTensor.Capture.Matches Observed.sample

Observed.conclusion : MiniTensor.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniFloat · MiniFloat.Capture.sound</summary>

Check nearest-even E2M1 rounding on 98 observed codes, including both signs of zero.<br>
核验含正负零的 98 个 E2M1 观测码及最近偶数舍入。

[`MiniFloat.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniFloat/Capture.lean#L23) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniFloat.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniFloat.json) · [`examples/observations/MiniFloat-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniFloat-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniFloat.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniFloat.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Round after perturbing each magnitude.<br>幅值扰动后再舍入。

```lean
MiniFloat.Capture.sound : ∀ {r : MiniFloat.Capture.Record}, MiniFloat.Capture.Matches r → MiniFloat.Capture.Spec r

Observed.checked : MiniFloat.Capture.Matches Observed.sample

Observed.conclusion : MiniFloat.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniCompiler · MiniCompiler.Capture.sound</summary>

Compare all signed bytes through compiled C. Right shift disagrees on 64 negative odd inputs.<br>
穷举已编译 C 函数的有符号字节输入，右移替代除法错在 64 个负奇数上。

[`MiniCompiler.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCompiler/Capture.lean#L20) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniCompiler.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCompiler.json) · [`examples/observations/MiniCompiler-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCompiler-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniCompiler.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniCompiler.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Use an arithmetic shift.<br>使用算术右移。

```lean
MiniCompiler.Capture.sound : ∀ {r : MiniCompiler.Capture.Record}, MiniCompiler.Capture.Matches r → MiniCompiler.Capture.Spec r

Observed.checked : MiniCompiler.Capture.Matches Observed.sample

Observed.conclusion : MiniCompiler.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniCollectives · MiniCollectives.Capture.sound</summary>

Four Gloo ranks finish with equal sums under both strides. Their intermediate observations differ 18 times.<br>
四进程 Gloo 两种步长的最终和相同，中间观测有 18 处差异。

[`MiniCollectives.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCollectives/Capture.lean#L28) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniCollectives.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCollectives.json) · [`examples/observations/MiniCollectives-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCollectives-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniCollectives.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniCollectives.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Use stride two with the same final sums.<br>保持最终和不变，使用步长二。

```lean
MiniCollectives.Capture.sound : ∀ {r : MiniCollectives.Capture.Record}, MiniCollectives.Capture.Matches r → MiniCollectives.Capture.Spec r

Observed.checked : MiniCollectives.Capture.Matches Observed.sample

Observed.conclusion : MiniCollectives.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniAttention · MiniAttention.Capture.sound</summary>

Two exact masked chunks. Omitting rescaling changes the ratio from −4/5 to +1.<br>
两个带遮蔽的精确分块，遗漏重缩放后比值由 −4/5 变成 +1。

[`MiniAttention.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAttention/Capture.lean#L31) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniAttention.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniAttention.json) · [`examples/observations/MiniAttention-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniAttention-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniAttention.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniAttention.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Omit the cross-chunk rescaling.<br>遗漏跨分块重缩放。

```lean
MiniAttention.Capture.sound : ∀ {r : MiniAttention.Capture.Record}, MiniAttention.Capture.Matches r → MiniAttention.Capture.Spec r

Observed.checked : MiniAttention.Capture.Matches Observed.sample

Observed.conclusion : MiniAttention.Capture.Spec Observed.sample
```

</details>

<details><summary>MiniKVCache · MiniKVCache.Capture.sound</summary>

One shared-page write. Check every physical lane and derive that the other logical view is unchanged.<br>
一次共享页写入，核对每个物理位置并推出另一个逻辑视图保持不变。

[`MiniKVCache.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniKVCache/Capture.lean#L34) · [Audit · 核验](evidence/profiles.json)

[`examples/observations/MiniKVCache.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniKVCache.json) · [`examples/observations/MiniKVCache-bad.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniKVCache-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/experiments.py examples/observations/MiniKVCache.json --write "$out"/Proof.lean &&
python3 -S scripts/experiments.py examples/observations/MiniKVCache.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Write the shared page in place.<br>原地改写共享页。

```lean
MiniKVCache.Capture.sound : ∀ {r : MiniKVCache.Capture.Record}, MiniKVCache.Capture.Matches r → MiniKVCache.Capture.Spec r

Observed.checked : MiniKVCache.Capture.Matches Observed.sample

Observed.conclusion : MiniKVCache.Capture.Spec Observed.sample
```

</details>

<details><summary>batchnorm · MiniAutodiff.BatchNorm.sound</summary>

Rebuild PyTorch BatchNorm1d state from the initial buffers and ordered batches. Checkpointing the layer preserves all 14 training ticks but counts four logical batches twice and changes all four evaluation ticks.<br>
从初态和有序批次重建 PyTorch BatchNorm1d 各步状态。整层激活检查点重算使四个逻辑批次计数翻倍，14 个训练输出刻度仍相同，4 个评估刻度全部改变。

[`MiniAutodiff.BatchNorm.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L207) · [Audit · 核验](evidence/profiles.json)

[`examples/batchnorm/direct.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/direct.json) · [`examples/batchnorm/cumulative.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/cumulative.json) · [`examples/batchnorm/checkpoint.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/checkpoint.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/batchnorm.py examples/batchnorm/direct.json --write "$out"/Proof.lean &&
python3 -S scripts/batchnorm.py examples/batchnorm/direct.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Use population variance in the first running update. Keep the final buffers and outputs.<br>首次运行方差更新误用总体方差，保留末态和全部输出。

```lean
MiniAutodiff.BatchNorm.sound : ∀ {r : MiniAutodiff.BatchNorm.Record}, MiniAutodiff.BatchNorm.Matches r → MiniAutodiff.BatchNorm.Result r

BatchReplay.checked : MiniAutodiff.BatchNorm.Matches BatchReplay.sample

BatchReplay.result : MiniAutodiff.BatchNorm.Result BatchReplay.sample
```

**Assumptions and limits · 前提与边界**

A single CPU channel without affine parameters. Assume integer inputs, exact Q16 buffers and trusted logical batch boundaries. Gradients and general floating-point behavior are external.<br>
限单个 CPU 通道，无仿射参数。假定整数输入、精确 Q16 缓冲区和可信的逻辑批次边界。未证明梯度与一般浮点行为。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/batchnorm.py examples/batchnorm/cumulative.json --write "$out"/Proof.lean &&
python3 -S scripts/batchnorm.py examples/batchnorm/cumulative.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `num_batches_tracked`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/batchnorm.py examples/batchnorm/checkpoint.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/batchnorm.py examples/batchnorm/checkpoint.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-seq-packing

[`cd3bff744`](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97) · [中文](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md) · Extended · 扩展 · 20 modules · 593 declarations

**Featured replay · 首页案例** `kv-decode` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/stale.json) · [Scope](evidence/PREMISES.md#kv-decode) · [前提](evidence/PREMISES.zh-CN.md#kv-decode)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-seq-packing --https
python3 factory.py --root ../one-checkout \
  certify lean-seq-packing --profile kv-decode
```

**Library scope · 项目用途**

Check TRL packing, Llama attention isolation and shifted supervision. Check the normalized DDP loss and all 64 probe gradients.<br>
检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 归一化损失和全部 64 个探针梯度。

**Library demo · 库内演示**

[`source_mean`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L283) · [`examples/measured/ddp.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/measured/ddp.json)

```sh
.lake/build/bin/window --measured examples/measured/ddp.json
```

Exit 0 · 退出码 0 · `"global_count":5`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/local-mean.json) · A local mean gives the wrong weight to ranks with fewer supervised tokens.<br>按本地均值计算使监督 token 较少的进程权重偏高。

```sh
lake exe window examples/local-mean.json
```

Expected exit 1 · 预期退出码 1 · `denominator`

**Implementation replay · 实现重放**

Replay TRL packing, assistant labels and shifted targets across three bins.<br>
重放 TRL 打包、助手掩码和标签移位，核对三个窗口各自的监督项。

[`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/SFT/Objective.lean#L115) · [`examples/sft/trl.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/sft/trl.json)

```sh
.lake/build/bin/packing --sft examples/sft/trl.json
```

Exit 0 · 退出码 0 · `"bin_supervised":[4,3,0]`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/sft/all-ones.json) · An all-ones mask lets position 6 attend to the previous sample.<br>全 1 掩码让位置 6 看到了前一条样本。

```sh
.lake/build/bin/packing --sft examples/sft/all-ones.json
```

Expected exit 1 · 预期退出码 1 · `"field":"trace.first_key"`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Source-token loss and 64 measured gradient coordinates in an 8 × 8 DDP probe on a 10⁻¹² grid. The general normalization result assumes exact linear averaging.<br>
8 × 8 DDP 探针从原始 token 对推出损失和 64 个实测梯度坐标，网格为 10⁻¹²。一般归一化定理假设精确线性平均。

[`Packing.Measured.source_mean`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L283) · 6 certificate declarations · 证书定理声明

[`examples/measured/ddp.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/measured/ddp.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/window --emit-lean --measured examples/measured/ddp.json > "$out"/Proof.lean &&
python3 scripts/verify_window.py --measured --certificate "$out"/Proof.lean examples/measured/ddp.json
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Move one rank's gradient by one grid unit with the loss unchanged.<br>只将一个 rank 的梯度改动一个网格单位，保持损失不变。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Packing.Measured.source_mean : ∀ {w : Packing.Accumulation.Window} {o : Packing.Accumulation.Observation} {p : Packing.Measured.Probe} {k : Nat},
  Packing.Measured.check w o p = true →
    o.update = true →
      ∀ {xs : List Int},
        (xs = p.single ∨ ∃ r, r ∈ p.ranks ∧ xs = r.values) →
          k < 65 →
            0 < (Packing.Measured.sourceScores w k).length ∧
              (Packing.Measured.sourceScores w k).sum / ↑(Packing.Measured.sourceScores w k).length =
                ↑(Packing.Measured.coordinate xs k)

MeasuredReplay.accepted : Packing.Measured.check MeasuredReplay.source MeasuredReplay.observed MeasuredReplay.probe = true

MeasuredReplay.sourceMean : ∀ {xs : List Int},
  (xs = MeasuredReplay.probe.single ∨ ∃ r, r ∈ MeasuredReplay.probe.ranks ∧ xs = r.values) →
    ∀ {k : Nat},
      k < 65 →
        0 < (Packing.Measured.sourceScores MeasuredReplay.source k).length ∧
          (Packing.Measured.sourceScores MeasuredReplay.source k).sum /
              ↑(Packing.Measured.sourceScores MeasuredReplay.source k).length =
            ↑(Packing.Measured.coordinate xs k)
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { MeasuredReplay.probe with ranks := MeasuredReplay.probe.ranks.modify 0 fun r =>
  { r with values := r.values.modify 17 (· + 1) } }
```

</details>

<details><summary>kv-decode · Packing.KV.decode_equivalence</summary>

Follow Llama DynamicCache through left padding, a row swap, chunked decoding and compaction. Skipping the last layer's swap changes 40 of 80 logits but preserves all ten greedy choices.<br>
跟踪 Llama DynamicCache 的左填充、行交换、分块解码与缩批。漏掉最后一层的行交换，80 个 logit 中有 40 个改变，10 次贪心选择却全部相同。

[`Packing.KV.decode_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L433) · [Audit · 核验](evidence/profiles.json)

[`examples/kv/swap.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/swap.json) · [`examples/kv/compact.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/compact.json) · [`examples/kv/stale.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/stale.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/kv.py examples/kv/swap.json --write "$out"/Proof.lean &&
python3 -S scripts/kv.py examples/kv/swap.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Let layer 1 read the next token instead of the current token. Keep all cached values and logits.<br>把第 1 层读到的当前词元换成下一个词元，保留所有缓存值和 logit。

```lean
Packing.KV.decode_equivalence : ∀ {t : Packing.KV.Trace},
  Packing.KV.check t = true →
    ∀ (i : Nat) (s : Packing.KV.Source),
      t.requests[i]? = some s → Packing.KV.stream t i = Packing.KV.independent t.layers s

KVReplay.checked : Packing.KV.check KVReplay.sample = true

KVReplay.result : ∀ (i : Nat) (s : Packing.KV.Source),
  KVReplay.sample.requests[i]? = some s →
    Packing.KV.stream KVReplay.sample i = Packing.KV.independent KVReplay.sample.layers s
```

**Assumptions and limits · 前提与边界**

Trust request IDs, references and capture of per-layer K/V gathers. One KV head, a common output grid and one index_select per tensor per frame after prefill. No attention, paging or beam proof.<br>
信任请求身份、参考结果和各层 K/V 下标的实采。限单 KV 头和统一输出网格，预填充后每帧每张量一次 index_select。未证明注意力算术、分页或束搜索分叉。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/kv.py examples/kv/compact.json --write "$out"/Proof.lean &&
python3 -S scripts/kv.py examples/kv/compact.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `cache_history`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/kv.py examples/kv/stale.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/kv.py examples/kv/stale.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-lora

[`875e25e44`](https://github.com/shencebebetterme/lean-lora/tree/875e25e44dca918b471f59b521c8c7cc9a35cdc0) · [中文](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/README.zh-CN.md) · Existing · 已有 · 9 modules · 128 declarations

**Featured replay · 首页案例** `mixed` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed-bad.json) · [Scope](evidence/PREMISES.md#mixed) · [前提](evidence/PREMISES.zh-CN.md#mixed)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-lora --https
python3 factory.py --root ../one-checkout \
  certify lean-lora --profile mixed
```

**Library scope · 项目用途**

Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.<br>
检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。

**Library demo · 库内演示**

[`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Merge.lean#L136) · [`examples/conv1d/case.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/case.json)

```sh
lake exe lora examples/conv1d/case.json
```

Exit 0 · 退出码 0 · `"scale":"3/2"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/bad/hidden-weight.json) · The supplied input hides a wrong coefficient. A basis vector exposes it.<br>给定输入未触及错误权重，换成基向量就能发现。

```sh
lake exe lora examples/bad/hidden-weight.json
```

Expected exit 1 · 预期退出码 1 · `"witness_input":["0","0","1"]`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

One PEFT projection, six original files, exact rational comparison of stored weights and observed outputs. Trusts tensor selection and capture. Arbitrary floating-point rounding is outside scope.<br>
一层 PEFT 投影的六份原文件。按精确有理数核对实存权重和输出。信任张量选择与采集，未覆盖任意浮点舍入。

[`Lora.Peft.certified`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Peft.lean#L107) · 23 certificate declarations · 证书定理声明

[`examples/conv1d/input.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/input.json) · [`examples/conv1d/adapter_config.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_config.json) · [`examples/conv1d/base.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/base.safetensors) · [`examples/conv1d/adapter_model.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_model.safetensors) · [`examples/conv1d/peft_merged.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/peft_merged.safetensors) · [`examples/conv1d/run.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/run.json)

```sh
out=$(mktemp -d) &&
python3 scripts/verify_peft.py --emit-lean examples/conv1d > "$out"/Proof.lean &&
python3 scripts/verify_peft.py --certificate "$out"/Proof.lean examples/conv1d
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Flip one weight bit at a zero input coordinate. Rebind the decoded weight and show that the sampled outputs still agree but a basis vector exposes the error.<br>在输入为零的坐标上翻转一个权重位。同步解码后，实测输出仍一致，基向量却能暴露偏差。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Lora.Peft.certified : ∀ {t : Lora.Case} {p : Lora.Peft.Payload}, Lora.Peft.check t p = true → Lora.Peft.Spec t p

linked : Lora.Peft.check record captured = true

capturedMerge : Lora.Peft.Spec record captured
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { captured with candidate := captured.candidate.modify 4 (fun w => w.modify 0 (· ^^^ 1)) }
```

</details>

<details><summary>mixed · Lora.Mixed.sound</summary>

Check PEFT mixed adapters and the active stack on one linear layer. Two misrouted rows preserve all 60 measured outputs. A basis input separates the rational maps, giving 3/2 versus 7/2.<br>
检查单层 PEFT 混批和多适配器合并。两行错派仍保留全部 60 个实测输出，换成基向量后有理数映射分别给出 3/2 与 7/2。

[`Lora.Mixed.sound`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L236) · [Audit · 核验](evidence/profiles.json)

[`examples/mixed.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed.json) · [`examples/mixed-reversed.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed-reversed.json) · [`examples/mixed-bad.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_mixed.py examples/mixed.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_mixed.py examples/mixed.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Swap the first two adapter assignments without changing the observations.<br>互换前两行的适配器，保持观测输出不变。

```lean
Lora.Mixed.sound : ∀ {n m o i : Nat} {t : Lora.Mixed.Record n m o i}, Lora.Mixed.Matches t → Lora.Mixed.Spec t

Observed.checked : Lora.Mixed.Matches Observed.sample

Observed.conclusion : Lora.Mixed.Spec Observed.sample
```

**Assumptions and limits · 前提与边界**

One evaluation-mode projection on an exact grid. Trust the intended routes and the hooks. Dropout, adapter bias and general F32 rounding are outside the model.<br>
限评估模式下的单层投影和精确网格。信任预期路由与采集钩子。未覆盖 dropout、适配器偏置和一般 F32 舍入。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_mixed.py examples/mixed-reversed.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_mixed.py examples/mixed-reversed.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `routing mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify_mixed.py examples/mixed-bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify_mixed.py examples/mixed-bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-resharding

[`3a463d860`](https://github.com/shencebebetterme/lean-resharding/tree/3a463d860c070260e4dcf848d63b313bfe4921a6) · [中文](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/README.zh-CN.md) · Extended · 扩展 · 20 modules · 452 declarations

**Featured replay · 首页案例** `continuation` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/rng-drift.json) · [Scope](evidence/PREMISES.md#continuation) · [前提](evidence/PREMISES.zh-CN.md#continuation)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-resharding --https
python3 factory.py --root ../one-checkout \
  certify lean-resharding --profile continuation
```

**Library scope · 项目用途**

Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name.<br>
核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。

**Library demo · 库内演示**

[`next_sharded`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L265) · [`examples/optimizer/adam.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/optimizer/adam.json)

```sh
.lake/build/bin/resume check examples/optimizer/adam.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/optimizer/positional.json) · Positional loading swaps the states of equal-shaped parameters.<br>按位置加载时，同形参数的优化器状态被互换。

```sh
.lake/build/bin/resume check examples/optimizer/positional.json
```

Expected exit 1 · 预期退出码 1 · `optimizer state came from`

**Implementation replay · 实现重放**

Follow a rank-local PyTorch DTensor value to a byte of a Hugging Face shard.<br>
把 PyTorch DTensor 的进程局部值追溯到 Hugging Face 分片里的具体字节。

[`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Dense.lean#L177) · [`examples/hf/restore.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/hf/restore.json)

```sh
.lake/build/bin/reshard restore examples/hf/restore.json examples/hf/model.safetensors.index.json
```

Exit 0 · 退出码 0 · `"values_checked":85`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/hf/swapped.index.json) · The reader still loads the weights after two index entries trade files.<br>索引把两项权重指向了对方的文件，读取器依然能恢复原值。

```sh
.lake/build/bin/reshard restore examples/hf/restore.json examples/hf/swapped.index.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"index_mismatch"`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

AdamW identity and reassembled shard updates. Requires complete named state and identical inputs, RNG and deterministic arithmetic. The CPU test uses two logical ranks.<br>
按参数名核对 AdamW 状态，证明各分片独立更新后重组等价。假定记录完整、输入和随机状态相同、算术确定。CPU 实验使用两个逻辑进程。

[`Reshard.Optimizer.next_sharded`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L265) · 5 certificate declarations · 证书定理声明

[`examples/optimizer/adam.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/optimizer/adam.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/resume emit-lean examples/optimizer/adam.json > "$out"/Proof.lean &&
python3 -S scripts/verify_optimizer.py examples/optimizer/adam.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Flip one bit of one restored second moment.<br>翻转一个已恢复二阶矩的一位。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Reshard.Optimizer.next_sharded : ∀ {t : Reshard.Optimizer.Trace} {Context : Type},
  Reshard.Optimizer.check t = true →
    ∀ (a : Reshard.Optimizer.Arithmetic) (g : Context → Reshard.Optimizer.Snapshot → Reshard.Optimizer.Key → Nat → Nat)
      (ctx : Context),
      Reshard.Optimizer.lookup
          (List.map
            (fun q =>
              (Reshard.Optimizer.advanceLoaded a g ctx
                  (Reshard.Optimizer.lookup (List.map Reshard.Optimizer.Loaded.assemble t.loaded)) q).assemble)
            t.loaded) =
        Reshard.Optimizer.advance a g ctx (Reshard.Optimizer.lookup t.saved)

ResumeCapture.accepted : Reshard.Optimizer.check ResumeCapture.record = true

ResumeCapture.reassembled : ∀ {C : Type} (a : Reshard.Optimizer.Arithmetic) (g : C → Reshard.Optimizer.Snapshot → Reshard.Optimizer.Key → Nat → Nat)
  (x : C),
  Reshard.Optimizer.lookup
      (List.map
        (fun q =>
          (Reshard.Optimizer.advanceLoaded a g x
              (Reshard.Optimizer.lookup (List.map Reshard.Optimizer.Loaded.assemble ResumeCapture.record.loaded))
              q).assemble)
        ResumeCapture.record.loaded) =
    Reshard.Optimizer.advance a g x (Reshard.Optimizer.lookup ResumeCapture.record.saved)
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { ResumeCapture.record with loaded := ResumeCapture.record.loaded.modify 0 fun q =>
  { q with shards := q.shards.modify 0 fun s =>
    { s with cells := s.cells.modify 0 fun c => { c with second := c.second ^^^ 1 } } } }
```

</details>

<details><summary>continuation · Reshard.Continuation.continuation</summary>

Resume a materialized sampler, CPU dropout, StepLR and AdamW under shared deterministic operations. One stray random draw changes all 17 updated values on the first step.<br>
在共同的确定性运算假设下恢复固定的采样顺序、CPU dropout、StepLR 和 AdamW。多抽一次随机数就改变首步全部 17 个更新值。

[`Reshard.Continuation.continuation`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L399) · [Audit · 核验](evidence/profiles.json)

[`examples/continuation/replay.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/replay.json) · [`examples/continuation/reseeded.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/reseeded.json) · [`examples/continuation/rng-drift.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/rng-drift.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/continuation.py examples/continuation/replay.json --write "$out"/Proof.lean &&
python3 -S scripts/continuation.py examples/continuation/replay.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Reset the sampler cursor while keeping the named AdamW checkpoint.<br>参数和 AdamW 状态保持不变，只重置采样游标。

```lean
Reshard.Continuation.continuation : ∀ {t : Reshard.Continuation.Record},
  Reshard.Continuation.checkpointOK t = true →
    ∀ (e : Reshard.Continuation.Engine) (fuel : Nat),
      Reshard.Continuation.distributed t e fuel = Reshard.Continuation.uninterrupted t e fuel

ContinuationReplay.checked : Reshard.Continuation.checkpointOK ContinuationReplay.sample = true

ContinuationReplay.result : ∀ (e : Reshard.Continuation.Engine) (fuel : Nat),
  Reshard.Continuation.distributed ContinuationReplay.sample e fuel =
    Reshard.Continuation.uninterrupted ContinuationReplay.sample e fuel
```

**Assumptions and limits · 前提与边界**

One frozen permutation and up to eight steps per branch. Assume the same data, model and dense gradient function. The CPU generator and floating-point kernels remain external.<br>
限固定的一次排列，每个分支最多八步。假定数据、模型和稠密梯度函数相同。未证明 CPU 随机数生成器和浮点内核。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/continuation.py examples/continuation/reseeded.json --write "$out"/Proof.lean &&
python3 -S scripts/continuation.py examples/continuation/reseeded.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `CPU RNG state mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/continuation.py examples/continuation/rng-drift.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/continuation.py examples/continuation/rng-drift.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-weight-sync

[`a22c1e290`](https://github.com/shencebebetterme/lean-weight-sync/tree/a22c1e2903c391c7e5f3aa5f31c4e4673a152492) · [中文](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md) · New · 新建 · 10 modules · 424 declarations

**Featured replay · 首页案例** `weight-sync` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/bad.json) · [Scope](evidence/PREMISES.md#weight-sync) · [前提](evidence/PREMISES.zh-CN.md#weight-sync)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-weight-sync --https
python3 factory.py --root ../one-checkout \
  certify lean-weight-sync --profile weight-sync
```

**Library scope · 项目用途**

Follow BF16 gate and up projections from training through tensor-parallel loading to sampling.<br>
跟踪训练端的 BF16 gate 与 up 投影，核对张量并行加载和采样区间。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/bad.json) · One rank retains part of the previous release despite a new version label.<br>版本标签已经更新，一个进程仍在使用上一版的部分权重。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

CPU workers and a bounded fused projection. Trust the captured trainer words, rank order and forward observations. No guarantee about unobserved layers or GPU execution.<br>
限 CPU 工作进程和给定融合投影。信任训练端的字、进程顺序与前向采集，未覆盖未观测的层或 GPU 执行。

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80) · 5 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Advance the start of the first sampling interval by one token.<br>首个采样区间的起点向后移动一个 token。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
WeightSync.sound : ∀ {t : WeightSync.Trace}, WeightSync.check t = true → WeightSync.Valid t

Replay.checked : WeightSync.check Replay.sample = true

Replay.result : WeightSync.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with frames := Replay.sample.frames.modify 0 fun f => { f with start := f.start + 1 } }
```

</details>

<details><summary>weight-sync · WeightSync.sound</summary>

Follow BF16 gate and up projections from training through tensor-parallel loading to sampling. One rank retains part of the previous release despite a new version label.<br>
跟踪训练端的 BF16 gate 与 up 投影，核对张量并行加载和采样区间。版本标签已经更新，一个进程仍在使用上一版的部分权重。

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Advance the start of the first sampling interval by one token.<br>首个采样区间的起点向后移动一个 token。

```lean
WeightSync.sound : ∀ {t : WeightSync.Trace}, WeightSync.check t = true → WeightSync.Valid t

Replay.checked : WeightSync.check Replay.sample = true

Replay.result : WeightSync.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

CPU workers and a bounded fused projection. Trust the captured trainer words, rank order and forward observations. No guarantee about unobserved layers or GPU execution.<br>
限 CPU 工作进程和给定融合投影。信任训练端的字、进程顺序与前向采集，未覆盖未观测的层或 GPU 执行。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-nccl-trace

[`36139c6dc`](https://github.com/shencebebetterme/lean-nccl-trace/tree/36139c6dce4747c8015063c5dee66378bed0d176) · [中文](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.zh-CN.md) · New · 新建 · 3 modules · 175 declarations

**Featured replay · 首页案例** `nccl-trace` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/bad.json) · [Scope](evidence/PREMISES.md#nccl-trace) · [前提](evidence/PREMISES.zh-CN.md#nccl-trace)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-nccl-trace --https
python3 factory.py --root ../one-checkout \
  certify lean-nccl-trace --profile nccl-trace
```

**Library scope · 项目用途**

Compare PyTorch Flight Recorder collectives with DDP gradient bucket membership.<br>
对照 PyTorch Flight Recorder 通信记录与 DDP 梯度桶的参数归属。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/bad.json) · Changing the parameter order on one rank moves gradients between parameters. Both sums are 40.<br>一个进程的参数次序不同，梯度分给了错误的参数，两边的总和都是 40。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

The captured CPU Gloo operations and parameter metadata. Trace collection and parameter identity are assumed. GPU execution, progress and NCCL internals are outside the claim.<br>
限 CPU Gloo 实测操作与参数元数据。假定采集和参数标识可信，未证明 GPU 执行、通信进度或 NCCL 实现。

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · 12 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increment the first reduced value.<br>首个归约值增加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
NCCLTrace.sound : ∀ {t : NCCLTrace.Trace}, NCCLTrace.check t = true → NCCLTrace.Valid t

Replay.checked : NCCLTrace.check Replay.sample = true

Replay.result : NCCLTrace.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with buckets := Replay.sample.buckets.modify 0 fun b => { b with reduced := b.reduced.modify 0 (· + 1) } }
```

</details>

<details><summary>nccl-trace · NCCLTrace.sound</summary>

Compare PyTorch Flight Recorder collectives with DDP gradient bucket membership. Changing the parameter order on one rank moves gradients between parameters. Both sums are 40.<br>
对照 PyTorch Flight Recorder 通信记录与 DDP 梯度桶的参数归属。一个进程的参数次序不同，梯度分给了错误的参数，两边的总和都是 40。

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Increment the first reduced value.<br>首个归约值增加一。

```lean
NCCLTrace.sound : ∀ {t : NCCLTrace.Trace}, NCCLTrace.check t = true → NCCLTrace.Valid t

Replay.checked : NCCLTrace.check Replay.sample = true

Replay.result : NCCLTrace.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

The captured CPU Gloo operations and parameter metadata. Trace collection and parameter identity are assumed. GPU execution, progress and NCCL internals are outside the claim.<br>
限 CPU Gloo 实测操作与参数元数据。假定采集和参数标识可信，未证明 GPU 执行、通信进度或 NCCL 实现。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

## Data & weights · 数据与权重

### lean-parquet

[`37e96f3da`](https://github.com/shencebebetterme/lean-parquet/tree/37e96f3da6a4a5e53770e781884398dc962c0303) · [中文](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/README.zh-CN.md) · New · 新建 · 2 modules · 242 declarations

**Featured replay · 首页案例** `groups` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/groups-unsafe.json) · [Scope](evidence/PREMISES.md#groups) · [前提](evidence/PREMISES.zh-CN.md#groups)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-parquet --https
python3 factory.py --root ../one-checkout \
  certify lean-parquet --profile groups
```

**Library scope · 项目用途**

Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight.<br>
按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。

**Library demo · 库内演示**

[`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/Parquet.lean#L220) · [`examples/datafusion-safe.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/datafusion-safe.json)

```sh
.lake/build/bin/parquet-prune examples/datafusion-safe.json
```

Exit 0 · 退出码 0 · `"accepted":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/datafusion-unsafe.json) · Casting the timestamp bounds to time of day hides the midnight match.<br>只转换时间戳上下界会漏掉午夜的匹配行。

```sh
.lake/build/bin/parquet-prune examples/datafusion-unsafe.json
```

Expected exit 1 · 预期退出码 1 · `"lost":[[0,1]]`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Preservation of matching row positions under SQL null semantics. Offline replay binds a plan. File decoding and DataFusion’s single-group metrics are checked separately.<br>
按 SQL 空值语义证明剪枝保留匹配行的位置。离线证书绑定计划。另核对文件解码和 DataFusion 单行组实测指标。

[`Parquet.accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/Parquet.lean#L220) · 8 certificate declarations · 证书定理声明

[`examples/mixed-groups.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/mixed-groups.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/parquet-prune --emit-lean examples/mixed-groups.json > "$out"/Proof.lean &&
python3 scripts/verify.py examples/mixed-groups.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Skip the all-null group that satisfies IS NULL.<br>剪去能命中 IS NULL 的全空行组。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Parquet.accepted_preserves_positions : ∀ (p : Parquet.Expr) (gs : List Parquet.Group),
  gs.all (Parquet.valid p) = true →
    ∀ (base : optParam Nat 0), Parquet.positions p true gs base = Parquet.positions p false gs base

accepted : plan.all (Parquet.valid query) = true

rowIds : Parquet.positions query true plan = Parquet.positions query false plan
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := plan.modify 1 (fun g => { g with skip := true })
```

</details>

<details><summary>groups · Parquet.Multi.sound</summary>

Compare DataFusion leaf rows with the ordered full scan for one timestamp filter. Two plans keep three groups and read 11 rows, yet one loses row 3. Leaf execution is measured separately.<br>
对照时间戳过滤下的 DataFusion 叶节点记录和有序全表结果。两个计划都保留三组、扫描 11 行，其中一个漏掉行号 3。叶节点单独执行采集。

[`Parquet.Multi.sound`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/ParquetGroups.lean#L237) · [Audit · 核验](evidence/profiles.json)

[`examples/groups-safe.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/groups-safe.json) · [`examples/groups-alt.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/groups-alt.json) · [`examples/groups-unsafe.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/groups-unsafe.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/groups.py examples/groups-safe.json --write "$out"/Proof.lean &&
python3 -S scripts/groups.py examples/groups-safe.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Replace group 1 with group 4 of equal size, preserving both scan counters.<br>用等长的第 4 组替换第 1 组，保持两项扫描计数不变。

```lean
Parquet.Multi.sound : ∀ {t : Parquet.Multi.Trace},
  t.accept = true →
    t.hits = t.expected ∧
      t.baseline = t.expected ∧
        t.duck = t.expected ∧
          (∀ (side : Parquet.Multi.Guard), Parquet.Multi.filterSQL t.query side t.scan = t.reference) ∧
            (∀ (g : Parquet.Multi.Chunk),
                g ∈ t.groups →
                  ∀ (r : Parquet.Multi.Row), r ∈ g.rows → (r.fst ∈ List.map Prod.fst t.scan ↔ g.index ∈ t.kept)) ∧
              ∀ (g : Parquet.Multi.Chunk),
                g ∈ t.groups →
                  ¬g.index ∈ t.kept →
                    ∀ (x : Parquet.Cell),
                      Parquet.covers g.input.stats x = true → ¬Parquet.selected t.query.predicate x = true

GroupReplay.checked : GroupReplay.sample.accept = true

GroupReplay.result : GroupReplay.sample.hits = GroupReplay.sample.expected ∧
  GroupReplay.sample.baseline = GroupReplay.sample.expected ∧
    GroupReplay.sample.duck = GroupReplay.sample.expected ∧
      (∀ (side : Parquet.Multi.Guard),
          Parquet.Multi.filterSQL GroupReplay.sample.query side GroupReplay.sample.scan =
            GroupReplay.sample.reference) ∧
        (∀ (g : Parquet.Multi.Chunk),
            g ∈ GroupReplay.sample.groups →
              ∀ (r : Parquet.Multi.Row),
                r ∈ g.rows → (r.fst ∈ List.map Prod.fst GroupReplay.sample.scan ↔ g.index ∈ GroupReplay.sample.kept)) ∧
          ∀ (g : Parquet.Multi.Chunk),
            g ∈ GroupReplay.sample.groups →
              ¬g.index ∈ GroupReplay.sample.kept →
                ∀ (x : Parquet.Cell),
                  Parquet.covers g.input.stats x = true → ¬Parquet.selected GroupReplay.sample.query.predicate x = true
```

**Assumptions and limits · 前提与边界**

One partition, 2–32 groups, at most 256 rows and timezone-free microseconds. Trust file decoding, row IDs and the mapping from the measured plan to the SQL predicate.<br>
限单分区、2–32 个行组、最多 256 行、无时区微秒时间戳。信任文件解码、行号以及实测计划与 SQL 谓词的对应。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/groups.py examples/groups-alt.json --write "$out"/Proof.lean &&
python3 -S scripts/groups.py examples/groups-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"lost": [3]`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/groups.py examples/groups-unsafe.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/groups.py examples/groups-unsafe.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-apache-arrow

[`820932ae8`](https://github.com/shencebebetterme/lean-apache-arrow/tree/820932ae8be8b2901b7ad816e5bc03951f316969) · [中文](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/README.zh-CN.md) · Existing · 已有 · 43 modules · 1,668 declarations

**Featured replay · 首页案例** `nested` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/nested-local.json) · [Scope](evidence/PREMISES.md#nested) · [前提](evidence/PREMISES.zh-CN.md#nested)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-apache-arrow --https
python3 factory.py --root ../one-checkout \
  certify lean-apache-arrow --profile nested
```

**Library scope · 项目用途**

Compare Arrow results by ID. All four rows move but the predictions still match.<br>
按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。

**Library demo · 库内演示**

[`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Replay.lean#L186) · [`examples/keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/keyed-shuffled.json)

```sh
.lake/build/bin/arrow-slice --by-id examples/keyed-shuffled.json
```

Exit 0 · 退出码 0 · `"moved_count":4`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/keyed-stale.json) · Stale predictions disagree at three stable row IDs.<br>预测值沿用旧顺序，三个行 ID 对不上。

```sh
.lake/build/bin/arrow-slice --by-id --trace examples/keyed-stale.json
```

Expected exit 1 · 预期退出码 1 · `row_mismatch`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Unique take indices and per-row differences for ordinary --by-id. File replay also checks partition order and IPC indices. Trusts PyArrow decoding and stable ID assignment.<br>
普通 --by-id 模式下重排索引的唯一性和逐行差异。文件复验还检查分区顺序和 IPC 索引。信任 PyArrow 解码与稳定 ID 分配。

[`Arrow.Replay.uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Replay.lean#L186) · 36 certificate declarations · 证书定理声明

[`examples/keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/keyed-shuffled.json)

```sh
out=$(mktemp -d) &&
python3 scripts/verify_keyed.py --emit examples/keyed-shuffled.json "$out"/Proof.lean &&
python3 scripts/verify_keyed.py examples/keyed-shuffled.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Reverse the observed take indices.<br>反转实际的重排索引。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Arrow.Replay.uniqueTake : ∀ {x y : Arrow.Keyed.Table} {v : Arrow.Keyed.Verdict} {order : List Nat},
  Arrow.Replay.withTake x y = some (v, order) →
    ∀ (other : List Nat), Arrow.Keyed.gather other y.logical.ids = List.map some x.logical.ids ↔ other = order

ArrowKeyedCase.checkedTake : Arrow.Replay.withTake ArrowKeyedCase.source ArrowKeyedCase.candidate =
  some (ArrowKeyedCase.verdict, ArrowKeyedCase.takeIndices)

ArrowKeyedCase.uniqueTake : ∀ (other : List Nat),
  Arrow.Keyed.gather other ArrowKeyedCase.candidate.logical.ids = List.map some ArrowKeyedCase.source.logical.ids ↔
    other = ArrowKeyedCase.takeIndices
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := ArrowKeyedCase.takeIndices.reverse
```

</details>

<details><summary>nested · Arrow.Nested.sound</summary>

Filter sliced nullable lists of structs and check each flattened IPC write by file row, group, row in group and child slot. Using chunk-local parent indices on the whole table redirects four children from row 16 to row 3 while all eight payloads agree.<br>
过滤切片后的可空结构体列表，逐项核对 IPC 写回的文件行号、行组、组内行号和子项位置。把块内父索引用于全表，会把第 16 行的四个子项写到第 3 行，八项载荷仍完全一致。

[`Arrow.Nested.sound`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Nested.lean#L132) · [Audit · 核验](evidence/profiles.json)

[`examples/nested-safe.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/nested-safe.json) · [`examples/nested-alt.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/nested-alt.json) · [`examples/nested-local.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/nested-local.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/nested.py examples/nested-safe.json --write "$out"/Proof.lean &&
python3 -S scripts/nested.py examples/nested-safe.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Set one struct validity bit, exposing the hidden field 311 without changing any field bytes.<br>置位一个结构体有效位，字段字节不变，原先隐藏的 311 变为可见。

```lean
Arrow.Nested.sound : ∀ {t : Arrow.Nested.Trace}, t.check = true → Arrow.Nested.Writeback t

NestedReplay.checked : NestedReplay.sample.check = true

NestedReplay.result : Arrow.Nested.Writeback NestedReplay.sample
```

**Assumptions and limits · 前提与边界**

Up to 64 parents and 256 visible children per stream. Trust buffer extraction, tags and timestamp alignment. The IPC implementation remains external.<br>
每个流最多 64 个父行、256 个可见子项。信任缓冲区提取、标签和时间戳对齐。未验证 IPC 实现。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/nested.py examples/nested-alt.json --write "$out"/Proof.lean &&
python3 -S scripts/nested.py examples/nested-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `child_owner`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/nested.py examples/nested-local.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/nested.py examples/nested-local.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-safetensors

[`db72acaf0`](https://github.com/shencebebetterme/lean-safetensors/tree/db72acaf03d928368b5cb6b8701448b3f37b4b3a) · [中文](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/README.zh-CN.md) · Existing · 已有 · 42 modules · 1,691 declarations

**Featured replay · 首页案例** `ties` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/split.json) · [Scope](evidence/PREMISES.md#ties) · [前提](evidence/PREMISES.zh-CN.md#ties)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-safetensors --https
python3 factory.py --root ../one-checkout \
  certify lean-safetensors --profile ties
```

**Library scope · 项目用途**

Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63.<br>
核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。

**Library demo · 库内演示**

[`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Matrix.lean#L213) · [`examples/qwen_int8_excerpt.py`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/qwen_int8_excerpt.py)

```sh
python3 -S examples/qwen_int8_excerpt.py
```

Exit 0 · 退出码 0 · `1,075 supplied half-peak positions`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/qwen-bad-activation.json) · Changing an activation to zero contradicts the original INT8 code.<br>激活值改成零，原来的 INT8 编码无法通过内核复验。

```sh
python3 -S examples/qwen_int8_excerpt.py --json --decode examples/qwen-bad-activation.json
```

Expected exit 1 · 预期退出码 1 · `activation_mismatch (before)`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

The 168 Qwen INT8 summaries require frequency and per-word accuracy assumptions. Two full rows separately discharge these assumptions from 1,792 observed BF16 words and matching I8 bytes. Model extraction and full inference remain external.<br>
Qwen INT8 的 168 份汇总需要频次与逐字精度前提。两整行另从实测的 1,792 个 BF16 权重与对应 I8 字节直接证明差异数。模型提取和完整推理在内核外。

[`SafeTensors.BF16.Summary.changes`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Policies.lean#L113) · 26 certificate declarations · 证书定理声明

[`docs/qwen-int8.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8.json) · [`docs/qwen-rounding.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-rounding.json)

```sh
out=$(mktemp -d) &&
python3 -S examples/qwen_int8_excerpt.py --inventory docs/qwen-int8.json --decode docs/qwen-rounding.json --json --output "$out"/issued &&
python3 -S examples/qwen_int8_excerpt.py --inventory docs/qwen-int8.json --decode docs/qwen-rounding.json --json --verify-lean "$out"/issued/PublishedINT8.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increment the first projection's stated ideal-policy change count.<br>首个投影的理想策略变化计数加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
SafeTensors.BF16.Summary.changes : ∀ (s : SafeTensors.BF16.Summary),
  s.check = true →
    s.denominator64 s.v = SafeTensors.BF16.unit64 →
      ∀ (words : List Nat),
        SafeTensors.BF16.Policy.frequency s.peak words = s.frequency →
          (∀ (w : Nat), w ∈ words → s.Accurate w) →
            s.division32.differences s.direct words = s.ideal ∧
              s.division32.differences s.wide words = s.division64 ∧
                s.division32.differences s.reciprocal32 words = s.reciprocal

PublishedINT8.valid : PublishedINT8.projections.all SafeTensors.BF16.Summary.check = true

PublishedINT8.changes : ∀ (s : SafeTensors.BF16.Summary),
  s ∈ PublishedINT8.projections →
    ∀ (words : List Nat),
      SafeTensors.BF16.Policy.frequency s.peak words = s.frequency →
        (∀ (w : Nat), w ∈ words → s.Accurate w) →
          s.division32.differences s.direct words = s.ideal ∧
            s.division32.differences s.wide words = s.division64 ∧
              s.division32.differences s.reciprocal32 words = s.reciprocal
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := PublishedINT8.projections.modify 0 (fun s => { s with ideal := s.ideal + 1 })
```

</details>

<details><summary>qwen · SafeTensors.BF16.Block.count</summary>

Layer 21, row 567. All 896 BF16 words and matching ONNX I8 bytes. Difference counts are 3, 0, 3 for exact ratio, FP64 division and FP32 reciprocal.<br>
第 21 层第 567 行全部 896 个 BF16 权重及对应 ONNX I8 字节。精确比例、FP64 除法、FP32 倒数乘法分别相差 3、0、3 处。

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [Audit · 核验](evidence/profiles.json)

[`docs/qwen-int8-block.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block.json)

```sh
out=$(mktemp -d) &&
python3 -S examples/qwen_int8_block.py --input docs/qwen-int8-block.json --json --output "$out"/issued &&
python3 -S examples/qwen_int8_block.py --input docs/qwen-int8-block.json --json --verify-lean "$out"/issued/QwenBlock.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Flip bit 0 of the first ONNX byte.<br>翻转首个 ONNX 字节的最低位。

```lean
SafeTensors.BF16.Block.count : ∀ (b : SafeTensors.BF16.Block),
  b.Valid →
    b.changes b.model.direct = b.predicted b.model.direct ∧
      b.changes b.model.wide = b.predicted b.model.wide ∧
        b.changes b.model.reciprocal32 = b.predicted b.model.reciprocal32

QwenBlock.validated : QwenBlock.row.Valid

QwenBlock.changes : QwenBlock.row.changes QwenBlock.row.model.direct = 3 ∧
  QwenBlock.row.changes QwenBlock.row.model.wide = 0 ∧ QwenBlock.row.changes QwenBlock.row.model.reciprocal32 = 3
```

</details>

<details><summary>qwen-wide · SafeTensors.BF16.Block.count</summary>

Layer 0, row 1486. The same three comparisons give 0, 1, 0 differences on 896 weights.<br>
第 0 层第 1486 行的 896 个权重。相同三项比较分别相差 0、1、0 处。

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [Audit · 核验](evidence/profiles.json)

[`docs/qwen-int8-block-wide.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block-wide.json)

```sh
out=$(mktemp -d) &&
python3 -S examples/qwen_int8_block.py --input docs/qwen-int8-block-wide.json --json --output "$out"/issued &&
python3 -S examples/qwen_int8_block.py --input docs/qwen-int8-block-wide.json --json --verify-lean "$out"/issued/QwenBlock.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Flip bit 0 of the first ONNX byte.<br>翻转首个 ONNX 字节的最低位。

```lean
SafeTensors.BF16.Block.count : ∀ (b : SafeTensors.BF16.Block),
  b.Valid →
    b.changes b.model.direct = b.predicted b.model.direct ∧
      b.changes b.model.wide = b.predicted b.model.wide ∧
        b.changes b.model.reciprocal32 = b.predicted b.model.reciprocal32

QwenBlock.validated : QwenBlock.row.Valid

QwenBlock.changes : QwenBlock.row.changes QwenBlock.row.model.direct = 0 ∧
  QwenBlock.row.changes QwenBlock.row.model.wide = 1 ∧ QwenBlock.row.changes QwenBlock.row.model.reciprocal32 = 0
```

</details>

<details><summary>ties · SafeTensors.Ties.sound</summary>

Check a strict Safetensors reload against PyTorch parameter identity and view offsets. Two leaves share the same storage and preserve all 16 initial values and loss 74, yet SGD changes all 8 results.<br>
核对 Safetensors 严格加载前后的 PyTorch 参数身份与视图偏移。两个参数仍共享存储，16 个初始读数和损失 74 均相同，一步 SGD 后 8 个物理位置的结果全部不同。

[`SafeTensors.Ties.sound`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L345) · [Audit · 核验](evidence/profiles.json)

[`examples/ties/tied.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/tied.json) · [`examples/ties/view.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/view.json) · [`examples/ties/split.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/split.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/ties.py examples/ties/tied.json --write "$out"/Proof.lean &&
python3 -S scripts/ties.py examples/ties/tied.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Give the head its own optimizer slot while keeping all recorded values and gradients.<br>给输出头分配独立参数和优化器槽位，保留全部实测权重与梯度。

```lean
SafeTensors.Ties.sound : ∀ {r : SafeTensors.Ties.Record}, r.check = true → r.Preserved

TiedReplay.checked : TiedReplay.sample.check = true

TiedReplay.result : TiedReplay.sample.Preserved
```

**Assumptions and limits · 前提与边界**

Trust the recorded object and storage identities and optimizer enumeration. The model uses two views of shared storage, one or two parameter objects and exact arithmetic. It excludes general autograd, rounding and concurrent writes.<br>
信任实测对象身份、存储身份与优化器枚举。两个视图共用存储，对应一个或两个参数对象。模型采用精确算术，不覆盖一般自动微分、舍入或并发写入。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/ties.py examples/ties/view.json --write "$out"/Proof.lean &&
python3 -S scripts/ties.py examples/ties/view.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `parameter_identity`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/ties.py examples/ties/split.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/ties.py examples/ties/split.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-dlpack

[`0ea83bacd`](https://github.com/shencebebetterme/lean-dlpack/tree/0ea83bacdbf1fd0cc48133157af08f76622c1d6e) · [中文](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/README.zh-CN.md) · Existing · 已有 · 11 modules · 711 declarations

**Featured replay · 首页案例** `lifetime` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy-bad.json) · [Scope](evidence/PREMISES.md#lifetime) · [前提](evidence/PREMISES.zh-CN.md#lifetime)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-dlpack --https
python3 factory.py --root ../one-checkout \
  certify lean-dlpack --profile lifetime
```

**Library scope · 项目用途**

Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds.<br>
检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。

**Library demo · 库内演示**

[`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104) · [`examples/numpy/transpose.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/numpy/transpose.json)

```sh
python3 tools/check_transfer.py examples/numpy/transpose.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/numpy/stale.json) · The capsule and consumer agree on byte 46, but the source view requires byte 18.<br>胶囊与接收方都读第 46 字节，源视图要求读第 18 字节。

```sh
python3 tools/check_transfer.py examples/numpy/stale.json
```

Expected exit 1 · 预期退出码 1 · `address_mismatch`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Read addresses across a versioned CPU DLPack handoff. Trusts the NumPy ABI and common allocation. Lifetime events, writes and GPU execution are outside the model.<br>
版本化 CPU DLPack 交接中的读取地址。信任 NumPy ABI 和共同分配区。未证明释放时序、写入和 GPU 执行。

[`DLPack.Handoff.same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104) · 6 certificate declarations · 证书定理声明

[`examples/numpy/transpose.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/numpy/transpose.json)

```sh
out=$(mktemp -d) &&
python3 tools/check_transfer.py --emit-lean examples/numpy/transpose.json > "$out"/Proof.lean &&
python3 tools/check_transfer.py --verify-lean "$out"/Proof.lean examples/numpy/transpose.json
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Move just the receiving view by two bytes.<br>仅将接收视图偏移两字节。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
DLPack.Handoff.same_reads : ∀ {h : DLPack.Handoff}, h.check = none → h.SameReads

Evidence.decision : Evidence.transfer.check = none

Evidence.allReads : Evidence.transfer.SameReads
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Evidence.transfer with received := { Evidence.transfer.received with dataOffset := Evidence.transfer.received.dataOffset + 2 } }
```

</details>

<details><summary>lifetime · DLPack.Lifetime.sound</summary>

Follow serial DLPack adoption, discard and refusal on NumPy CPU. Returning a view for a copy delays the callback from event 8 to 13 even though all 16 words and the total of three callbacks agree.<br>
跟踪 NumPy CPU 顺序接管、丢弃和拒收 DLPack。用视图代替复制会把回调从事件 8 推迟到 13，16 个读数和三次回调总数都不变。

[`DLPack.Lifetime.sound`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L576) · [Audit · 核验](evidence/profiles.json)

[`examples/lifetime/numpy.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy.json) · [`examples/lifetime/numpy-alt.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy-alt.json) · [`examples/lifetime/numpy-bad.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S tools/check_lifetime.py examples/lifetime/numpy.json --write "$out"/Proof.lean &&
python3 -S tools/check_lifetime.py examples/lifetime/numpy.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Move the callback ahead of the last borrowed handle's release.<br>将回调提前到最后一个借用句柄丢弃之前。

```lean
DLPack.Lifetime.sound : ∀ {ts : List DLPack.Lifetime.Trace}, DLPack.Lifetime.check ts = none → DLPack.Lifetime.SafeBatch ts

Observed.checked : DLPack.Lifetime.check Observed.sample = none

Observed.conclusion : DLPack.Lifetime.SafeBatch Observed.sample
```

**Assumptions and limits · 前提与边界**

Assume a complete serial history, accurate identities, full aliases or copies and no writes. Actual deallocation, partial overlap and concurrent callbacks are outside the proof.<br>
假定串行历史完整、身份准确、整块别名或复制且无写入。未证明实际内存释放、部分重叠或并发回调。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S tools/check_lifetime.py examples/lifetime/numpy-alt.json --write "$out"/Proof.lean &&
python3 -S tools/check_lifetime.py examples/lifetime/numpy-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `copy_aliases_parent`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S tools/check_lifetime.py examples/lifetime/numpy-bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S tools/check_lifetime.py examples/lifetime/numpy-bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-mxfp4-convert

[`adf09eec9`](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/adf09eec983af1bf45aac797054413572ec9c729) · [中文](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/README.zh-CN.md) · Existing · 已有 · 13 modules · 507 declarations

**Featured replay · 首页案例** `mxfp4-shards` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/misaligned.json) · [Scope](evidence/PREMISES.md#mxfp4-shards) · [前提](evidence/PREMISES.zh-CN.md#mxfp4-shards)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-mxfp4-convert --https
python3 factory.py --root ../one-checkout \
  certify lean-mxfp4-convert --profile mxfp4-shards
```

**Library scope · 项目用途**

Compare a GPT-OSS gate/up file pair and check the exact affine map on finite BF16 inputs.<br>
核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。

**Library demo · 库内演示**

[`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [`examples/pair/tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

```sh
python3 -S scripts/check_pair.py examples/pair/tiled.json
```

Exit 0 · 退出码 0

[Counterexample · 反例](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/row-major.json) · A row-major scale layout doubles 32 weights with unchanged payload bytes.<br>载荷字节未变，行主序的缩放布局却让 32 个权重翻倍。

```sh
python3 -S scripts/check_pair.py examples/pair/row-major.json
```

Expected exit 1 · 预期退出码 1 · `byte_mismatch`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Six Safetensors fields and exact finite BF16 affine outputs. The small pair runs offline. The full replay reads layer 0, expert 0 of GPT-OSS 20B and checks 5,760 rows. Trusts extraction and integer encoding. No GPU rounding guarantee.<br>
两份 Safetensors 的六个字段与有限 BF16 激活的精确仿射输出。小样本离线复验，完整路径读取 GPT-OSS 20B 第 0 层第 0 个专家的 5,760 行。信任提取及整数编码，未证明 GPU 舍入。

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · 6 certificate declarations · 证书定理声明

[`examples/pair/tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_pair.py --emit-lean examples/pair/tiled.json > "$out"/Proof.lean &&
python3 -S scripts/check_pair.py --verify-lean "$out"/Proof.lean examples/pair/tiled.json
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Flip a destination scale bit.<br>翻转目标尺度的一位。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
ModelConversion.accepted_bf16 : ∀ {s : ModelConversion.Shape} {a : ModelConversion.Source s} {t : ModelConversion.Target s},
  ModelConversion.audit a t = none →
    ∀ (x : ModelConversion.Activation s.cols),
      x.invalid = none →
        x.Valid ∧
          (∀ (r : s.SrcBias), t.affineBF16 (s.liveBias r) x = a.affineBF16 r x) ∧
            ∀ (r : s.DstBias), s.biasOf r = none → t.affineBF16 r x = 0

CheckedPair.decision : ModelConversion.audit (CheckedPair.src.source CheckedPair.dims) (CheckedPair.dst.target CheckedPair.dims) = none

CheckedPair.outputs : ∀ (x : ModelConversion.Activation CheckedPair.dims.cols),
  x.invalid = none →
    x.Valid ∧
      (∀ (r : CheckedPair.dims.SrcBias),
          (CheckedPair.dst.target CheckedPair.dims).affineBF16 (CheckedPair.dims.liveBias r) x =
            (CheckedPair.src.source CheckedPair.dims).affineBF16 r x) ∧
        ∀ (r : CheckedPair.dims.DstBias),
          CheckedPair.dims.biasOf r = none → (CheckedPair.dst.target CheckedPair.dims).affineBF16 r x = 0
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { CheckedPair.dst with scales := CheckedPair.dst.scales ^^^ 1 }
```

</details>

<details><summary>row-words · ModelConversion.accepted_bf16</summary>

Exercise the row and tile proof on a small pair. The optional full replay uses all 16,588,800 weights in one expert projection.<br>
用小投影复验逐行和分块证明。可选的完整复验覆盖一个专家投影的全部 16,588,800 个权重。

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [Audit · 核验](evidence/profiles.json)

[`examples/pair/tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_pair.py --row-words --emit-lean examples/pair/tiled.json > "$out"/Proof.lean &&
python3 -S scripts/check_pair.py --row-words --verify-lean "$out"/Proof.lean examples/pair/tiled.json
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Flip the first scale bit in the destination tile.<br>翻转目标分块的首个尺度位。

```lean
ModelConversion.accepted_bf16 : ∀ {s : ModelConversion.Shape} {a : ModelConversion.Source s} {t : ModelConversion.Target s},
  ModelConversion.audit a t = none →
    ∀ (x : ModelConversion.Activation s.cols),
      x.invalid = none →
        x.Valid ∧
          (∀ (r : s.SrcBias), t.affineBF16 (s.liveBias r) x = a.affineBF16 r x) ∧
            ∀ (r : s.DstBias), s.biasOf r = none → t.affineBF16 r x = 0

CheckedPair.decision : ModelConversion.audit (CheckedPair.src.source CheckedPair.dims) (CheckedPair.dst.target CheckedPair.dims) = none

CheckedPair.outputs : ∀ (x : ModelConversion.Activation CheckedPair.dims.cols),
  x.invalid = none →
    x.Valid ∧
      (∀ (r : CheckedPair.dims.SrcBias),
          (CheckedPair.dst.target CheckedPair.dims).affineBF16 (CheckedPair.dims.liveBias r) x =
            (CheckedPair.src.source CheckedPair.dims).affineBF16 r x) ∧
        ∀ (r : CheckedPair.dims.DstBias),
          CheckedPair.dims.biasOf r = none → (CheckedPair.dst.target CheckedPair.dims).affineBF16 r x = 0
```

</details>

<details><summary>mxfp4-shards · ModelConversion.Deploy.sound</summary>

Load GPT-OSS MXFP4 across three uneven K slices with Transformers and Gloo. Rounding the high-nibble start down to a byte changes 99 of 192 BF16 words. Both all-ones outputs agree, both basis outputs differ.<br>
用 Transformers 与 Gloo 分三段载入 GPT-OSS MXFP4。高半字节起点向下对齐到字节，192 个 BF16 字中有 99 个改变。全 1 输入的两个输出均相同，基向量的两个输出均改变。

[`ModelConversion.Deploy.sound`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L304) · [Audit · 核验](evidence/profiles.json)

[`examples/shards/split.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/split.json) · [`examples/shards/alternate.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/alternate.json) · [`examples/shards/misaligned.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/misaligned.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_shards.py examples/shards/split.json --write "$out"/Proof.lean &&
python3 -S scripts/check_shards.py examples/shards/split.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Apply the bias on rank 1 as well as rank 0. Recompute both probes with the same weights.<br>让 rank 1 与 rank 0 重复加偏置，保留全部权重并重算两组探针。

```lean
ModelConversion.Deploy.sound : ∀ {t : ModelConversion.Deploy.Trace},
  ModelConversion.Deploy.check t = true →
    ∀ (r : t.shape.SrcBias) (unit : Int) (x : Nat → Int),
      ModelConversion.Deploy.combined t r unit x = ModelConversion.Deploy.reference t r unit x

ShardReplay.checked : ModelConversion.Deploy.check ShardReplay.sample = true

ShardReplay.result : ∀ (r : ShardReplay.sample.shape.SrcBias) (unit : Int) (x : Nat → Int),
  ModelConversion.Deploy.combined ShardReplay.sample r unit x =
    ModelConversion.Deploy.reference ShardReplay.sample r unit x
```

**Assumptions and limits · 前提与边界**

Assume trusted source selection, rank order and activation slices. The projection result uses exact integer arithmetic. Arbitrary floating-point reductions and Gloo internals are external.<br>
假定来源选择、进程顺序和激活切片可信。投影采用精确整数算术。未证明任意浮点归约或 Gloo 内部实现。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_shards.py examples/shards/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/check_shards.py examples/shards/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `weight_mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/check_shards.py examples/shards/misaligned.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/check_shards.py examples/shards/misaligned.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

## Inference & compilers · 编译与推理

### lean-stablehlo

[`bb7537cd7`](https://github.com/shencebebetterme/lean-stablehlo/tree/bb7537cd7a202622318a24384e9e1bae26f6a6e4) · [中文](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/README.zh-CN.md) · Extended · 扩展 · 42 modules · 1,514 declarations

**Featured replay · 首页案例** `window` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/window/omitted.json) · [Scope](evidence/PREMISES.md#window) · [前提](evidence/PREMISES.zh-CN.md#window)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-stablehlo --https
python3 factory.py --root ../one-checkout \
  certify lean-stablehlo --profile window
```

**Library scope · 项目用途**

Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export.<br>
核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。

**Library demo · 库内演示**

[`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Profile.lean#L189) · [`examples/profile/aligned.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/profile/aligned.json)

```sh
python3 tools/check_profile.py examples/profile/aligned.json
```

Exit 0 · 退出码 0 · `preserved`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/profile/dense.json) · The dense profile admits a shape outside the export guards.<br>连续取值的部署范围允许不满足导出约束的形状。

```sh
python3 tools/check_profile.py examples/profile/dense.json
```

Expected exit 1 · 预期退出码 1 · `rejected`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Dynamic guards and read correspondence for the supported JAX reshape, slice and broadcast graph. The offline request supplies source constraints. MLIR replay checks the exported graph separately.<br>
指定 JAX reshape、slice、broadcast 图的动态约束及读取位置对应。离线请求给出源约束，另用 MLIR 模式核对导出图。

[`StableHLO.Profile.Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Profile.lean#L189) · 6 certificate declarations · 证书定理声明

[`examples/profile/aligned.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/profile/aligned.json)

```sh
out=$(mktemp -d) &&
python3 tools/check_profile.py --emit-lean examples/profile/aligned.json > "$out"/Proof.lean &&
python3 tools/check_profile.py --verify-lean "$out"/Proof.lean examples/profile/aligned.json
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Admit width 9 by reducing the width step to 1.<br>将宽度步长改成 1，使配置允许宽度 9。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
StableHLO.Profile.Request.same_reads : ∀ {r : StableHLO.Profile.Request}, r.Preserves → r.SameReads

checked : request.Preserves

reads : request.SameReads
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { request with width := { request.width with step := 1 } }
```

</details>

<details><summary>window · StableHLO.Window.sound</summary>

Check a transposed JAX dynamic write and read across four signed index ranges. Dropping the write-row correction keeps all 26 output words but changes 18 source addresses on XLA CPU.<br>
核对 JAX 转置部署下动态写入和读取的四个有符号索引区间。去掉写行的负索引修正后，XLA CPU 实测 26 个输出值全部相同，18 个来源地址却改变。

[`StableHLO.Window.sound`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Window.lean#L553) · [Audit · 核验](evidence/profiles.json)

[`examples/window/wrapped.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/window/wrapped.json) · [`examples/window/saturated.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/window/saturated.json) · [`examples/window/omitted.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/window/omitted.json)

```sh
out=$(mktemp -d) &&
python3 -S tools/check_window.py examples/window/wrapped.json --write "$out"/Proof.lean &&
python3 -S tools/check_window.py examples/window/wrapped.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Drop the read-row sign correction. The recorded call still agrees, but row −1 is also admitted.<br>去掉读行的负索引修正。实测调用仍然吻合，但配置还允许第 −1 行。

```lean
StableHLO.Window.sound : ∀ {r : StableHLO.Window.Record}, StableHLO.Window.check r = true → StableHLO.Window.Correct r

WindowReplay.checked : StableHLO.Window.check WindowReplay.sample = true

WindowReplay.result : StableHLO.Window.Correct WindowReplay.sample
```

**Assumptions and limits · 前提与边界**

One rank-two write/read pair with fixed extents. Trust the graph-template mapping and profile enforcement. Machine code and aliasing are outside the claim.<br>
限固定大小的二维矩阵及一对写入和读取。信任图与模板的对应和部署约束的执行。未覆盖机器码或存储别名。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S tools/check_window.py examples/window/saturated.json --write "$out"/Proof.lean &&
python3 -S tools/check_window.py examples/window/saturated.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `negative_start`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S tools/check_window.py examples/window/omitted.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S tools/check_window.py examples/window/omitted.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-microscaling

[`c7a25c9a7`](https://github.com/shencebebetterme/lean-microscaling/tree/c7a25c9a7d8365453bc904ad194d8243eb923480) · [中文](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/README.zh-CN.md) · Existing · 已有 · 61 modules · 1,900 declarations

**Featured replay · 首页案例** `narrow` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/narrow-below.json) · [Scope](evidence/PREMISES.md#narrow) · [前提](evidence/PREMISES.zh-CN.md#narrow)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-microscaling --https
python3 factory.py --root ../one-checkout \
  certify lean-microscaling --profile narrow
```

**Library scope · 项目用途**

Check each GGML MXFP4 × Q8_0 reduction prefix, even when the last word matches.<br>
检查 GGML MXFP4 × Q8_0 每步的累加值。即使最终字相同，也能发现中途的偏差。

**Library demo · 库内演示**

[`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/GGML/Replay.lean#L175) · [`examples/ggml-cpu.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/ggml-cpu.json)

```sh
python3 scripts/ggml_trace.py examples/ggml-cpu.json
```

Exit 0 · 退出码 0 · `4684dc70`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/ggml-bad-prefix.json) · Only the second prefix differs by one bit.<br>仅第二个累加前缀相差一位。

```sh
python3 scripts/ggml_trace.py examples/ggml-bad-prefix.json
```

Expected exit 1 · 预期退出码 1 · `"final_matches":true`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

All finite MXFP4 × Q8_0 prefix words under the declared split or fused policy, up to 16 blocks per proof. Trusts capture and policy choice. Backend dispatch is outside scope.<br>
指定分步或融合策略下 MXFP4 × Q8_0 的逐前缀有限值，每张证书最多 16 块。信任采集和策略选择，未证明后端分派。

[`MX.GGML.Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/GGML/Replay.lean#L175) · 4 certificate declarations · 证书定理声明

[`examples/ggml-cpu.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/ggml-cpu.json)

```sh
out=$(mktemp -d) &&
python3 scripts/ggml_trace.py --emit-lean examples/ggml-cpu.json > "$out"/Proof.lean &&
python3 scripts/ggml_trace.py --verify "$out"/Proof.lean examples/ggml-cpu.json
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Flip the second prefix's low bit while keeping the final word.<br>仅翻转第二段前缀的末位，最终字不变。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
MX.GGML.Capture.accepted : ∀ {c : MX.GGML.Capture} {r : MX.GGML.Summary}, c.replay = MX.GGML.Verdict.accepted r → c.Verified r

GGMLReplay.verdict : GGMLReplay.capture.replay = MX.GGML.Verdict.accepted GGMLReplay.report

GGMLReplay.evidence : GGMLReplay.capture.Verified GGMLReplay.report
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { GGMLReplay.capture with blocks := GGMLReplay.capture.blocks.modify 1 (fun b => { b with word := b.word ^^^ 1 }) }
```

</details>

<details><summary>narrow · MX.Narrow.Record.sound</summary>

Check MXFP4 block dots, a binary32 sum and a binary16 cast on NumPy CPU. One lane sign changes the nearest half from 3c02 to 3c01 while both narrow stages still round correctly to the same words.<br>
复算 NumPy CPU 的 MXFP4 块点积、binary32 总和和 binary16 转换。只改一个通道的符号，精确点积最近的半精度字从 3c02 变成 3c01，两级舍入却仍各自正确并且读数不变。

[`MX.Narrow.Record.sound`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/Narrow/Dot.lean#L143) · [Audit · 核验](evidence/profiles.json)

[`examples/narrow-above.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/narrow-above.json) · [`examples/narrow-tie.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/narrow-tie.json) · [`examples/narrow-below.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/narrow-below.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/narrow.py examples/narrow-above.json --write "$out"/Proof.lean &&
python3 -S scripts/narrow.py examples/narrow-above.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Replace −0 by −4 in the final block and update that block's word, keeping the final observations.<br>末块的 −0 改成 −4，同步更新该块点积字，保留全部最终读数。

```lean
MX.Narrow.Record.sound : ∀ {r : MX.Narrow.Record}, r.verdict = MX.Narrow.Verdict.accepted → r.Correct

NarrowReplay.checked : NarrowReplay.sample.verdict = MX.Narrow.Verdict.accepted

NarrowReplay.result : NarrowReplay.sample.Correct
```

**Assumptions and limits · 前提与边界**

The CLI accepts 1–16 blocks and finite words. Assume exact block dots and the specified rounding order. Reassociation and general floating-point precision are outside the claim.<br>
接口接受 1–16 个块和有限浮点字。假定精确块点积和指定舍入顺序。未覆盖运算重排与一般浮点精度。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/narrow.py examples/narrow-tie.json --write "$out"/Proof.lean &&
python3 -S scripts/narrow.py examples/narrow-tie.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `double_rounding`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/narrow.py examples/narrow-below.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/narrow.py examples/narrow-below.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-quantization

[`a879c0672`](https://github.com/shencebebetterme/lean-quantization/tree/a879c06724a2625516683b784b7ccac313d7aac3) · [中文](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/README.zh-CN.md) · Existing · 已有 · 82 modules · 3,177 declarations

**Featured replay · 首页案例** `qdq-axis` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/axis/omitted.json) · [Scope](evidence/PREMISES.md#qdq-axis) · [前提](evidence/PREMISES.zh-CN.md#qdq-axis)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-quantization --https
python3 factory.py --root ../one-checkout \
  certify lean-quantization --profile qdq-axis
```

**Library scope · 项目用途**

Decide whether one TOSA rescale can reproduce a full measured INT8 table from ONNX and ORT.<br>
核验 ONNX 和 ORT 实测 INT8 全表，判断能否用一次 TOSA 缩放复现。

**Library demo · 库内演示**

[`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/MeasuredTrace.lean#L101) · [`examples/measured/fit.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/measured/fit.json)

```sh
python3 -S scripts/replay_measured.py examples/measured/fit.json
```

Exit 0 · 退出码 0 · `measured_fit`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/measured/conflict.json) · Two rows force incompatible multipliers.<br>两行结果要求的乘数区间没有交集。

```sh
python3 -S scripts/replay_measured.py examples/measured/conflict.json
```

Expected exit 1 · 预期退出码 1 · `no_single_rescale`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

One static scalar INT8 DQ to Q trace, rank at most 32 and at most 2,048 total positions. Checks every captured value against one modeled TOSA rescale. Trusts graph extraction and runtimes.<br>
静态标量 INT8 DQ→Q 轨迹，秩至多 32，总位置数至多 2,048。逐项核对单次 TOSA 缩放模型。信任图提取和运行时采集。

[`Quantization.Measured.Trace.word_at`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/MeasuredTrace.lean#L101) · 13 certificate declarations · 证书定理声明

[`examples/measured/fit.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/measured/fit.json)

```sh
out=$(mktemp -d) &&
python3 scripts/replay_measured.py examples/measured/fit.json --certificate "$out"/Proof.lean &&
python3 scripts/replay_measured.py examples/measured/fit.json --require-certificate "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Change one optimized output only.<br>只改一个优化后输出。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Quantization.Measured.Trace.word_at : ∀ {t : Quantization.Measured.Trace} {ys : Vector Int 256} {m : Int} {s i : Nat} {x : Int},
  t.accept ys m s = true →
    t.inputs[i]? = some x →
      have y := Quantization.clip (-128) 127 ((Quantization.wordScale32 (x - t.iz) m s).toInt + t.oz);
      t.reference[i]? = some y ∧
        t.disabled[i]? = some y ∧ t.enabled[i]? = some y ∧ (t.target.bind fun x => x[i]?) = some y

MeasuredReplay.checked : MeasuredReplay.trace.accept MeasuredReplay.table 1696777204 38 = true

MeasuredReplay.deployment : ∀ {i : Nat} {x : Int},
  MeasuredReplay.trace.inputs[i]? = some x →
    have y :=
      Quantization.clip (-128) 127
        ((Quantization.wordScale32 (x - MeasuredReplay.trace.iz) 1696777204 38).toInt + MeasuredReplay.trace.oz);
    MeasuredReplay.trace.reference[i]? = some y ∧
      MeasuredReplay.trace.disabled[i]? = some y ∧
        MeasuredReplay.trace.enabled[i]? = some y ∧ (MeasuredReplay.trace.target.bind fun x => x[i]?) = some y
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { MeasuredReplay.trace with enabled := MeasuredReplay.trace.enabled.modify 0 (· + 1) }
```

</details>

<details><summary>qdq-axis · Quantization.QAxis.Trace.sound</summary>

Check ONNX per-axis INT8 QDQ across Transpose. Omitting the new axis changes 12 of 18 codes while every calibration output agrees. A second input exposes seven changed values in ORT CPU.<br>
检查 ONNX 逐轴 INT8 QDQ 跨转置改写。漏写新轴使 18 个量化编码中的 12 个变化，校准输出全部一致。换一个输入后 ORT CPU 出现七个输出差异。

[`Quantization.QAxis.Trace.sound`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/QAxis.lean#L194) · [Audit · 核验](evidence/profiles.json)

[`examples/axis/nchw.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/axis/nchw.json) · [`examples/axis/nhwc.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/axis/nhwc.json) · [`examples/axis/omitted.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/axis/omitted.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/qdq_axis.py examples/axis/nchw.json --write "$out"/Proof.lean &&
python3 -S scripts/qdq_axis.py examples/axis/nchw.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Swap the first two target scales while retaining the correct axis.<br>交换目标前两个尺度，保持轴不变。

```lean
Quantization.QAxis.Trace.sound : ∀ {t : Quantization.QAxis.Trace}, t.check = true → t.Preserves

AxisReplay.checked : AxisReplay.sample.check = true

AxisReplay.result : AxisReplay.sample.Preserves
```

**Assumptions and limits · 前提与边界**

Static ranks 2–6, at most 64 elements and the specified power-of-two scales. Trust graph parsing and capture. Other rounding and deployment environments remain external.<br>
限静态秩 2–6、最多 64 个元素和指定的二次幂尺度。信任图解析与采集。未覆盖其他舍入或部署环境。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/qdq_axis.py examples/axis/nhwc.json --write "$out"/Proof.lean &&
python3 -S scripts/qdq_axis.py examples/axis/nhwc.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `axis_mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/qdq_axis.py examples/axis/omitted.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/qdq_axis.py examples/axis/omitted.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-quant-audit

[`f0189bc9d`](https://github.com/shencebebetterme/lean-quant-audit/tree/f0189bc9d044d8d8f13e84469170fe7aa7c205be) · [中文](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/README.zh-CN.md) · Existing · 已有 · 14 modules · 512 declarations

**Featured replay · 首页案例** `vnni` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/vnni-bad-count.json) · [Scope](evidence/PREMISES.md#vnni) · [前提](evidence/PREMISES.zh-CN.md#vnni)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-quant-audit --https
python3 factory.py --root ../one-checkout \
  certify lean-quant-audit --profile vnni
```

**Library scope · 项目用途**

Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal.<br>
核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。

**Library demo · 库内演示**

[`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/Plan.lean#L236) · [`examples/fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.repaired.json)

```sh
./lean-audit verify examples/fanout.json examples/fanout.repaired.json
```

Exit 0 · 退出码 0 · `"replayed": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.json) · One pair saturates to 32767 instead of 64770.<br>一对乘积之和应为 64770，饱和后只剩 32767。

```sh
./lean-audit check examples/fanout.json
```

Expected exit 1 · 预期退出码 1 · `"wide": 64770`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

U8 × S8 repair in the supported matrix and Gather format, including the observed CPU batch. Trusts graph extraction and captured results. Backend behavior beyond the sample is unverified.<br>
指定矩阵和 Gather 格式的 U8 × S8 修复及 CPU 实测批次。信任图提取与采集，未证明其他运行时输入的真实后端行为。

[`DeploymentAudit.Capture.agrees`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/Capture.lean#L58) · 11 certificate declarations · 证书定理声明

[`examples/fanout.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.json) · [`examples/fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.repaired.json) · [`examples/rows.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/rows.json) · [`examples/cpu.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/cpu.json)

```sh
out=$(mktemp -d) &&
./lean-audit verify examples/fanout.json examples/fanout.repaired.json --rows examples/rows.json --observed examples/cpu.json --certificate "$out"/Proof.lean &&
./lean-audit verify examples/fanout.json examples/fanout.repaired.json --rows examples/rows.json --observed examples/cpu.json --require-certificate "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increment one observed CPU output.<br>一个 CPU 实测输出加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
DeploymentAudit.Capture.agrees : ∀ {c : DeploymentAudit.Capture} {a b : DeploymentAudit.Archive} {cost : Nat},
  a.check b cost = true → c.fits a = true → c.Agrees a b

ProjectionEvidence.sampled : ProjectionEvidence.capture.fits ProjectionEvidence.original = true

ProjectionEvidence.observations : ProjectionEvidence.capture.Agrees ProjectionEvidence.original ProjectionEvidence.repaired
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { ProjectionEvidence.capture with outputs := ProjectionEvidence.capture.outputs.modify 0 fun o =>
  (o.1, o.2.modify 0 (fun r => r.modify 0 (· + 1))) }
```

</details>

<details><summary>vnni · DeploymentAudit.VNNI.sound</summary>

Check both VNNI accumulators against a packed U8 × S8 projection and compare with ONNX Runtime CPU. Counting 37 logical bytes instead of 48 physical bytes in the cross term adds 21,131 to the result.<br>
核对 U8 × S8 投影的两个 VNNI 累加器并对照 ONNX Runtime CPU。零点交叉项把实际的 48 个字节按逻辑长度 37 计入，输出增加 21,131。

[`DeploymentAudit.VNNI.sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/VNNI.lean#L122) · [Audit · 核验](evidence/profiles.json)

[`examples/vnni.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/vnni.json) · [`examples/vnni-alt.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/vnni-alt.json) · [`examples/vnni-bad-count.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/vnni-bad-count.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/vnni.py examples/vnni.json --write "$out"/Proof.lean &&
python3 -S scripts/vnni.py examples/vnni.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Swap two packed weights. Every measured dword still agrees until input byte 0 changes.<br>交换两个打包权重，所有实测寄存器值仍然相同。改动输入首字节即可区分。

```lean
DeploymentAudit.VNNI.sound : ∀ {t : DeploymentAudit.VNNI.Trace}, t.check = true → DeploymentAudit.VNNI.Agreement t

VNNIReplay.checked : VNNIReplay.sample.check = true

VNNIReplay.result : DeploymentAudit.VNNI.Agreement VNNIReplay.sample
```

**Assumptions and limits · 前提与边界**

One row and column, K from 1 to 128 in the CLI. The C harness injects the tail error. Trust register capture and decoding. CPU implementation correctness remains external.<br>
命令限一行一列，K 为 1–128。尾块错误由 C 测试程序注入。信任寄存器读数和解码。未证明处理器实现。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/vnni.py examples/vnni-alt.json --write "$out"/Proof.lean &&
python3 -S scripts/vnni.py examples/vnni-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `cross-term count`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/vnni.py examples/vnni-bad-count.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/vnni.py examples/vnni-bad-count.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-moe-routing

[`1dfb99c12`](https://github.com/shencebebetterme/lean-moe-routing/tree/1dfb99c121947d89104201c2a5a2b1c347bb621e) · [中文](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/README.zh-CN.md) · Extended · 扩展 · 14 modules · 461 declarations

**Featured replay · 首页案例** `workers` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/workers-bad.json) · [Scope](evidence/PREMISES.md#workers) · [前提](evidence/PREMISES.zh-CN.md#workers)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-moe-routing --https
python3 factory.py --root ../one-checkout \
  certify lean-moe-routing --profile workers
```

**Library scope · 项目用途**

Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference.<br>
追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。

**Library demo · 库内演示**

[`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Parallel.lean#L337) · [`examples/ep.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep.json)

```sh
lake exe moe --ep examples/ep.json examples/ep-transport.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep-transport-bad.json) · The exchange disagrees with the expected expert jobs or responses.<br>通信记录与应分发的任务或返回的专家结果不一致。

```sh
lake exe moe --ep examples/ep.json examples/ep-transport-bad.json
```

Expected exit 1 · 预期退出码 1 · `transport`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Job identity, inverse and weighted merge through two Gloo exchanges. The dense scores, gates and integer expert responses are trusted. The proof covers routing around the expert kernels.<br>
两次 Gloo 通信中的任务身份、逆置换与加权合并。信任稠密评分、门控和整数专家响应，未验证专家计算内核。

[`Moe.EP.Trace.restored_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Parallel.lean#L296) · 5 certificate declarations · 证书定理声明

[`examples/ep.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep.json) · [`examples/ep-transport.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep-transport.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/moe --emit-lean --ep examples/ep.json examples/ep-transport.json > "$out"/Proof.lean &&
python3 scripts/verify_ep.py examples/ep.json examples/ep-transport.json "$out"/Proof.lean --expect accept
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increment a restored value after the return exchange.<br>将返回交换后恢复的一个值加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Moe.EP.Trace.restored_exact : ∀ {t : Moe.EP.Trace} {rs : List Moe.EP.Rank},
  t.accept rs = true → t.restored = List.map (Moe.EP.Trace.read t.responses) t.work

Captured.verdict : Captured.trace.accept Captured.ranks = true

Captured.restored : Captured.trace.restored = List.map (Moe.EP.Trace.read Captured.trace.responses) Captured.trace.work
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Captured.trace with restored := Captured.trace.restored.modify 0 (· + 1) }
```

</details>

<details><summary>workers · Moe.Workers.Trace.sound</summary>

Check each expert's local inputs, weights and ReLU activations against an integer reference. A wrong read survives three Gloo exchanges and leaves every combined value unchanged.<br>
逐一核对专家读取的输入、本地权重和 ReLU 激活与整数参考实现。一次错读能通过三轮 Gloo 通信，所有合并值仍相同。

[`Moe.Workers.Trace.sound`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Workers.lean#L494) · [Audit · 核验](evidence/profiles.json)

[`examples/workers.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/workers.json) · [`examples/workers-alt.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/workers-alt.json) · [`examples/workers-bad.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/workers-bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/workers.py examples/workers.json --write "$out"/Proof.lean &&
python3 -S scripts/workers.py examples/workers.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Increase one input of job 5 by one before the worker MLP.<br>任务 5 在进入专家前将第一个输入加一。

```lean
Moe.Workers.Trace.sound : ∀ {t : Moe.Workers.Trace},
  t.verdict = Moe.Workers.Verdict.ok →
    t.combined = t.single ∧
      t.restored = List.map t.response t.work ∧
        t.inverse.Perm (List.range t.wire.length) ∧ t.observed.Perm (List.map t.expected t.work.zipIdx)

WorkerReplay.checked : WorkerReplay.sample.verdict = Moe.Workers.Verdict.ok

WorkerReplay.result : WorkerReplay.sample.combined = WorkerReplay.sample.single ∧
  WorkerReplay.sample.restored = List.map WorkerReplay.sample.response WorkerReplay.sample.work ∧
    WorkerReplay.sample.inverse.Perm (List.range WorkerReplay.sample.wire.length) ∧
      WorkerReplay.sample.observed.Perm (List.map WorkerReplay.sample.expected WorkerReplay.sample.work.zipIdx)
```

**Assumptions and limits · 前提与边界**

Trust the source features, scores, gates and global model. Integer arithmetic assumes representable machine results. Floating-point kernels and router training are outside the claim.<br>
信任源特征、评分、门控与全局模型。机器整数须能表示运算结果。未覆盖浮点内核或路由器训练。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/workers.py examples/workers-alt.json --write "$out"/Proof.lean &&
python3 -S scripts/workers.py examples/workers-alt.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `worker_input`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/workers.py examples/workers-bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/workers.py examples/workers-bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-kv-cache

[`98cad7d03`](https://github.com/shencebebetterme/lean-kv-cache/tree/98cad7d03fc9b451787174b1c2d4ccf403c134fc) · [中文](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.zh-CN.md) · New · 新建 · 14 modules · 601 declarations

**Featured replay · 首页案例** `kv-cache` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/bad.json) · [Scope](evidence/PREMISES.md#kv-cache) · [前提](evidence/PREMISES.zh-CN.md#kv-cache)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-kv-cache --https
python3 factory.py --root ../one-checkout \
  certify lean-kv-cache --profile kv-cache
```

**Library scope · 项目用途**

Check which release populated each physical page read during a Llama prefix hit.<br>
检查 Llama 命中前缀时，各物理缓存页来自哪个权重版本。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/bad.json) · A masked weight change leaves the logits unchanged even when the request reads a stale prefix.<br>权重变化被后续运算掩盖，读取旧版前缀时 logits 仍然相同。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

A recorded CPU cache under a version isolation policy. Trust the block observations and version assignments. Output quality and unobserved device memory accesses are external.<br>
对 CPU 缓存记录应用版本隔离策略。信任块访问记录与版本分配，未判断模型质量或未采集的设备读写。

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52) · 7 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Change the first page read.<br>修改首次读页的地址。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
KVCache.sound : ∀ {t : KVCache.Trace}, KVCache.check t = true → KVCache.Valid t

Replay.checked : KVCache.check Replay.sample = true

Replay.result : KVCache.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with events := Replay.sample.events.modify 0 fun | .run f => .run { f with reads := f.reads.modify 0 (· + 1) } | e => e }
```

</details>

<details><summary>kv-cache · KVCache.sound</summary>

Check which release populated each physical page read during a Llama prefix hit. A masked weight change leaves the logits unchanged even when the request reads a stale prefix.<br>
检查 Llama 命中前缀时，各物理缓存页来自哪个权重版本。权重变化被后续运算掩盖，读取旧版前缀时 logits 仍然相同。

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Change the first page read.<br>修改首次读页的地址。

```lean
KVCache.sound : ∀ {t : KVCache.Trace}, KVCache.check t = true → KVCache.Valid t

Replay.checked : KVCache.check Replay.sample = true

Replay.result : KVCache.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

A recorded CPU cache under a version isolation policy. Trust the block observations and version assignments. Output quality and unobserved device memory accesses are external.<br>
对 CPU 缓存记录应用版本隔离策略。信任块访问记录与版本分配，未判断模型质量或未采集的设备读写。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-tensor-layout

[`63251338b`](https://github.com/shencebebetterme/lean-tensor-layout/tree/63251338b9d0fa69a773517a5e3f7480ca70e58d) · [中文](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.zh-CN.md) · New · 新建 · 5 modules · 137 declarations

**Featured replay · 首页案例** `tensor-layout` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/bad.json) · [Scope](evidence/PREMISES.md#tensor-layout) · [前提](evidence/PREMISES.zh-CN.md#tensor-layout)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-tensor-layout --https
python3 factory.py --root ../one-checkout \
  certify lean-tensor-layout --profile tensor-layout
```

**Library scope · 项目用途**

Compare TorchAO NVFP4 scale bytes with the batched addresses reported by CUTLASS.<br>
对照 TorchAO 的 NVFP4 缩放字节与 CUTLASS 计算的批量地址。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/bad.json) · Flattening matrices before padding can preserve the byte count while moving the second batch's scales.<br>先将矩阵拼平再填充，字节总数可以保持不变，第二批缩放因子却发生错位。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

The host layout and the recorded scale values. Trust the selected operand and shape. No GPU kernel, numerical error bound or general claim of a defect in either library.<br>
核对主机端布局与给定缩放值，信任操作数和形状的选择。未执行 GPU 内核，未证明数值误差界或任一库有普遍缺陷。

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · 9 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Clear the packed scale table.<br>清空打包后的缩放表。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
TensorLayout.sound : ∀ {t : TensorLayout.Trace}, TensorLayout.check t = true → TensorLayout.Valid t

Replay.checked : TensorLayout.check Replay.sample = true

Replay.result : TensorLayout.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with packed := 0 }
```

</details>

<details><summary>tensor-layout · TensorLayout.sound</summary>

Compare TorchAO NVFP4 scale bytes with the batched addresses reported by CUTLASS. Flattening matrices before padding can preserve the byte count while moving the second batch's scales.<br>
对照 TorchAO 的 NVFP4 缩放字节与 CUTLASS 计算的批量地址。先将矩阵拼平再填充，字节总数可以保持不变，第二批缩放因子却发生错位。

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Clear the packed scale table.<br>清空打包后的缩放表。

```lean
TensorLayout.sound : ∀ {t : TensorLayout.Trace}, TensorLayout.check t = true → TensorLayout.Valid t

Replay.checked : TensorLayout.check Replay.sample = true

Replay.result : TensorLayout.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

The host layout and the recorded scale values. Trust the selected operand and shape. No GPU kernel, numerical error bound or general claim of a defect in either library.<br>
核对主机端布局与给定缩放值，信任操作数和形状的选择。未执行 GPU 内核，未证明数值误差界或任一库有普遍缺陷。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

## Wallets & Web3 · 钱包与 Web3

### lean-reorg

[`c43220509`](https://github.com/shencebebetterme/lean-reorg/tree/c43220509a3f5d599d795cd6bcada077a3bba93c) · [中文](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/README.zh-CN.md) · New · 新建 · 8 modules · 242 declarations

**Featured replay · 首页案例** `receipt-window` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-collision.json) · [Scope](evidence/PREMISES.md#receipt-window) · [前提](evidence/PREMISES.zh-CN.md#receipt-window)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-reorg --https
python3 factory.py --root ../one-checkout \
  certify lean-reorg --profile receipt-window
```

**Library scope · 项目用途**

Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs.<br>
重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。

**Library demo · 库内演示**

[`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171) · [`examples/fork-replay.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/fork-replay.json)

```sh
.lake/build/bin/reorg --require-recovery examples/fork-replay.json
```

Exit 0 · 退出码 0 · `"indexed":3`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/missing-backfill.json) · An interrupted backfill misses the third canonical log.<br>断线后的补扫漏掉了第三条规范链日志。

```sh
.lake/build/bin/reorg --require-recovery examples/missing-backfill.json
```

Expected exit 1 · 预期退出码 1 · `"firstDifference":2`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Structural fork recovery with a retained prefix and complete ordered backfill. The canonical chain is supplied. Use --require-recovery to exclude final-state comparison alone.<br>
在给定规范链、保留前缀及完整有序补扫下证明分叉恢复。使用 --require-recovery 排除只比较最终状态的路径。

[`Reorg.recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171) · 3 certificate declarations · 证书定理声明

[`examples/fork-replay.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/fork-replay.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/reorg --require-recovery --certificate "$out"/Proof.lean examples/fork-replay.json &&
python3 scripts/verify.py --require-recovery examples/fork-replay.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Omit a log in the first backfill, leaving a complete later scan.<br>首次补扫丢一条日志，保留后续的完整扫描。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Reorg.recovery_sound : ∀ {chainId : Nat} {blocks : List Reorg.Block} {events : List Reorg.Action},
  Reorg.checkRecovery chainId blocks events = true →
    Reorg.recordingValid chainId blocks events = true ∧
      Reorg.Stages blocks events ∧ Reorg.replay events = Reorg.rebuild blocks

accepted : Reorg.checkRecovery chainId blocks events = true

consistent : Reorg.recordingValid chainId blocks events = true ∧
  Reorg.Stages blocks events ∧ Reorg.replay events = Reorg.rebuild blocks
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := events.modify 6 (fun | .scan logs => .scan logs.dropLast | a => a)
```

</details>

<details><summary>receipt-window · Reorg.Receipts.audit_sound</summary>

Rebuild a filtered log window from complete transaction lists and receipts. For the second transaction in a Ganache block the receipt gives log indices 0–2 where the range query returns 3–5.<br>
从完整交易列表和收据重建过滤日志。Ganache 同一区块第二笔交易的收据给出编号 0–2，区间查询返回 3–5。

[`Reorg.Receipts.audit_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Receipts.lean#L147) · [Audit · 核验](evidence/profiles.json)

[`examples/receipt-window.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-window.json) · [`examples/receipt-narrow.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-narrow.json) · [`examples/receipt-collision.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-collision.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/receipts.py examples/receipt-window.json --write "$out"/Proof.lean &&
python3 -S scripts/receipts.py examples/receipt-window.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Drop the reverted transaction's log-free receipt.<br>删除执行回退交易的无日志收据。

```lean
Reorg.Receipts.audit_sound : ∀ {w : Reorg.Receipts.Window}, Reorg.Receipts.audit w = true → Reorg.Receipts.Corresponds w

ReceiptReplay.checked : Reorg.Receipts.audit ReceiptReplay.sample = true

ReceiptReplay.result : Reorg.Receipts.Corresponds ReceiptReplay.sample
```

**Assumptions and limits · 前提与边界**

Trust the chosen suffix, complete block bodies and RPC receipts. No consensus, inclusion or finality guarantee follows from agreement with a range query.<br>
信任选定分支、完整区块内容和 RPC 收据。与区间查询一致不能证明共识、链上包含性或最终性。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/receipts.py examples/receipt-narrow.json --write "$out"/Proof.lean &&
python3 -S scripts/receipts.py examples/receipt-narrow.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `receipt_log_index`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/receipts.py examples/receipt-collision.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/receipts.py examples/receipt-collision.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-wallet-calls

[`c3071bcc3`](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97) · [中文](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md) · Extended · 扩展 · 20 modules · 689 declarations

**Featured replay · 首页案例** `wallet-delivery` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/redirected.json) · [Scope](evidence/PREMISES.md#wallet-delivery) · [前提](evidence/PREMISES.zh-CN.md#wallet-delivery)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-wallet-calls --https
python3 factory.py --root ../one-checkout \
  certify lean-wallet-calls --profile wallet-delivery
```

**Library scope · 项目用途**

Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks.<br>
核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。

**Library demo · 库内演示**

[`confirmed_attribution`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Audit.lean#L182) · [`examples/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/atomic.json)

```sh
lake exe wallet examples/atomic.json
```

Exit 0 · 退出码 0 · `"receipts":2`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/unsafe-fallback.json) · A client attempts separate transactions despite a mandatory atomic batch.<br>调用方要求原子执行，客户端却尝试拆成独立交易。

```sh
lake exe wallet examples/unsafe-fallback.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"serial_fallback"`

**Implementation replay · 实现重放**

Bind viem requests to Anvil Multicall frames and four logs, including identical calls.<br>
核对 viem 请求、Anvil 的 Multicall 执行帧及四条日志，区分内容相同的调用。

[`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evm.lean#L255) · [`examples/evm/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/evm/atomic.json)

```sh
.lake/build/bin/wallet --evm examples/evm/atomic.json
```

Exit 0 · 退出码 0 · `"logOwners":[0,0,1,1]`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/evm/mismatch.json) · The request changed while its receipt and journal stayed the same.<br>回执和执行日志保持不变，请求数据却被改写。

```sh
.lake/build/bin/wallet --evm examples/evm/mismatch.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"calldata"`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Attribution, rollback and skipped calls on local EVM batches. Additional proofs cover wallet decisions and complete viem retries for two RPC errors. Trusts capture, chain context and log attribution in ordinary mode. No finality claim.<br>
本地 EVM 批次的归属、回滚与跳过项。另核验普通钱包决策及两种 RPC 错误下的完整 viem 重试。信任采集和链上下文，普通模式还信任日志归属。未证明终局性。

[`Wallet.Evm.Capture.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evidence.lean#L62) · 13 certificate declarations · 证书定理声明

[`examples/evm/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/evm/atomic.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/wallet --evm --certificate "$out"/Proof.lean examples/evm/atomic.json &&
python3 scripts/verify.py examples/evm/atomic.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Move a log to the next frame with all receipts fixed. Recheck its position and owner.<br>保留全部收据，把一条日志移到下一帧，复核日志位置与所属调用。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Wallet.Evm.Capture.evidence : ∀ {x : Wallet.Evm.Capture}, x.valid = true → x.Evidence

accepted : sample.valid = true

certified : sample.Evidence ∧
  sample.attempted = [0, 1, 2] ∧
    sample.committed = [0, 1, 2] ∧
      sample.skipped = [] ∧
        sample.logOwners = [0, 0, 1, 1] ∧
          sample.confirmed = true ∧
            sample.trace.transactionByCall =
              [some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521",
                some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521",
                some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521"]
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { sample with transactions := sample.transactions.modify 0 fun tx =>
  let logs := (tx.children.take 1).flatMap (fun a : Wallet.Evm.Action => a.frame.logs)
  let xs := tx.children.modify 0 fun a => { a with frame := { a.frame with logs := [] } }
  { tx with children := xs.modify 1 fun a =>
    { a with frame := { a.frame with logs := logs ++ a.frame.logs } } } }
```

</details>

<details><summary>wallet · Wallet.Recording.evidence</summary>

Atomic SDK batch. Check polling, receipt attribution and transaction hashes from a supplied journal.<br>
原子 SDK 批次。给定执行日志，核验轮询、收据归属和交易哈希。

[`Wallet.Recording.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Recording.lean#L146) · [Audit · 核验](evidence/profiles.json)

[`examples/sdk/atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/sdk/atomic.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/wallet --certificate "$out"/Proof.lean examples/sdk/atomic.json &&
python3 scripts/verify.py --wallet examples/sdk/atomic.json "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Omit the last call index with polls and receipts fixed. Recheck confirmation and transaction attribution.<br>保留轮询和收据，省略末次调用的编号，复核确认状态与交易归属。

```lean
Wallet.Recording.evidence : ∀ {x : Wallet.Recording}, x.valid = true → x.Evidence

accepted : sample.valid = true

certified : sample.Evidence ∧
  sample.trace.decision =
    { valid := true, confirmed := true, phase := "confirmed", fallback := "blocked", rpcError := none,
      atomicCapability := Wallet.Atomic.supported, calls := 3, polls := 2, receipts := 1,
      transactionByCall :=
        [some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521",
          some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521",
          some "0x8db3af6e7d528494027fe77e7e9607dd84c8affc002471a44e37bdd46d5f7521"],
      reason := none }
```

</details>

<details><summary>viem-allowed · Wallet.Evm.FallbackRun.evidence</summary>

A controlled −32601 followed by mined transactions. The policy allows fallback.<br>
受控注入 −32601，后续交易实际打包。策略允许降级。

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [Audit · 核验](evidence/profiles.json)

[`examples/viem/method-not-found.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/method-not-found.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/wallet --viem --certificate "$out"/Proof.lean examples/viem/method-not-found.json &&
python3 scripts/verify.py --viem examples/viem/method-not-found.json "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Revert the last transaction at status 600. Check the committed slots and the opposite retry decision.<br>保留状态码 600，让末笔交易回滚，复核提交位置和相反的重试决策。

```lean
Wallet.Evm.FallbackRun.evidence : ∀ {x : Wallet.Evm.FallbackRun}, x.executionMatches = true → x.Evidence

executed : sample.executionMatches = true

certified : sample.Evidence ∧
  sample.decision =
    { valid := true, confirmed := false, executionMatches := true, rpcError := -32601, sdkStatus := 600,
      phase := "serial_submitted", fallback := "observed", transactionByCall := [], observedCommitted := [0, 2],
      reason := none }
```

</details>

<details><summary>viem-blocked · Wallet.Evm.FallbackRun.evidence</summary>

Anvil returned −32602. The SDK submitted transactions. Issuance exits 1 for policy refusal. Verification exits 0 for a correct rejection proof.<br>
Anvil 返回 −32602，SDK 仍然提交。策略拒绝使发证退出 1，拒绝证明正确使核验退出 0。

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [Audit · 核验](evidence/profiles.json)

[`examples/viem/anvil.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/anvil.json)

```sh
out=$(mktemp -d) &&
{ status=0
.lake/build/bin/wallet --viem --certificate "$out"/Proof.lean examples/viem/anvil.json || status=$?
test "$status" -eq 1
} &&
python3 scripts/verify.py --viem examples/viem/anvil.json "$out"/Proof.lean
```

Issue · 发证 1 · Verify · 核验 0

**Kernel control · 内核反例** Revert the last transaction at status 600. Check the committed slots and the opposite retry decision.<br>保留状态码 600，让末笔交易回滚，复核提交位置和相反的重试决策。

```lean
Wallet.Evm.FallbackRun.evidence : ∀ {x : Wallet.Evm.FallbackRun}, x.executionMatches = true → x.Evidence

executed : sample.executionMatches = true

certified : sample.Evidence ∧
  sample.decision =
    { valid := false, confirmed := false, executionMatches := true, rpcError := -32602, sdkStatus := 600,
      phase := "fallback_blocked", fallback := "blocked", transactionByCall := [], observedCommitted := [0, 2],
      reason := some "serial_fallback" }
```

</details>

<details><summary>wallet-delivery · Wallet.Delivery.sound</summary>

Follow three Viem waits across an Anvil rollback. All three receipts succeed and the counter returns to 13, yet a replacement using the same nonce credits item 8 with three units intended for item 9.<br>
跟踪 Anvil 回滚前后的三次 Viem 等待。三笔交易都成功，计数器也回到 13，但同 nonce 替换把 3 个单位记给了条目 8，原请求指定的是 9。

[`Wallet.Delivery.sound`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/DeliveryProof.lean#L277) · [Audit · 核验](evidence/profiles.json)

[`examples/delivery/reincluded.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/reincluded.json) · [`examples/delivery/repriced.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/repriced.json) · [`examples/delivery/redirected.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/redirected.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/delivery.py examples/delivery/reincluded.json --write "$out"/Proof.lean &&
python3 -S scripts/delivery.py examples/delivery/reincluded.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Restore the first orphaned receipt position, keeping the same transaction hash.<br>将首份回执位置换回旧分支，交易哈希保持不变。

```lean
Wallet.Delivery.sound : ∀ {x : Wallet.Delivery.Trace}, Wallet.Delivery.check x = true → Wallet.Delivery.Recovered x

DeliveryReplay.checked : Wallet.Delivery.check DeliveryReplay.sample = true

DeliveryReplay.result : Wallet.Delivery.Recovered DeliveryReplay.sample
```

**Assumptions and limits · 前提与边界**

Trust both suffixes from one node and the intended calls. The dedicated contract emits one log per successful call. No finality or general Viem guarantee follows.<br>
信任同一节点的两个分支与预期调用。专用合约每次成功调用发出一条日志。未证明最终性或 Viem 的一般行为。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/delivery.py examples/delivery/repriced.json --write "$out"/Proof.lean &&
python3 -S scripts/delivery.py examples/delivery/repriced.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `replacement_input`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/delivery.py examples/delivery/redirected.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/delivery.py examples/delivery/redirected.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-erc7683

[`f7f2d0ba7`](https://github.com/shencebebetterme/lean-erc7683/tree/f7f2d0ba7ae826062a64639b9a6acc5629692547) · [中文](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/README.zh-CN.md) · Existing · 已有 · 8 modules · 606 declarations

**Featured replay · 首页案例** `intent-batch` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/reused.json) · [Scope](evidence/PREMISES.md#intent-batch) · [前提](evidence/PREMISES.zh-CN.md#intent-batch)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-erc7683 --https
python3 factory.py --root ../one-checkout \
  certify lean-erc7683 --profile intent-batch
```

**Library scope · 项目用途**

Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints.<br>
重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。

**Library demo · 库内演示**

[`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Check.lean#L65) · [`examples/filled.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/filled.json)

```sh
lake exe intents examples/filled.json
```

Exit 0 · 退出码 0 · `"outcome":"fulfilled"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/wrong-recipient.json) · The amounts balance, but the payment goes to the wrong recipient.<br>金额平衡，收款人却与订单不符。

```sh
lake exe intents examples/wrong-recipient.json
```

Expected exit 1 · 预期退出码 1 · `"reason":"invalidTransition"`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

One finalized resolver order under a fixed ERC-7683 protocol. Covers ABI values, prefix accounting and recipient. Trusts custody, finality and exact transfers.<br>
固定 ERC-7683 resolver 协议下单笔终局订单的 ABI、逐前缀会计与收款人。信任托管、终局性与精确转账。

[`Intents.checked_prefixes`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Evidence.lean#L34) · 12 certificate declarations · 证书定理声明

[`examples/filled.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/filled.json)

```sh
out=$(mktemp -d) &&
python3 scripts/verify_intent.py --write examples/filled.json "$out"/Proof.lean &&
python3 scripts/verify_intent.py examples/filled.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Duplicate the final refund event.<br>重复最后的退款事件。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Intents.checked_prefixes : ∀ {α : Type} [inst : DecidableEq α] {encode : Intents.ABI.Chunks → α} {doc : Intents.EncodedRecord α},
  Intents.checkWith encode doc = Intents.Verdict.accepted → Intents.PrefixAccounting doc.order doc.events

ConcreteIntent.accepted : Intents.checkWith Intents.ABI.pack ConcreteIntent.observed = Intents.Verdict.accepted

ConcreteIntent.every_prefix : Intents.PrefixAccounting ConcreteIntent.observed.order ConcreteIntent.observed.events
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { ConcreteIntent.observed with events := ConcreteIntent.observed.events ++ ConcreteIntent.observed.events.drop 3 }
```

</details>

<details><summary>intent-batch · Intents.Batch.sound</summary>

Match each payment to one earlier delivery in the same source domain. Two local pools admit order 42. A relay keyed only by ID reuses delivery 6 while all three isolated histories pass.<br>
按来源域核对每笔付款与在先交付。两个本地托管池都有 42 号订单，只按订单号索引的中继让两笔付款共用第 6 次调用的交付记录。三笔逐单检查仍通过。

[`Intents.Batch.sound`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L646) · [Audit · 核验](evidence/profiles.json)

[`examples/batch/interleaved.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/interleaved.json) · [`examples/batch/alternate.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/alternate.json) · [`examples/batch/reused.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/reused.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_batch.py examples/batch/interleaved.json --write "$out"/Proof.lean &&
python3 -S scripts/check_batch.py examples/batch/interleaved.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Cite order 42's receipt on the payment for order 7 in the same pool.<br>把同一托管池中 7 号订单的付款依据改为 42 号订单的交付记录。

```lean
Intents.Batch.sound : ∀ {t : Intents.Batch.Trace}, Intents.Batch.judge t = Intents.Batch.Verdict.accepted → Intents.Batch.Settlement t

BatchReplay.checked : Intents.Batch.judge BatchReplay.sample = Intents.Batch.Verdict.accepted

BatchReplay.result : Intents.Batch.Settlement BatchReplay.sample
```

**Assumptions and limits · 前提与边界**

This policy bars payments and refunds to any registered pool on the same chain. Trust complete finalized histories, exact transfers, balances and receipt pairing. No signature or reorg proof.<br>
本地策略禁止向同链任何登记池付款或退款，异链同地址可用。信任完整且已终局的历史、足额转账、余额和收据配对。未覆盖签名和链重组。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/check_batch.py examples/batch/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/check_batch.py examples/batch/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `foreignDelivery`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/check_batch.py examples/batch/reused.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/check_batch.py examples/batch/reused.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-agent-payments

[`d0be7ae86`](https://github.com/shencebebetterme/lean-agent-payments/tree/d0be7ae8690969621a36015470974f78eb755cb9) · [中文](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/README.zh-CN.md) · Existing · 已有 · 22 modules · 934 declarations

**Featured replay · 首页案例** `settlement-retry` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-duplicate.json) · [Scope](evidence/PREMISES.md#settlement-retry) · [前提](evidence/PREMISES.zh-CN.md#settlement-retry)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-agent-payments --https
python3 factory.py --root ../one-checkout \
  certify lean-agent-payments --profile settlement-retry
```

**Library scope · 项目用途**

Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit.<br>
重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。

**Library demo · 库内演示**

[`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/Recovery.lean#L178) · [`examples/durable.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/durable.json)

```sh
lake exe payments examples/durable.json
```

Exit 0 · 退出码 0 · `"acked"`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout-invalid.sdk.json) · The supplied permit points to another transaction.<br>给定许可指向了另一笔交易。

```sh
python3 scripts/verify_checkout.py examples/checkout.json examples/checkout-invalid.sdk.json examples/proofs/checkout.lean
```

Expected exit 1 · 预期退出码 1 · `observation mismatch`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

AP2 and x402 checkout decisions, reservations and permissions in a supplied SDK transcript. Trusts the recorded external results and host state. Network settlement is outside scope.<br>
给定 SDK 记录下 AP2 与 x402 结算决策、额度预留与许可。信任外部结果及主机状态，未证明网络清算。

[`Payments.Checkout.report_safe`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/CheckoutEvidence.lean#L196) · 6 certificate declarations · 证书定理声明

[`examples/checkout.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.json) · [`examples/checkout.sdk.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.sdk.json)

```sh
out=$(mktemp -d) &&
python3 scripts/verify_checkout.py --write examples/checkout.json examples/checkout.sdk.json "$out"/Proof.lean &&
python3 scripts/verify_checkout.py examples/checkout.json examples/checkout.sdk.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Claim an extra permission in the report.<br>把报告中的许可数加一。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Payments.Checkout.report_safe : ∀ (p : Payments.AP2.Policy) (prior : Payments.AP2.Usage) (xs : List Payments.Checkout.Submission),
  Payments.AP2.Within p prior → Payments.Checkout.SafeReport p prior xs (Payments.Checkout.report p prior xs)

ConcreteCheckout.agrees : Payments.Checkout.report ConcreteCheckout.limits ConcreteCheckout.prior ConcreteCheckout.submissions =
  ConcreteCheckout.observed

ConcreteCheckout.accounted : Payments.Checkout.SafeReport ConcreteCheckout.limits ConcreteCheckout.prior ConcreteCheckout.submissions
  ConcreteCheckout.observed
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { ConcreteCheckout.observed with permits := ConcreteCheckout.observed.permits + 1 }
```

</details>

<details><summary>settlement-retry · Payments.Settlement.sound</summary>

Check both SQLite journals after each process exit. A retry after a split commit records 103 cents against 74 reserved and a 100-cent cap. These are local test balances.<br>
逐次退出后核对两份 SQLite 账本。拆分提交后重试，74 美分的预留实际记账 103 美分，超过 100 美分上限。仅用本地测试余额。

[`Payments.Settlement.sound`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/SettlementSafety.lean#L320) · [Audit · 核验](evidence/profiles.json)

[`examples/settlement-retry.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-retry.json) · [`examples/settlement-pending.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-pending.json) · [`examples/settlement-duplicate.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-duplicate.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_settlement.py examples/settlement-retry.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_settlement.py examples/settlement-retry.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Append a second debit for the same job at cut 6, preserving the final snapshot.<br>在第 6 号断点为同一订单再扣一次，保留末次快照。

```lean
Payments.Settlement.sound : ∀ {p : Payments.AP2.Policy} {u : Payments.AP2.Usage} {requests : List Payments.Checkout.Submission}
  {frames : List Payments.Settlement.Frame},
  Payments.Settlement.accepts p u requests frames = true → Payments.Settlement.SafeTrace p u requests frames

SettlementReplay.checked : Payments.Settlement.accepts SettlementReplay.limits SettlementReplay.prior SettlementReplay.requests
    SettlementReplay.sample =
  true

SettlementReplay.insured : Payments.Settlement.SafeTrace SettlementReplay.limits SettlementReplay.prior SettlementReplay.requests
  SettlementReplay.sample
```

**Assumptions and limits · 前提与边界**

One principal and policy. Trust the complete serial record, process exit labels, quotes and external payment decision. Hidden writes and real settlement are outside the proof.<br>
限单主体和单策略。信任完整串行记录、退出标签、报价和外部付款判定。未覆盖不可见写入和真实结算。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_settlement.py examples/settlement-pending.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_settlement.py examples/settlement-pending.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `duplicate_charge`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify_settlement.py examples/settlement-duplicate.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify_settlement.py examples/settlement-duplicate.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-erc-vaults

[`7e46af4df`](https://github.com/shencebebetterme/lean-erc-vaults/tree/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432) · [中文](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/README.zh-CN.md) · Extended · 扩展 · 36 modules · 1,580 declarations

**Featured replay · 首页案例** `custody` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody-double-refund.evm.json) · [Scope](evidence/PREMISES.md#custody) · [前提](evidence/PREMISES.zh-CN.md#custody)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-erc-vaults --https
python3 factory.py --root ../one-checkout \
  certify lean-erc-vaults --profile custody
```

**Library scope · 项目用途**

Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark.<br>
重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。

**Library demo · 库内演示**

[`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Ledger.lean#L227) · [`examples/accrual.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.evm.json)

```sh
.lake/build/bin/vault examples/accrual.evm.json
```

Exit 0 · 退出码 0 · `"checked":8`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual-invalid.json) · The reported accounting differs from the policy at step index 3.<br>下标为 3 的会计记录不符合计费策略。

```sh
.lake/build/bin/vault examples/accrual-invalid.json
```

Expected exit 1 · 预期退出码 1 · `"mismatch":3`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Per-step fees, conservation and treasury receipts for a fixed-share policy. Trusts the EVM capture and supplied time and loss. The policy is a fixture choice beyond ERC-4626.<br>
固定份额策略下的逐步计费、守恒和金库收款。信任 EVM 记录、时间与损失输入。费率策略由样例选定，ERC-4626 没有规定这些费率。

[`Vault.Accrual.Abi.treasury_balance`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Abi.lean#L96) · 9 certificate declarations · 证书定理声明

[`examples/accrual.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.json) · [`examples/accrual.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.evm.json)

```sh
out=$(mktemp -d) &&
python3 scripts/verify_accrual.py --write examples/accrual.json examples/accrual.evm.json "$out"/Proof.lean &&
python3 scripts/verify_accrual.py examples/accrual.json examples/accrual.evm.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Remove the first settlement's logs.<br>去掉首笔结算的日志。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Vault.Accrual.Abi.treasury_balance : ∀ (r : Vault.Accrual.Rates) (time capital : Nat) (ts : List Vault.Accrual.Tick),
  (List.map Vault.Accrual.Abi.receipts (Vault.Accrual.Abi.calls r (Vault.Accrual.start time capital) ts)).sum =
    Vault.Accrual.Abi.finalTreasury (Vault.Accrual.readings r time capital ts)

ConcreteVault.Accrual.recorded : Vault.Accrual.Abi.deposit ConcreteVault.Accrual.capital = ConcreteVault.Accrual.deposit ∧
  Vault.Accrual.Abi.calls ConcreteVault.Accrual.rates ConcreteVault.Accrual.initial ConcreteVault.Accrual.ticks =
    ConcreteVault.Accrual.observedCalls

ConcreteVault.Accrual.reconciled : (List.map Vault.Accrual.Abi.receipts ConcreteVault.Accrual.observedCalls).sum =
  Vault.Accrual.Abi.finalTreasury ConcreteVault.Accrual.observed
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := ConcreteVault.Accrual.observedCalls.modify 0 (fun c => { c with logs := [] })
```

</details>

<details><summary>custody · Vault.Custody.every_prefix</summary>

Reconcile all 22 prefixes of a Centrifuge deposit and cancellation with token transfers. A test escrow duplicates a refund while the token supply still balances.<br>
在 Centrifuge 存入和取消流程的 22 个前缀上逐一对账。测试托管合约重复退款时，代币总量仍守恒。

[`Vault.Custody.every_prefix`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/History.lean#L120) · [Audit · 核验](evidence/profiles.json)

[`examples/custody.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody.evm.json) · [`examples/custody-late-fill.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody-late-fill.evm.json) · [`examples/custody-double-refund.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody-double-refund.evm.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_custody.py examples/custody.evm.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_custody.py examples/custody.evm.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Pay the first 20-asset refund twice, preserving token supply.<br>首笔 20 单位的退款重复转账，代币总量仍守恒。

```lean
Vault.Custody.every_prefix : ∀ {r : Vault.Custody.Record},
  Vault.Custody.check r = true → ∀ (n : Nat), Vault.Custody.Balanced (Vault.Custody.journal r n)

ConcreteVault.Custody.checked : Vault.Custody.check ConcreteVault.Custody.sample = true

ConcreteVault.Custody.result : ∀ (n : Nat), Vault.Custody.Balanced (Vault.Custody.journal ConcreteVault.Custody.sample n)
```

**Assumptions and limits · 前提与边界**

Assume authenticated callbacks for one depositor, request ID zero and two shares per asset. These are local policies. Contract bytecode and variable rates are outside the proof.<br>
假定回调已授权，限单存入者、请求号零和每资产两份额。这些是本地策略。未证明合约字节码或浮动费率。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify_custody.py examples/custody-late-fill.evm.json --write "$out"/Proof.lean &&
python3 -S scripts/verify_custody.py examples/custody-late-fill.evm.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `refund transfer mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify_custody.py examples/custody-double-refund.evm.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify_custody.py examples/custody-double-refund.evm.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-eth-requests

[`55da28318`](https://github.com/shencebebetterme/lean-eth-requests/tree/55da2831869fc86c88d838c9ef527ea38a32caf7) · [中文](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/README.zh-CN.md) · Existing · 已有 · 17 modules · 642 declarations

**Featured replay · 首页案例** `request-fork` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork-stale.json) · [Scope](evidence/PREMISES.md#request-fork) · [前提](evidence/PREMISES.zh-CN.md#request-fork)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-eth-requests --https
python3 factory.py --root ../one-checkout \
  certify lean-eth-requests --profile request-fork
```

**Library scope · 项目用途**

Reconstruct Electra payloads from a local EVM capture and reject empty typed Prague requests.<br>
从本地 EVM 采集记录还原 Electra 载荷，并拒绝只有类型字节的 Prague 请求。

**Library demo · 库内演示**

[`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33) · [`examples/evm-electra.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-electra.json)

```sh
.lake/build/bin/requests --strict examples/evm-electra.json
```

Exit 0 · 退出码 0 · `"valid":true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/tag-only.json) · A type tag has no payload.<br>请求只剩类型字节，没有载荷。

```sh
.lake/build/bin/requests --strict examples/tag-only.json
```

Expected exit 1 · 预期退出码 1 · `EmptyExecutionRequest`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Electra order, uniqueness and byte reconstruction. Encoding, production and fee queues have separate observations. Assume complete logs, trusted callers, empty initial queues, one system call per block and excess up to 2,048. Block validity is external.<br>
Electra 顺序、唯一性与字节还原。编码、生产和费用队列有独立实测记录。假定日志完整、调用者可信、起始队列为空、每块一次系统调用且超额量不超过 2,048。未证明区块有效性。

[`Prague.Electra.payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33) · 3 certificate declarations · 证书定理声明

[`examples/evm-electra.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-electra.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/requests --certificate "$out"/Proof.lean examples/evm-electra.json &&
python3 scripts/verify.py examples/evm-electra.json "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Truncate the first payload by one byte.<br>首个载荷截短一字节。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Prague.Electra.payload_sound : ∀ {xs : List Prague.Entry}, Prague.Electra.diagnose xs = none → Prague.Electra.PayloadEvidence xs

accepted : Prague.Electra.diagnose groups = none

certified : Prague.Electra.PayloadEvidence groups
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := groups.modify 0 List.dropLast
```

</details>

<details><summary>encode · Prague.Electra.Production.encode_sound</summary>

Derive canonical Electra bytes from typed deposit, withdrawal and consolidation requests.<br>
由类型化存款、提款和合并请求核验 Electra 编码。

[`Prague.Electra.Production.encode_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L17) · [Audit · 核验](evidence/profiles.json)

[`examples/evm-encode.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.json) · [`examples/evm-encode.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.observed.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/requests --certificate "$out"/Proof.lean examples/evm-encode.json --observed examples/evm-encode.observed.json &&
python3 scripts/verify.py examples/evm-encode.json "$out"/Proof.lean --observed examples/evm-encode.observed.json
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Shorten the first encoded request.<br>截短第一组编码请求。

```lean
Prague.Electra.Production.encode_sound : ∀ {p : Prague.Electra.Payload} {observed : List Prague.Entry},
  Prague.Electra.Production.encode p = some observed → Prague.Electra.Production.Encoded p observed

accepted : Prague.Electra.Production.encode subject = some observed

certified : Prague.Electra.Production.Encoded subject observed
```

</details>

<details><summary>produce · Prague.Electra.Production.produce_sound</summary>

Check request production from deposit logs, system returns and queue tails.<br>
核验存款日志、系统返回和队列尾部对应的请求生产结果。

[`Prague.Electra.Production.produce_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L93) · [Audit · 核验](evidence/profiles.json)

[`examples/evm-produce.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.json) · [`examples/evm-produce.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.observed.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/requests --certificate "$out"/Proof.lean examples/evm-produce.json --observed examples/evm-produce.observed.json &&
python3 scripts/verify.py examples/evm-produce.json "$out"/Proof.lean --observed examples/evm-produce.observed.json
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Discard the pending consolidation.<br>丢弃等待中的合并请求。

```lean
Prague.Electra.Production.produce_sound : ∀ {i : Prague.Electra.Production.Batch} {o : Prague.Electra.Production.Output},
  Prague.Electra.Production.produce i = some o → Prague.Electra.Production.Produced i o

accepted : Prague.Electra.Production.produce subject = some observed

certified : Prague.Electra.Production.Produced subject observed
```

</details>

<details><summary>queues · Prague.Electra.Production.queues_sound</summary>

Block-by-block admission, fee, excess and FIFO order with empty initial queues.<br>
从空队列出发逐块核对准入、费用、超额与先进先出顺序。

[`Prague.Electra.Production.queues_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L297) · [Audit · 核验](evidence/profiles.json)

[`examples/evm-queues.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.json) · [`examples/evm-queues.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.observed.json)

```sh
out=$(mktemp -d) &&
.lake/build/bin/requests --certificate "$out"/Proof.lean examples/evm-queues.json --observed examples/evm-queues.observed.json &&
python3 scripts/verify.py examples/evm-queues.json "$out"/Proof.lean --observed examples/evm-queues.observed.json
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Add one to the first withdrawal excess.<br>将首块的提款超额值加一。

```lean
Prague.Electra.Production.queues_sound : ∀ {i : Prague.Electra.Production.History} {r : Prague.Electra.Production.Report},
  Prague.Electra.Production.queues i = some r → Prague.Electra.Production.Certified i r

accepted : Prague.Electra.Production.queues subject = some observed

certified : Prague.Electra.Production.Certified subject observed
```

</details>

<details><summary>request-fork · Prague.Electra.Fork.sound</summary>

Revert and replay a Prague queue in EthereumJS. Reusing a cached source for slot 3 cites orphan block 20 instead of 30, even with identical EVM log, return and live storage bytes.<br>
在 EthereumJS 回退并重放 Prague 队列。复用槽位 3 的来源缓存，把区块 30 误记为废弃区块 20，全部 EVM 日志、返回值和存活队列字节仍相同。

[`Prague.Electra.Fork.sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L357) · [Audit · 核验](evidence/profiles.json)

[`examples/fork.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork.json) · [`examples/fork-withdrawal.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork-withdrawal.json) · [`examples/fork-stale.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork-stale.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/fork.py examples/fork.json --write "$out"/Proof.lean &&
python3 -S scripts/fork.py examples/fork.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Swap the admission ordinals of two byte-identical requests, preserving slots.<br>交换两笔字节相同的请求在块内的准入序号，保留槽位。

```lean
Prague.Electra.Fork.sound : ∀ {t : Prague.Electra.Fork.Trace}, Prague.Electra.Fork.scan t = none → Prague.Electra.Fork.Recovered t

ForkReplay.checked : Prague.Electra.Fork.scan ForkReplay.sample = none

ForkReplay.result : Prague.Electra.Fork.Recovered ForkReplay.sample
```

**Assumptions and limits · 前提与边界**

Assume authentic branch IDs, complete ordered admissions and one final system call per block. The injected cache fault concerns the test indexer. Fork choice and gas are external.<br>
假定分支身份可信、入队记录完整有序、每块末尾一次系统调用。缓存故障由测试索引器注入。未证明分叉选择或 gas。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/fork.py examples/fork-withdrawal.json --write "$out"/Proof.lean &&
python3 -S scripts/fork.py examples/fork-withdrawal.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `returnSource`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/fork.py examples/fork-stale.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/fork.py examples/fork-stale.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-stablecoin-ledger

[`1074b1eae`](https://github.com/shencebebetterme/lean-stablecoin-ledger/tree/1074b1eae2fa5b598a7611bdb405cebb888cf927) · [中文](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.zh-CN.md) · New · 新建 · 5 modules · 311 declarations

**Featured replay · 首页案例** `stablecoin-ledger` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/bad.json) · [Scope](evidence/PREMISES.md#stablecoin-ledger) · [前提](evidence/PREMISES.zh-CN.md#stablecoin-ledger)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-stablecoin-ledger --https
python3 factory.py --root ../one-checkout \
  certify lean-stablecoin-ledger --profile stablecoin-ledger
```

**Library scope · 项目用途**

Reconcile ERC-20 receipts with merchant accounts across a fork, retries and a refund.<br>
在分叉、重试和退款过程中，核对 ERC-20 收据和商户账户。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/bad.json) · Matching deposits by amount alone credits the wrong order while preserving the total.<br>仅按金额匹配两笔等额收款，总额正确却入错了订单。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

A local test token and SQLite journal. The supplied canonical history, account registry and recordings are trusted. This check does not establish chain finality or bank settlement.<br>
本地测试代币与 SQLite 分录。信任给定规范链、账户登记与采集结果，未证明链的最终性或银行结算。

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163) · 7 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Increase the first posted balance by one base unit.<br>首个已入账余额增加一个最小单位。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
StablecoinLedger.sound : ∀ {t : StablecoinLedger.Trace}, StablecoinLedger.check t = true → StablecoinLedger.Valid t

Replay.checked : StablecoinLedger.check Replay.sample = true

Replay.result : StablecoinLedger.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with frames := Replay.sample.frames.modify 0 (fun f => { f with posted := f.posted.modify 0 (· + 1) }) }
```

</details>

<details><summary>stablecoin-ledger · StablecoinLedger.sound</summary>

Reconcile ERC-20 receipts with merchant accounts across a fork, retries and a refund. Matching deposits by amount alone credits the wrong order while preserving the total.<br>
在分叉、重试和退款过程中，核对 ERC-20 收据和商户账户。仅按金额匹配两笔等额收款，总额正确却入错了订单。

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Increase the first posted balance by one base unit.<br>首个已入账余额增加一个最小单位。

```lean
StablecoinLedger.sound : ∀ {t : StablecoinLedger.Trace}, StablecoinLedger.check t = true → StablecoinLedger.Valid t

Replay.checked : StablecoinLedger.check Replay.sample = true

Replay.result : StablecoinLedger.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

A local test token and SQLite journal. The supplied canonical history, account registry and recordings are trusted. This check does not establish chain finality or bank settlement.<br>
本地测试代币与 SQLite 分录。信任给定规范链、账户登记与采集结果，未证明链的最终性或银行结算。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-cctp

[`9fd4e85d3`](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637) · [中文](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.zh-CN.md) · New · 新建 · 10 modules · 510 declarations

**Featured replay · 首页案例** `cctp` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/bad.json) · [Scope](evidence/PREMISES.md#cctp) · [前提](evidence/PREMISES.zh-CN.md#cctp)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-cctp --https
python3 factory.py --root ../one-checkout \
  certify lean-cctp --profile cctp
```

**Library scope · 项目用途**

Follow CCTP v2 messages from a source burn to the destination mint and net posting.<br>
从源端销毁跟踪 CCTP v2 消息，核对目标端铸造和净额入账。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/bad.json) · Two equal net amounts leave the total unchanged when the wrong message is used for an order.<br>两笔净额相同，订单引用错了消息，总额仍然吻合。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Local EVM contracts with test assets. Trust the chosen domains, event extraction and attestation. This replay does not establish consensus or authenticate public transactions.<br>
限本地 EVM 合约和测试资产。信任域配置、事件采集与外部证明，未核验链共识或认证公共交易。

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145) · 5 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Add one base unit to the first net posting.<br>首笔入账净额增加一个最小单位。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
CCTP.sound : ∀ {t : CCTP.Trace}, CCTP.check t = true → CCTP.Valid t

Replay.checked : CCTP.check Replay.sample = true

Replay.result : CCTP.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with journal := Replay.sample.journal.modify 0 (fun p => { p with net := p.net + 1 }) }
```

</details>

<details><summary>cctp · CCTP.sound</summary>

Follow CCTP v2 messages from a source burn to the destination mint and net posting. Two equal net amounts leave the total unchanged when the wrong message is used for an order.<br>
从源端销毁跟踪 CCTP v2 消息，核对目标端铸造和净额入账。两笔净额相同，订单引用错了消息，总额仍然吻合。

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Add one base unit to the first net posting.<br>首笔入账净额增加一个最小单位。

```lean
CCTP.sound : ∀ {t : CCTP.Trace}, CCTP.check t = true → CCTP.Valid t

Replay.checked : CCTP.check Replay.sample = true

Replay.result : CCTP.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Local EVM contracts with test assets. Trust the chosen domains, event extraction and attestation. This replay does not establish consensus or authenticate public transactions.<br>
限本地 EVM 合约和测试资产。信任域配置、事件采集与外部证明，未核验链共识或认证公共交易。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-async-nav

[`b9234b55d`](https://github.com/shencebebetterme/lean-async-nav/tree/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba) · [中文](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.zh-CN.md) · New · 新建 · 4 modules · 227 declarations

**Featured replay · 首页案例** `async-nav` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/bad.json) · [Scope](evidence/PREMISES.md#async-nav) · [前提](evidence/PREMISES.zh-CN.md#async-nav)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-async-nav --https
python3 factory.py --root ../one-checkout \
  certify lean-async-nav --profile async-nav
```

**Library scope · 项目用途**

Reconcile subscription and redemption requests with Lagoon settlement epochs and vault cash flows.<br>
对照 Lagoon 结算轮次及金库资产流，核验申购与赎回请求。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/bad.json) · Looking up the latest valuation at claim time misattributes four requests even though the recipients, amounts and balances all agree.<br>领取时关联最新净值，四笔请求被归到错误轮次，收款人、金额和余额却都相同。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Local EVM and test tokens. Trust supplied asset valuations, contract identities and recorded movements. This experiment does not price the underlying portfolio or establish solvency.<br>
本地 EVM 与测试代币。信任给定资产估值、合约身份与转移记录。未对底层资产组合定价或证明偿付能力。

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · 5 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Set the valuation cutoff to zero.<br>将估值截止点改成零。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
AsyncNAV.sound : ∀ {t : AsyncNAV.Trace}, AsyncNAV.check t = true → AsyncNAV.Valid t

Replay.checked : AsyncNAV.check Replay.sample = true

Replay.result : AsyncNAV.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with cutoff := 0 }
```

</details>

<details><summary>async-nav · AsyncNAV.sound</summary>

Reconcile subscription and redemption requests with Lagoon settlement epochs and vault cash flows. Looking up the latest valuation at claim time misattributes four requests even though the recipients, amounts and balances all agree.<br>
对照 Lagoon 结算轮次及金库资产流，核验申购与赎回请求。领取时关联最新净值，四笔请求被归到错误轮次，收款人、金额和余额却都相同。

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Set the valuation cutoff to zero.<br>将估值截止点改成零。

```lean
AsyncNAV.sound : ∀ {t : AsyncNAV.Trace}, AsyncNAV.check t = true → AsyncNAV.Valid t

Replay.checked : AsyncNAV.check Replay.sample = true

Replay.result : AsyncNAV.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Local EVM and test tokens. Trust supplied asset valuations, contract identities and recorded movements. This experiment does not price the underlying portfolio or establish solvency.<br>
本地 EVM 与测试代币。信任给定资产估值、合约身份与转移记录。未对底层资产组合定价或证明偿付能力。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-paid-inference

[`b0f368004`](https://github.com/shencebebetterme/lean-paid-inference/tree/b0f3680049bac3fb5923e46874380de56a51efb1) · [中文](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.zh-CN.md) · New · 新建 · 5 modules · 141 declarations

**Featured replay · 首页案例** `paid-inference` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/bad.json) · [Scope](evidence/PREMISES.md#paid-inference) · [前提](evidence/PREMISES.zh-CN.md#paid-inference)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-paid-inference --https
python3 factory.py --root ../one-checkout \
  certify lean-paid-inference --profile paid-inference
```

**Library scope · 项目用途**

Reconcile x402 authorizations and settlements with ONNX executions and streamed responses.<br>
核对 x402 授权、结算、ONNX 执行及流式结果交付。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/bad.json) · A client retries two paid jobs after disconnecting. Both charges are correct, but the recovered streams return the results of the opposite jobs.<br>断线后同一客户重试两个任务，收费正确，恢复的流却把两份任务结果对调了。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Local HTTP, EVM test tokens and a CPU inference model. Trust authorization verification, event collection and job identity. No real funds or independent proof of model accuracy.<br>
本地 HTTP、EVM 测试代币和 CPU 推理模型。信任授权校验、事件采集与任务标识。未使用真实资金，未验证模型准确率。

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · 5 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Add one base unit to the recorded revenue.<br>将实收总额增加一个最小单位。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
PaidInference.sound : ∀ {t : PaidInference.Trace}, PaidInference.check t = true → PaidInference.Valid t

Replay.checked : PaidInference.check Replay.sample = true

Replay.result : PaidInference.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with collected := Replay.sample.collected + 1 }
```

</details>

<details><summary>paid-inference · PaidInference.sound</summary>

Reconcile x402 authorizations and settlements with ONNX executions and streamed responses. A client retries two paid jobs after disconnecting. Both charges are correct, but the recovered streams return the results of the opposite jobs.<br>
核对 x402 授权、结算、ONNX 执行及流式结果交付。断线后同一客户重试两个任务，收费正确，恢复的流却把两份任务结果对调了。

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Add one base unit to the recorded revenue.<br>将实收总额增加一个最小单位。

```lean
PaidInference.sound : ∀ {t : PaidInference.Trace}, PaidInference.check t = true → PaidInference.Valid t

Replay.checked : PaidInference.check Replay.sample = true

Replay.result : PaidInference.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Local HTTP, EVM test tokens and a CPU inference model. Trust authorization verification, event collection and job identity. No real funds or independent proof of model accuracy.<br>
本地 HTTP、EVM 测试代币和 CPU 推理模型。信任授权校验、事件采集与任务标识。未使用真实资金，未验证模型准确率。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

## Storage, billing & industrial data · 存储、计费与工业数据

### lean-iceberg

[`aae04b610`](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) · [中文](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.zh-CN.md) · New · 新建 · 4 modules · 331 declarations

**Featured replay · 首页案例** `iceberg` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/bad.json) · [Scope](evidence/PREMISES.md#iceberg) · [前提](evidence/PREMISES.zh-CN.md#iceberg)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-iceberg --https
python3 factory.py --root ../one-checkout \
  certify lean-iceberg --profile iceberg
```

**Library scope · 项目用途**

Check Iceberg v2 position deletes against source Parquet file identities and positions.<br>
从 Parquet 文件和原始行号核对 Iceberg v2 的位置删除。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/bad.json) · Pushing a filter into PyIceberg 0.10.0 changes the first two positions from 3, 4 to 2, 3. Both pages contain the values 8, 8.<br>PyIceberg 0.10.0 下推过滤条件后，前两个位置从 3、4 变为 2、3。两页的值都是 8、8。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

One snapshot and a fixed predicate. Trust the manifest and Parquet readers, including the original row positions. Equality deletes and concurrent commits are outside the proof.<br>
限指定快照与谓词，信任清单和 Parquet 解码所得的原始行号。未覆盖等值删除和并发提交。

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203) · 6 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Discard the returned page.<br>清空已返回的页面。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
Iceberg.sound : ∀ {t : Iceberg.Trace}, Iceberg.check t = true → Iceberg.Valid t

Replay.checked : Iceberg.check Replay.sample = true

Replay.result : Iceberg.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with page := [] }
```

</details>

<details><summary>iceberg · Iceberg.sound</summary>

Check Iceberg v2 position deletes against source Parquet file identities and positions. Pushing a filter into PyIceberg 0.10.0 changes the first two positions from 3, 4 to 2, 3. Both pages contain the values 8, 8.<br>
从 Parquet 文件和原始行号核对 Iceberg v2 的位置删除。PyIceberg 0.10.0 下推过滤条件后，前两个位置从 3、4 变为 2、3。两页的值都是 8、8。

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Discard the returned page.<br>清空已返回的页面。

```lean
Iceberg.sound : ∀ {t : Iceberg.Trace}, Iceberg.check t = true → Iceberg.Valid t

Replay.checked : Iceberg.check Replay.sample = true

Replay.result : Iceberg.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

One snapshot and a fixed predicate. Trust the manifest and Parquet readers, including the original row positions. Equality deletes and concurrent commits are outside the proof.<br>
限指定快照与谓词，信任清单和 Parquet 解码所得的原始行号。未覆盖等值删除和并发提交。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-ai-metering

[`dff0571be`](https://github.com/shencebebetterme/lean-ai-metering/tree/dff0571be71dc0d352cfb8c7a926c517c71f2615) · [中文](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.zh-CN.md) · New · 新建 · 2 modules · 116 declarations

**Featured replay · 首页案例** `ai-metering` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/bad.json) · [Scope](evidence/PREMISES.md#ai-metering) · [前提](evidence/PREMISES.zh-CN.md#ai-metering)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-ai-metering --https
python3 factory.py --root ../one-checkout \
  certify lean-ai-metering --profile ai-metering
```

**Library scope · 项目用途**

Match streaming attempts and usage to customer charges after an interrupted response.<br>
流式响应中断后，把各次尝试和用量与客户账单逐项对应。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/bad.json) · An incorrect join preserves the invoice total but assigns charges to the wrong tenant.<br>关联键用错，账单总额未变，费用却分给了错误的租户。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Local streaming responses and a fixed tariff. Trust provider usage and the request registry. Absent observations cannot establish a zero cost. No live customer billing.<br>
本地流式请求与固定费率。信任服务商用量和请求登记，缺失用量不能推出零成本。未触及真实客户账单。

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · 7 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Drop the customer ledger.<br>清空客户账本。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
AIMetering.sound : ∀ {t : AIMetering.Trace}, AIMetering.check t = true → AIMetering.Valid t

Replay.checked : AIMetering.check Replay.sample = true

Replay.result : AIMetering.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with ledger := [] }
```

</details>

<details><summary>ai-metering · AIMetering.sound</summary>

Match streaming attempts and usage to customer charges after an interrupted response. An incorrect join preserves the invoice total but assigns charges to the wrong tenant.<br>
流式响应中断后，把各次尝试和用量与客户账单逐项对应。关联键用错，账单总额未变，费用却分给了错误的租户。

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Drop the customer ledger.<br>清空客户账本。

```lean
AIMetering.sound : ∀ {t : AIMetering.Trace}, AIMetering.check t = true → AIMetering.Valid t

Replay.checked : AIMetering.check Replay.sample = true

Replay.result : AIMetering.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Local streaming responses and a fixed tariff. Trust provider usage and the request registry. Absent observations cannot establish a zero cost. No live customer billing.<br>
本地流式请求与固定费率。信任服务商用量和请求登记，缺失用量不能推出零成本。未触及真实客户账单。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-cdc

[`8538ff70c`](https://github.com/shencebebetterme/lean-cdc/tree/8538ff70c57351a2916b2fbd23fd24515c1a7219) · [中文](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.zh-CN.md) · New · 新建 · 1 modules · 144 declarations

**Featured replay · 首页案例** `cdc` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/bad.json) · [Scope](evidence/PREMISES.md#cdc) · [前提](evidence/PREMISES.zh-CN.md#cdc)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-cdc --https
python3 factory.py --root ../one-checkout \
  certify lean-cdc --profile cdc
```

**Library scope · 项目用途**

Reconcile PostgreSQL logical replication with the transformed inventory after each delivery.<br>
逐次对照 PostgreSQL 逻辑复制与转换后的库存。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/bad.json) · Replaying an old commit changes two tenants' stocks from 30 and 70 to 50 and 50. The total stays 105 and the final tables agree.<br>重复应用旧提交，两个租户的库存从 30、70 变成 50、50，总量仍是 105，最终表也相同。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

One pgoutput stream with the supplied transaction boundaries, key transform, materialized cuts and writes. Trust decoding and completeness. No guarantee about arbitrary SQL or failover.<br>
限一条 pgoutput 流及给定事务边界、键映射、落表截面和写入记录。信任解码与记录完整性，未覆盖任意 SQL 或主备切换。

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · 7 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Remove the replication sessions.<br>清空复制会话。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
CDC.sound : ∀ {t : CDC.Trace}, CDC.check t = true → CDC.Valid t

Replay.checked : CDC.check Replay.sample = true

Replay.result : CDC.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with sessions := [] }
```

</details>

<details><summary>cdc · CDC.sound</summary>

Reconcile PostgreSQL logical replication with the transformed inventory after each delivery. Replaying an old commit changes two tenants' stocks from 30 and 70 to 50 and 50. The total stays 105 and the final tables agree.<br>
逐次对照 PostgreSQL 逻辑复制与转换后的库存。重复应用旧提交，两个租户的库存从 30、70 变成 50、50，总量仍是 105，最终表也相同。

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Remove the replication sessions.<br>清空复制会话。

```lean
CDC.sound : ∀ {t : CDC.Trace}, CDC.check t = true → CDC.Valid t

Replay.checked : CDC.check Replay.sample = true

Replay.result : CDC.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

One pgoutput stream with the supplied transaction boundaries, key transform, materialized cuts and writes. Trust decoding and completeness. No guarantee about arbitrary SQL or failover.<br>
限一条 pgoutput 流及给定事务边界、键映射、落表截面和写入记录。信任解码与记录完整性，未覆盖任意 SQL 或主备切换。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-fix

[`4db0b7189`](https://github.com/shencebebetterme/lean-fix/tree/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c) · [中文](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.zh-CN.md) · New · 新建 · 3 modules · 137 declarations

**Featured replay · 首页案例** `fix` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/bad.json) · [Scope](evidence/PREMISES.md#fix) · [前提](evidence/PREMISES.zh-CN.md#fix)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-fix --https
python3 factory.py --root ../one-checkout \
  certify lean-fix --profile fix
```

**Library scope · 项目用途**

Trace FIX execution corrections and resends from QuickFIX/J to a booking ledger.<br>
跟踪 QuickFIX/J 的 FIX 成交更正与重发，核对成交账本。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/bad.json) · A correction removes fill 7001 instead of 7002. Final quantity 10 and gross value 10,900 in hundredths still agree.<br>更正误撤成交 7001，保留了本应撤销的 7002。最终数量仍为 10，按百分之一计价的总额仍为 10,900。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Synthetic FIX sessions and a local SQLite book. Trust message parsing, session and callback observations. This profile does not model all order types or an exchange matching engine.<br>
合成 FIX 会话与本地 SQLite 账本。信任报文解析、会话与回调记录，未覆盖所有订单类型或交易所撮合引擎。

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · 7 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Discard all booking frames.<br>清空全部入账记录。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
FIX.sound : ∀ {t : FIX.Trace}, FIX.check t = true → FIX.Valid t

Replay.checked : FIX.check Replay.sample = true

Replay.result : FIX.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with frames := [] }
```

</details>

<details><summary>fix · FIX.sound</summary>

Trace FIX execution corrections and resends from QuickFIX/J to a booking ledger. A correction removes fill 7001 instead of 7002. Final quantity 10 and gross value 10,900 in hundredths still agree.<br>
跟踪 QuickFIX/J 的 FIX 成交更正与重发，核对成交账本。更正误撤成交 7001，保留了本应撤销的 7002。最终数量仍为 10，按百分之一计价的总额仍为 10,900。

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Discard all booking frames.<br>清空全部入账记录。

```lean
FIX.sound : ∀ {t : FIX.Trace}, FIX.check t = true → FIX.Valid t

Replay.checked : FIX.check Replay.sample = true

Replay.result : FIX.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Synthetic FIX sessions and a local SQLite book. Trust message parsing, session and callback observations. This profile does not model all order types or an exchange matching engine.<br>
合成 FIX 会话与本地 SQLite 账本。信任报文解析、会话与回调记录，未覆盖所有订单类型或交易所撮合引擎。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-rosbag

[`dbb6afc4e`](https://github.com/shencebebetterme/lean-rosbag/tree/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38) · [中文](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.zh-CN.md) · New · 新建 · 6 modules · 121 declarations

**Featured replay · 首页案例** `rosbag` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/bad.json) · [Scope](evidence/PREMISES.md#rosbag) · [前提](evidence/PREMISES.zh-CN.md#rosbag)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-rosbag --https
python3 factory.py --root ../one-checkout \
  certify lean-rosbag --profile rosbag
```

**Library scope · 项目用途**

Check calibration identity when replaying ROS 2 recordings from SQLite through MCAP.<br>
核对 ROS 2 记录从 SQLite 转入 MCAP 后各测量点使用的标定版本。

**Library demo · 库内演示**

[`sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [`examples/baseline.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/baseline.json)

```sh
python3 -S scripts/verify.py examples/baseline.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/bad.json) · Sorting ties by topic assigns point 6 to transform 1 instead of 5. All five world readings remain equal.<br>同时间戳按话题排序，测量点 6 错用了变换 1，应使用变换 5。五个世界坐标读数都相同。

```sh
python3 -S scripts/verify.py examples/bad.json
```

Expected exit 1 · 预期退出码 1 · `"accepted": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Synthetic point and transform messages under an explicit tie policy. Trust CDR decoding, topic identity and logging. Physical calibration and robot control are outside this replay.<br>
限给定同时间戳策略与合成测量点、变换消息。信任 CDR 解码、话题标识与采集。不涉及物理标定或机器人控制。

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · 13 certificate declarations · 证书定理声明

[`examples/baseline.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/baseline.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/baseline.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/baseline.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Change the first applied calibration ID.<br>修改首个读数所用的标定编号。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
ROSBag.sound : ∀ {t : ROSBag.Trace}, ROSBag.check t = true → ROSBag.Valid t

Replay.checked : ROSBag.check Replay.sample = true

Replay.result : ROSBag.Valid Replay.sample
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := { Replay.sample with readings := Replay.sample.readings.modify 0 fun r => { r with calibration := r.calibration + 1 } }
```

</details>

<details><summary>rosbag · ROSBag.sound</summary>

Check calibration identity when replaying ROS 2 recordings from SQLite through MCAP. Sorting ties by topic assigns point 6 to transform 1 instead of 5. All five world readings remain equal.<br>
核对 ROS 2 记录从 SQLite 转入 MCAP 后各测量点使用的标定版本。同时间戳按话题排序，测量点 6 错用了变换 1，应使用变换 5。五个世界坐标读数都相同。

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [Audit · 核验](evidence/profiles.json)

[`examples/good.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/good.json) · [`examples/alternate.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/alternate.json) · [`examples/bad.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/bad.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/good.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/good.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Change the first applied calibration ID.<br>修改首个读数所用的标定编号。

```lean
ROSBag.sound : ∀ {t : ROSBag.Trace}, ROSBag.check t = true → ROSBag.Valid t

Replay.checked : ROSBag.check Replay.sample = true

Replay.result : ROSBag.Valid Replay.sample
```

**Assumptions and limits · 前提与边界**

Synthetic point and transform messages under an explicit tie policy. Trust CDR decoding, topic identity and logging. Physical calibration and robot control are outside this replay.<br>
限给定同时间戳策略与合成测量点、变换消息。信任 CDR 解码、话题标识与采集。不涉及物理标定或机器人控制。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/verify.py examples/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/verify.py examples/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `"accepted": false`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/verify.py examples/bad.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/verify.py examples/bad.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

## Implementation correctness · 实现正确性

### lean-crypto-tactics

[`62fcb78a0`](https://github.com/shencebebetterme/lean-crypto-tactics/tree/62fcb78a0751371bc6312fa494864990cc8db1a9) · [中文](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/docs/zh.md) · Existing · 已有 · 13 modules · 309 declarations

**Featured replay · 首页案例** `pixels` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/swapped.json) · [Scope](evidence/PREMISES.md#pixels) · [前提](evidence/PREMISES.zh-CN.md#pixels)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-crypto-tactics --https
python3 factory.py --root ../one-checkout \
  certify lean-crypto-tactics --profile pixels
```

**Library scope · 项目用途**

Read Clang’s shuffle mask and prove that every value crosses to the other eight-byte half.<br>
读取 Clang 洗牌掩码，证明每个值都移到另一个八字节半区。

**Library demo · 库内演示**

[`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22) · [`examples/shuffle/halves.ll`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/shuffle/halves.ll)

```sh
python3 scripts/shuffle.py examples/shuffle/halves.ll
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/shuffle/duplicate.ll) · A duplicated source lane breaks output lane 8.<br>重复的源位置使输出下标 8 读错。

```sh
python3 scripts/shuffle.py examples/shuffle/duplicate.ll
```

Expected exit 1 · 预期退出码 1 · `"first": 8`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

The single supported Clang IR shuffle exchanges two eight-byte halves for all lane values. Trusts the narrow IR reader. Whole-program compiler behavior is outside scope.<br>
指定 Clang IR 洗牌指令对任意数据交换两个八字节半区。信任受限 IR 读取器，未证明整个编译器。

[`CryptoAutomation.Shuffle.check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22) · 3 certificate declarations · 证书定理声明

[`examples/shuffle/halves.ll`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/shuffle/halves.ll)

```sh
out=$(mktemp -d) &&
python3 scripts/shuffle.py examples/shuffle/halves.ll --write "$out"/Proof.lean &&
python3 scripts/shuffle.py examples/shuffle/halves.ll --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Read lane 9 twice in the shuffle.<br>洗牌时重复读取第 9 号通道。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
CryptoAutomation.Shuffle.check_iff : ∀ (m : List Nat),
  CryptoAutomation.Shuffle.check m = true ↔
    m.length = 16 ∧
      ∀ (α : Type) (x : Nat → α) (i : Nat),
        i < 16 → CryptoAutomation.Shuffle.reads m x i = some (x (CryptoAutomation.Shuffle.otherHalf i))

Recorded.verdict : CryptoAutomation.Shuffle.check Recorded.lanes = true

Recorded.exchange : ∀ (α : Type) (x : Nat → α) (i : Nat),
  i < 16 → CryptoAutomation.Shuffle.reads Recorded.lanes x i = some (x (CryptoAutomation.Shuffle.otherHalf i))
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := Recorded.lanes.modify 0 (fun _ => 9)
```

</details>

<details><summary>pixels · CryptoAutomation.Pixels.sound</summary>

Follow both Clang shuffle graphs for a 4×4 RGBA tile. Swapping two rows in both directions restores every image, yet 32 packed bytes and 32 independently decoded bytes differ in the recording.<br>
追踪 Clang 的两段 4×4 RGBA 重排程序。打包和解包同时互换中间两行，任意图像仍可往返还原，实测打包和独立解包却各错了 32 字节。

[`CryptoAutomation.Pixels.sound`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L192) · [Audit · 核验](evidence/profiles.json)

[`examples/pixels/top.json`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/top.json) · [`examples/pixels/bottom.json`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/bottom.json) · [`examples/pixels/swapped.json`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/swapped.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/pixels.py examples/pixels/top.json --write "$out"/Proof.lean &&
python3 -S scripts/pixels.py examples/pixels/top.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Require bottom-up rows while retaining the top-down program and all CPU outputs.<br>保留正序程序和全部 CPU 输出，把行序要求改为自底向上。

```lean
CryptoAutomation.Pixels.sound : ∀ (s : CryptoAutomation.Pixels.Trace), CryptoAutomation.Pixels.check s = true → CryptoAutomation.Pixels.Correct s

PixelReplay.checked : CryptoAutomation.Pixels.check PixelReplay.sample = true

PixelReplay.result : CryptoAutomation.Pixels.Correct PixelReplay.sample
```

**Assumptions and limits · 前提与边界**

Up to 16 shuffles per function in a restricted LLVM subset. Assume valid, aligned and disjoint output buffers. Compiler and machine code correctness are external.<br>
限指定的 LLVM 子集，每个函数最多 16 条重排。假定输出缓冲区有效、对齐且互不重叠。未证明编译器和机器码。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/pixels.py examples/pixels/bottom.json --write "$out"/Proof.lean &&
python3 -S scripts/pixels.py examples/pixels/bottom.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `pack_origin_mismatch`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/pixels.py examples/pixels/swapped.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/pixels.py examples/pixels/swapped.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-ml-dsa-codec

[`5ba819704`](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5ba819704375f8e404eeeda48ab3a66efc5f546d) · [中文](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/docs/zh.md) · Existing · 已有 · 20 modules · 646 declarations

**Featured replay · 首页案例** `public-transfer` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/lexical.json) · [Scope](evidence/PREMISES.md#public-transfer) · [前提](evidence/PREMISES.zh-CN.md#public-transfer)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-ml-dsa-codec --https
python3 factory.py --root ../one-checkout \
  certify lean-ml-dsa-codec --profile public-transfer
```

**Library scope · 项目用途**

Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte.<br>
证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。

**Library demo · 库内演示**

[`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146) · [`examples/signature44.txt`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/signature44.txt)

```sh
python3 scripts/signature.py examples/signature44.txt
```

Exit 0 · 退出码 0 · `"decoded": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/truncated.txt) · The public signature record is truncated.<br>公开签名记录被截短。

```sh
python3 scripts/signature.py examples/truncated.txt
```

Expected exit 1 · 预期退出码 1 · `"decoded": false`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Canonical decoding and re-encoding of public ML-DSA signature bytes. Trusts text extraction and fixture provenance. Signature verification is outside scope.<br>
公开 ML-DSA 签名字节的规范解码与重新编码。信任文本提取和样例来源，未验证签名有效性。

[`MlDsa.Rust.canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146) · 3 certificate declarations · 证书定理声明

[`examples/signature44.txt`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/signature44.txt)

```sh
out=$(mktemp -d) &&
python3 scripts/signature.py examples/signature44.txt --write "$out"/Proof.lean &&
python3 scripts/signature.py examples/signature44.txt --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Drop the final byte of a public serialized signature.<br>移除公开签名序列的最后一字节。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
MlDsa.Rust.canonical : ∀ (s : MlDsa.Level) {bs : MlDsa.Bytes} {f : MlDsa.Rust.Fields},
  MlDsa.Rust.decode s bs = some f → MlDsa.Rust.encode s f = bs

Recorded.verdict : (MlDsa.Rust.decode Recorded.level Recorded.wire).isSome = true

Recorded.result : ∃ fields,
  MlDsa.Rust.decode Recorded.level Recorded.wire = some fields ∧ MlDsa.Rust.encode Recorded.level fields = Recorded.wire
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := Recorded.wire.dropLast
```

</details>

<details><summary>public-transfer · MlDsa.Transfer.sound</summary>

Reassemble three public records from CSV fragments read through SQLite. Sorting offsets as text places 1024 before 512. All 10,356 bytes are counted, yet their order changes.<br>
用 SQLite 读取 CSV 分片并拼回三条公开记录。将偏移按文本排序会让 1024 排在 512 前面。两次都读到 10,356 个字节，拼接内容却不同。

[`MlDsa.Transfer.sound`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L279) · [Audit · 核验](evidence/profiles.json)

[`examples/transfer/ordered.json`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/ordered.json) · [`examples/transfer/alternate.json`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/alternate.json) · [`examples/transfer/lexical.json`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/lexical.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/transfer.py examples/transfer/ordered.json --write "$out"/Proof.lean &&
python3 -S scripts/transfer.py examples/transfer/ordered.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Increment the test ID on every fragment of row 0, preserving all bytes and offsets.<br>将第 0 行每个分片的用例号加一，保留所有字节和偏移。

```lean
MlDsa.Transfer.sound : ∀ {t : MlDsa.Transfer.Batch}, MlDsa.Transfer.inspect t = none → MlDsa.Transfer.Lossless t

TransferReplay.checked : MlDsa.Transfer.inspect TransferReplay.sample = none

TransferReplay.result : MlDsa.Transfer.Lossless TransferReplay.sample
```

**Assumptions and limits · 前提与边界**

Opaque public bytes. Trust the source rows, CSV extraction and text export. The proof covers assembly and offsets, leaving data authenticity and SQLite internals outside.<br>
仅处理公开字节。信任源记录、CSV 提取和文本导出。证明覆盖拼接和偏移，不认证数据或 SQLite 实现。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/transfer.py examples/transfer/alternate.json --write "$out"/Proof.lean &&
python3 -S scripts/transfer.py examples/transfer/alternate.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `badOffset`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/transfer.py examples/transfer/lexical.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/transfer.py examples/transfer/lexical.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>

### lean-ml-kem-ntt

[`738b058da`](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/738b058da222fd13c5f7d97b96f6639873cb8931) · [中文](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/docs/zh.md) · Existing · 已有 · 66 modules · 1,689 declarations

**Featured replay · 首页案例** `vectored` · [Rejected input · 反例](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/vectored/retry.json) · [Scope](evidence/PREMISES.md#vectored) · [前提](evidence/PREMISES.zh-CN.md#vectored)

```sh
python3 factory.py --root ../one-checkout \
  clone lean-ml-kem-ntt --https
python3 factory.py --root ../one-checkout \
  certify lean-ml-kem-ntt --profile vectored
```

**Library scope · 项目用途**

Compare recorded RustCrypto public bytes with two ML-KEM packing models.<br>
将 RustCrypto 实测公开字节与两个 ML-KEM 打包模型逐字节对照。

**Library demo · 库内演示**

[`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Object/PackingReplay.lean#L18) · [`examples/encoding2.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/encoding2.json)

```sh
python3 scripts/encoding.py examples/encoding2.json
```

Exit 0 · 退出码 0 · `"accepted": true`

[Counterexample · 反例](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/changed-tail.json) · Only the last suffix byte changed.<br>只有后缀的最后一个字节被改动。

```sh
python3 scripts/encoding.py examples/changed-tail.json
```

Expected exit 1 · 预期退出码 1 · `"first": 799`

**L5 scope · L5 适用范围** · [Source check · 来源核对](evidence/SOURCES.md)

Public serialization of two to four rows plus a 32-byte suffix under two packing models. Trusts the recorded rows and linked-code extraction. Coverage ends at the byte format.<br>
两个打包模型下 2 至 4 行与 32 字节后缀的公开序列化。信任所给行数据和链接代码提取，结论限于字节格式。

[`MlKem.Object.PackingReplay.both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Object/PackingReplay.lean#L18) · 10 certificate declarations · 证书定理声明

[`examples/encoding2.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/encoding2.json)

```sh
out=$(mktemp -d) &&
python3 scripts/encoding.py examples/encoding2.json --write "$out"/Proof.lean &&
python3 scripts/encoding.py examples/encoding2.json --verify "$out"/Proof.lean
```

Exit 0 · 退出码 0

**Kernel control · 内核反例** Drop the final byte of a public encoding.<br>移除公开编码的最后一字节。

<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>

```lean
MlKem.Object.PackingReplay.both_encoders : ∀ {k : Nat} (rows : Fin k → MlKem.Poly) (rho : Vector MlKem.PublicKey.Octet 32) (rest : MlKem.Object.Encoder.Region),
  2 ≤ k →
    k ≤ 4 →
      MlKem.Object.PackingReplay.observed MlKem.Object.Encoder.serialize rows rho rest =
          some (MlKem.Object.PackingReplay.expected rows rho) ∧
        MlKem.Object.PackingReplay.observed MlKem.Object.SsePack.serialize rows rho rest =
          some (MlKem.Object.PackingReplay.expected rows rho)

Recorded.encoded : MlKem.Object.PackingReplay.expected Recorded.rows Recorded.rho = Recorded.wire

Recorded.result : ∀ (rest : MlKem.Object.Encoder.Region),
  MlKem.Object.PackingReplay.observed MlKem.Object.Encoder.serialize Recorded.rows Recorded.rho rest =
      some Recorded.wire ∧
    MlKem.Object.PackingReplay.observed MlKem.Object.SsePack.serialize Recorded.rows Recorded.rho rest =
      some Recorded.wire
```

This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。

```lean
def changed := Recorded.wire.dropLast
```

</details>

<details><summary>vectored · MlKem.Vectored.sound</summary>

Reassemble public bytes after a short Linux pwritev and scattered preadv reads. A retry view starting one byte early preserves every count but changes 27 bytes from offset 743.<br>
用 Linux pwritev 短写后重试，再通过 preadv 分散读取，重组公开字节。重试时将缓冲区视图提前一字节，读写计数均相同，从偏移 743 开始有 27 个字节不同。

[`MlKem.Vectored.sound`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Vectored.lean#L211) · [Audit · 核验](evidence/profiles.json)

[`examples/vectored/body.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/vectored/body.json) · [`examples/vectored/header.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/vectored/header.json) · [`examples/vectored/retry.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/vectored/retry.json)

```sh
out=$(mktemp -d) &&
python3 -S scripts/vectored.py examples/vectored/body.json --write "$out"/Proof.lean &&
python3 -S scripts/vectored.py examples/vectored/body.json --verify "$out"/Proof.lean
```

Issue · 发证 0 · Verify · 核验 0

**Kernel control · 内核反例** Move the first read offset from 0 to 1, preserving all returned bytes.<br>首个读取偏移从 0 改为 1，保留全部返回字节。

```lean
MlKem.Vectored.sound : ∀ {t : MlKem.Vectored.Trace}, MlKem.Vectored.check t = true → MlKem.Vectored.Lossless t

VectoredReplay.checked : MlKem.Vectored.check VectoredReplay.sample = true

VectoredReplay.result : MlKem.Vectored.Lossless VectoredReplay.sample
```

**Assumptions and limits · 前提与边界**

Assume complete sequential file operations on the supplied public bytes. The proof checks positions and payload transport. It excludes OS internals and payload meaning.<br>
假定公开字节的顺序文件操作记录完整。证明核对位置与内容传输，不覆盖操作系统实现或载荷含义。

**Second observation · 第二份独立记录**

```sh
out=$(mktemp -d) &&
python3 -S scripts/vectored.py examples/vectored/header.json --write "$out"/Proof.lean &&
python3 -S scripts/vectored.py examples/vectored/header.json --verify "$out"/Proof.lean
```

**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `write_bytes`

```sh
out=$(mktemp -d) &&
{ status=0
python3 -S scripts/vectored.py examples/vectored/retry.json --write "$out"/Proof.lean || status=$?
test "$status" -eq 1
} &&
python3 -S scripts/vectored.py examples/vectored/retry.json --verify "$out"/Proof.lean
```

Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>
Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。实测反例使原验收条件和原结论同时失效。

</details>
