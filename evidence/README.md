# Validation record · 验证记录

[Project reference](../PROJECTS.md) · [Version lock](../projects.json) · [English directory](../README.md) · [中文黄页](../README.zh-CN.md)

The [paired comparisons](COMPARISONS.md) cover 37 commands with two successful recordings and one measured failure each. Fresh runs at the locked commits match the [source manifest](recapture.json).

[正反例对照](COMPARISONS.md)列出 37 条命令，每条各有两份通过记录和一份实测反例。锁定版本下重新采集的文件与[来源记录](recapture.json)一致。

[Compiled record readback](READBACK.md) compares 206 samples with independently reconstructed values. [核对证书中的记录](READBACK.zh-CN.md)覆盖 37 个项目，另有 12 项上下文等式，逐对区分 756 组记录。

[Independent calculations](RECOMPUTE.md) replay selected numerical and ordering checks without launching a child verifier. [独立复算](RECOMPUTE.zh-CN.md)覆盖 37 条命令，在输入与投影同步改变时核对 74 个错误注入用例。完整复现脚本会额外比对[这份报告](recompute.json)，它与下方十四份归档报告分别保存。

[Review the premises](PREMISES.md) of all 90 paths with links to the inputs, supporting definitions and library theorems. [逐项审阅前提](PREMISES.zh-CN.md)说明证书直接核对什么、能再推出什么，列出各项保留的信任假设。

[Follow a compiled proof](DERIVATIONS.md) from the recorded input to the application of a library theorem. [证明路径](DERIVATIONS.zh-CN.md)逐项核对 163 次重新签发的结果，其中一份记录了钱包的策略拒绝。完整复现脚本会额外比对[逐项记录](derivations.json)。

[Controlled changes](VARIANTS.md) separate the CLI decision, the named premise and the result on 64 derived inputs. [变体实验](VARIANTS.zh-CN.md)对八条命令补做 64 组受控变化，分别核对命令结果、原前提和原结论。两份补充报告单独复现。

[Industrial cases](../examples/industrial.md) · [工业案例](../examples/industrial.zh-CN.md) · [Use another recording · 核对自己的记录](../factory/intake.py)

The [intake tests](../scripts/check_intake.py) issue and verify all 59 industrial recordings again, including two open obligations. They compare the single-record certificates with the baseline and joint observation manifests. 新入口按每份记录独立复验。39 份通过、18 份被反证，另有 2 份待核实或待交付。待办保留子项目原判定，便于区分账目未闭合与已准确记录的待交付任务。

The [Iceberg grid](../examples/iceberg/README.md) adds 40 comparisons of 60 scans, including four original fixtures. [页长证明](../examples/iceberg/README.zh-CN.md)比较整行、物理键和金额的首个差异。该[补充报告](../examples/iceberg/report.json)由工业复验脚本另行生成。

Use `JOBS=4 ./scripts/reproduce-industrial.sh ../industrial-review` from the hub for only the 13 projects, including the two joint proofs. 只复验这 13 个项目时，输出目录必须是新目录。加 `--local` 可复用干净的同级项目。

## Reproduce from public sources

```sh
./scripts/reproduce.sh ../proof-run --https
```

Run from the hub with a fresh output path. This clones the locked commits, builds each library, locates the actual proof declarations, executes the examples, replays the joint proofs and a fork comparison, then compares fourteen deterministic records byte for byte. It saves checked Lean sources for the 37 project cases in `certificates/`, 53 other paths in `profiles/`, eight range proofs in `branch/`, the router certificates in `case/` and the offline suite logs in `suites/`. All 37 projects run their own `scripts/check.sh`. Resharding also runs `scripts/check_optimizer.sh`. The two RustCrypto packages use `--lean` to keep Cargo downloads out of the default run. The hub is audited separately to avoid a circular version pin.

在总仓库根目录执行以上命令，指定一个新目录。脚本公开克隆锁定的提交，构建各库，定位定理，重放演示和联合证明及分叉对照，逐字节核对十四份报告，再运行全部 37 套离线测试。分片恢复另跑 `scripts/check_optimizer.sh`。两个 RustCrypto 包使用 `--lean`。输出目录中的 `certificates/` 保存 37 份可读的 Lean 证明及各自反例，`profiles/` 保存 53 组补充复验，`branch/` 保存八份区间证书，`case/` 保存路由证书，`suites/` 保存各仓测试日志。总仓库的证明单独统计。

| Record · 报告 | Rechecked locally · 验证范围 |
|---|---|
| [coverage.json](coverage.json) | 676 tracked library modules and 24,129 theorem declarations, including private and generated lemmas. 全部定理的传递公理依赖检查，计数包含私有和自动生成的引理。 |
| [examples.json](examples.json) | 40 examples and 40 counterexamples. The runner checks exit status and any specified output fragment. 核对源码行、命令、退出码和指定输出片段。 |
| [certificates.json](certificates.json) | Positive and negative checks for all 37 projects. 逐项重新生成、错配测试、依赖审计和内核复验。 |
| [profiles.json](profiles.json) | 53 additional profiles across 37 projects. The first certificate and typed control in each contribute 443 and 440 declarations respectively. 另含 37 份对照正例和 44 份可独立复验的拒绝证书。 |
| [gallery.json](gallery.json) | The [training proof](../examples/training.md) and its concrete case, two modules with 58 theorem declarations. The UI also displays recorded attention, rounding and wallet examples. [训练联合证明](../examples/training.zh-CN.md)及四张交互结果表。 |
| [settlement.json](settlement.json) | The [paid delivery proof](../examples/settlement.md), one module with 27 theorem declarations. The checker replayed 17 pairs and rejected 132 byte changes while both individual checks still passed. [钱包与订单](../examples/settlement.zh-CN.md)对账及交易归属。 |
| [handoff.json](handoff.json) | Nine modules in the [router replay](../examples/README.md). Swapping in a separately valid certificate fails the checkpoint comparison. [专家路由联测](../examples/README.zh-CN.md)拒绝独立有效但与本次权重不符的证书。 |
| [branch.json](branch.json) | [Wallet and indexer](../examples/branch.md) joins 11 certificates in 2 modules with 81 declarations. [分支交付](../examples/branch.zh-CN.md)分别核对区间响应、等待结果和请求。 |
| [scan.json](scan.json) | [Parquet to Arrow](../examples/scan.md) joins 6 recordings in 2 modules with 72 declarations. [嵌套写回](../examples/scan.zh-CN.md)逐项核对父行和位置。 |
| [exchange.json](exchange.json) | [Expert dispatch](../examples/exchange.md) and [worker reads](../examples/WorkerExchange.lean) with 20 certificate checks, 4 modules and 125 declarations. [联合通信证明](../examples/exchange.zh-CN.md)核对收发和专家结果。 |
| [implementation.json](implementation.json) | Two [integration proofs](../integrations/README.md), six training cases and six wallet cases. [实测指南](../integrations/README.zh-CN.md)涵盖九个模块、229 条含自动生成引理的定理声明和原始文件摘要。同时复查[完整 EVM 确认及请求和回包](../examples/EvmEnvelope.lean)。 |
| [rollout.json](rollout.json) | [Training to paged inference](../examples/Rollout.lean) joins five certificates in two modules with 75 declarations. 同时约束两个投影的权重来源、实际前向读取和被复用的缓存页。 |
| [credit.json](credit.json) | [Settlement and ledger](../examples/Credit.lean) uses six certificates in two modules with 110 declarations. 两个不同部署因代币地址而分离。另在[同一合约转付](../examples/forwarding/README.zh-CN.md)中逐笔关联销毁、商户转账和已确认分录。 |
| [reorg.json](reorg.json) | Re-mined Ganache transaction in synthetic wallet and x402 messages. 两次都能确认，只有第 4 块的日志属于给定规范链。 |

Counts are about declarations in these files. For the exact domain of a theorem, follow its source link. The browser, Python adapters, external implementations and their inputs have separate tests. Those tests do not extend the theorem to a deployed system.

声明数量无法衡量标准覆盖率。浏览器、Python 适配器、外部实现与实际输入另做测试。具体适用范围和依赖的假设见各仓的定理与说明。

## Offline proof reader · 离线证书阅读页

After a full run, use a clean Git checkout of this hub and a fresh output directory. The ZIP contains the reader, 693 Lean files, 303 input paths including 74 JSON variants and two derived fork cases, the fourteen matched reports, the source comparison record and a checksum list. The reader works without network access. Links marked ↗ point to GitHub.

全量复验后在干净的总仓 Git 检出中指定一个新目录。ZIP 包含双语阅读页、693 份 Lean 源码、303 个输入路径（含 74 份 JSON 变体和两份派生分叉记录）、十四份复验报告、来源核对记录和校验清单。阅读页可以离线使用，标有 ↗ 的链接指向 GitHub。

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
python3 -m factory.bundle --run ../proof-run --verify ../verified/lean-proofs.zip
(cd ../verified && sha256sum -c lean-proofs.zip.sha256)
(cd ../verified/lean-proofs && sha256sum -c SHA256SUMS)
```

Open `../verified/lean-proofs/index.html`. Use `--root ..` for sibling checkouts from a `--local` run. [The packager](../factory/bundle.py) compares the fourteen reports byte for byte and checks committed inputs against both Git and the working files. It regenerates the [stale response and short payload](../examples/branch.md) from two of those inputs. It checks the pinned proof and control digests, regenerates both audit modules for comparison, ignores unrelated files and compiles no submitted source. The reader starts with the four-rank ring. Select **Control** for the two refutations or **Fault proof** for the rejected observation. The browser can save the original files, including binary tensor data. Select a cell to inspect both files and their hashes. Use **Further results** on eight commands to see which conclusions still hold on refusal. The two [scan](../examples/scan.md) entries include the Parquet input and the combined proof.

打开 `../verified/lean-proofs/index.html`。若复验时用 `--local` 读取同级仓库，打包时加 `--root ..`。[打包器](../factory/bundle.py)逐字节核对十四份报告，核验已提交的输入与锁定 Git 对象和工作文件一致。它用其中两份输入重建[过期区间响应与短载荷](../examples/branch.zh-CN.md)。它核对证书和反证的摘要，重新构造两个审计模块再比较，忽略无关文件，不编译传入的源码。默认示例是四进程环形通信。选“反证”可读两个否定命题，选“故障证书”可读错误观测的证明。页面支持下载原始字节，含二进制张量。选择对照表中的状态码可查看原件和摘要。八条路径另有“更多实测”，可将 CLI 结果与原命题的真假分开阅读。[跨仓扫描](../examples/scan.zh-CN.md)条目附原始 Parquet 文件和联合证明。

To check an external ZIP, point `--verify` at it from a trusted checkout of the same hub revision. This option compares exact bytes with a locally regenerated archive. It never extracts entries or relies on the sender's checksum file. Exit 0 means identical, 1 means different bytes and 2 means incorrect usage or failure to prepare the comparison. Changes to Python or zlib can also affect compression.

在同版本的可信总仓检出中，用 `--verify` 指向外部 ZIP 即可与本地重建包逐字节比较。程序不解压文件，也不依赖对方附带的校验清单。完全一致返回 0，字节有差异返回 1，参数错误或复验条件不全返回 2。Python 或 zlib 版本变化也可能影响压缩结果。

Packaging checks agreement with the published files. Independent validation requires running the proofs. To repeat the upstream observations, follow [the separate source instructions](SOURCES.md).

打包确认文件与已发布的结果一致。独立核验仍需运行证明。要重新采集上游观测，请按[来源核对说明](SOURCES.md)操作。

## Three implementation comparisons · 三项实现对照

These local runs used public clones at the pre-rename revisions. The default suite rechecks serialized evidence. The [optional setup](../integrations/SETUP.md) regenerates it with the original CPU and Anvil implementations. Resharding also runs its independent optimizer suite during the portfolio replay.

本地实测使用更名前锁定的公开版本。默认脚本离线核对样例和证书，同时运行独立的优化器套件。可选步骤重新运行框架，采集原始执行记录。

| Reader · 入口 | Actual runs · 实际执行 | What the result assumes · 适用范围 |
|---|---|---|
| [Hugging Face → DCP](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/docs/hugging-face.md) · [中文](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/docs/hugging-face.zh-CN.md) | Hub 1.6.0, safetensors 0.7.0 and PyTorch 2.10.0 CPU. Three ranks, five indexed tensors, three requested. 85 observed words and 160 individual byte edits. 另一个两进程样例覆盖九种类型，保留 NaN 载荷和正负零。 | Dense whole weights per file and no casts. DCP still read the correct bytes after two index paths were swapped. 检查器单独核对物理文件和索引。 |
| [TRL → Llama → Gloo](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/docs/SFT.md) · [中文](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/docs/SFT.zh-CN.md) | TRL 0.26.2, Transformers 4.57.3 and PyTorch 2.8.0 CPU. 28 model runs, eight negative controls. 全 1 掩码使 21 个参数张量的梯度全部改变。双进程与逐样本计算的最大梯度差为 3.35e−8。 | Eager CPU attention, no dropout or cache. The TRL compatibility warning remains visible. 只核对被观测的可见范围、掩码和归一化，不外推至其他后端。 |
| [viem → Anvil](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/integration/evm/README.md) · [中文](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/integration/evm/README.zh-CN.md) | viem 2.58.15, solc-js 0.8.35, OpenZeppelin 5.6.1 and Anvil 1.7.1. 37 local adapter batches and 28 SDK fallback batches, 138 transactions in total, plus three no-send checks. 另有 568 处变异测试。 | Test provider for native batches and real SDK fallback decisions. Anvil returned −32602, the SDK retried and the local policy rejected the retry. 记录执行与策略许可分别核对。 |

The [joint training case](../examples/ResumeCases.lean) uses its own smaller one-layer Llama. It compares 544 logits across two heads and 12 gradient tensors per head in the second, two-rank batch. The maximum absolute difference between the independently recomputed output gradient and the DDP result is 5.66e−8 or less. The [payment case](../examples/EvmCases.lean) uses two separate destination worlds and one trusted local settlement. No public chain or private credentials were involved. The [interactive directory](../directory.html) also compares eight Arrow write positions and five wallet and range checks.

组合实验另用单层 Llama，两个输出层的 544 个 logits 都可复查。第二批每个模型核对 12 个梯度张量。钱包反例在两条本地链重放相同交易，只将足额交付的结果转给本地结算合约。详情见[实测与证明边界](../integrations/README.zh-CN.md)。离线黄页用 Chromium 在七种宽度和两种语言下检查，覆盖 330 个交互位置，包含七处监督损失、两条链的到账结果、八个 Arrow 子项、五次钱包和日志的对照，以及五个采样位置、三次 Iceberg 读取和四笔商户对账结果。

## Certificate audit · 证书审计

The unit of assessment is a **specific command and theorem at a pinned commit**. All 37 projects have L4 evidence. The audit covers 90 L5 paths, including 53 supplementary runs in 37 projects. L1 requires a formal model and proofs. L2 adds an executable check and counterexamples. L3 binds the model to a real framework or a standard format. L4 adds a differential, observed failure or historical replay. L5 adds a documented CLI, predictable exit codes, input binding and a concrete certificate that the Lean kernel can replay. Related commands can have different levels.

每个评级限定在**锁定提交中的指定命令与定理**。下表 37 项都具备 L4 的实测证据，共有 90 条通过 L5 审计的路径，含 37 个项目的 53 组补充复验。L1 要求定义和证明，L2 增加可执行检查及反例，L3 对接真实框架或标准格式，L4 要求差分测试、实际故障或历史案例。在此基础上，L5 还要求稳定命令行、可检查的退出码、输入绑定以及 Lean 内核能重验的具体证书。评级只覆盖列出的能力。

The [proof checks](../factory/derivations/route.lean.in) recognize eight forms. The published [regression tests](../tests/test_derivations.py) include a theorem with a correct proof and an observed value that appears only in a dead branch of its declared proposition.

[证明检查](../factory/derivations/route.lean.in)识别八种已核对的形式。[回归测试](../tests/test_derivations.py)包括一个证明正确、公开命题却只在未选分支引用观测值的例子。

### Single-project replay · 单项复验

Run from the hub with a new output directory and a new report file. This example needs only one of the 37 public checkouts. The good run and the faulty run have identical inputs, reference and final sums. Changing the ring stride breaks intermediate delivery.

在总仓库执行以下命令，指定新的输出目录和报告文件。只需下载一个项目。正确和错误两次执行的输入、参考结果及最终和都相同。环形通信的步长变了，中间传递就会出错。

```sh
python3 factory.py --root ../one-checkout clone lean-ai-labs --https
python3 factory.py --root ../one-checkout certify lean-ai-labs --profile MiniCollectives \
  --artifacts ../checked-ring --report ../ring.json
```

[The selector](../factory/certify.py) checks each pin before and after the run, reissues the proof and checks the full record against the published evidence. It never runs commands or Lean source from a report. The report lists the revision, issuer and verifier exit codes and both source digests. For fresh CPU observations, see the [single-project capture](SOURCES.md). The artifacts include `FactoryReplay.lean`, `FactoryControl.lean`, both audit modules and, in seven CPU experiments, a separate `Rejected.lean`. For [paired profiles](COMPARISONS.md), the artifacts also include the peer and refusal proofs, three JSON variants, the comparison and its audit. Eight profiles also save `RelatedN.lean`, `FactoryRelated.lean` and `RelatedAudit.lean`. Their compact JSON reports give the checker status and `resultHolds` separately.

[单项复验命令](../factory/certify.py)在执行前后核对锁定版本，重新签发证书并比较整条审计记录。报告中的命令和源码不会被执行。输出报告列出提交、发证和核验退出码，以及原证书和反证源码的摘要。可选[单项目复采](SOURCES.md)从 CPU 重新采集。输出目录会保存两份 Lean 源文件、两份审计模块，七组 CPU 实验另存实测拒绝证书。[对照路径](COMPARISONS.md)另存第二份正例和拒绝证书、换行、紧凑、反转键序三种变体、联合证明及其审计。其中八条路径还会输出配套记录的独立证书和联合核验模块。报告将验收结果与原命题真假 `resultHolds` 分列。

Use a repository, route or topic before the options. Omit `--profile` for every path in that selection or use `--profile primary` for one per project. A named profile selects only its owner and fails if the selection excludes it. Run `python3 factory.py certify --help` for all names. Exit 0 means the full expectation matched, including expected refusals. A failed replay, invalid workspace or unknown project selector returns 1. Command-line syntax errors and existing report files return 2.

仓库、路线或主题写在选项之前。省略 `--profile` 时复验所选范围内的全部路径，`--profile primary` 仅复验各项目的主路径。指定名称后只核对所属项目，若所选范围不含该项目则报错。运行 `python3 factory.py certify --help` 可查看所有名称。总退出码 0 表示全部结果都符合预期，包含正确拒绝。复验失败、工作目录不符合要求或项目选择器未知时返回 1，命令行语法错误或报告文件已存在时返回 2。

### Cross-check every pairing · 逐项交叉复验

Run this optional [matrix check](../factory/crosscheck.py) with a fresh report name after cloning the projects. The first command covers one project. The second covers all 37 checkouts from `reproduce.sh`.

完成克隆后，可选运行[配对检查](../factory/crosscheck.py)，报告请使用新文件名。第一条命令只用上面的单个项目。第二条使用 `reproduce.sh` 下载的全部 37 个项目。

```sh
python3 factory.py --root ../one-checkout crosscheck lean-ai-labs --report ../pairs.json
python3 factory.py --root ../proof-run/work --jobs 2 crosscheck --report ../all-pairs.json
```

For each of the 37 [comparison commands](COMPARISONS.md), the checker reissues proofs from the tracked captures and checks their digests against the live and offline manifests. Each of the 142 original recordings gets a second spelling with an escaped key, tabs and CRLF. Only the input digest may change anywhere in the Lean source. The second proof runs in isolation with `lean --trust=0` and `leanchecker`. With the 111 existing variants of the first successes this makes 395 inputs. For each of the 142 originals the checker also repeats one key under another spelling, with the same value. Both issue and verify must diagnose a duplicate and exit 2. No certificate may be issued. For verification the checker adjusts only the input digest on a copy of the original proof so that a stale digest cannot mask a parser error. This probe is never compiled.

针对 37 条[对照命令](COMPARISONS.md)，检查器从锁定文件重新签发证书，对比复采和离线清单的摘要。142 份记录各增加一种写法，使用转义键名、制表符和 CRLF 换行。Lean 源文件只允许输入摘要改变。每份新证书均由 `lean --trust=0` 和 `leanchecker` 单独复验。加上各命令第一份正例已有的 111 个变体，共 395 个输入版本。另对 142 份原件分别以两种写法重复同一键名，保留相同值。签发和复验都必须明确报告重复键并返回 2，且不得签发证书。复验时在原证书副本中仅调整输入摘要，避免因摘要过期提前退出。这份测试副本不会交给 Lean 编译。

Read `exitsByInputAndProof` using `order` for both axes. Row *i* supplies the input, column *j* supplies the proof. On the diagonal 0 means accepted, 1 means a verified refusal. Every off-diagonal pair must return 2 with a mismatch diagnostic, even when both originals were refusals. The outer command returns 0 only if all outcomes match, 1 for failed checks, checkout errors or unknown selectors, and 2 for command-line syntax errors or existing report files. This optional run repeats pairs from the standard checks. Count each cell once per command.

报告中 `exitsByInputAndProof` 的行列共用 `order` 顺序。第 *i* 行提供输入，第 *j* 列提供证书。对角线的 0 表示接受，1 表示拒绝证书已核实。即使原记录均被拒绝，错配也必须返回 2 并说明证书不匹配。总命令全部符合预期时返回 0，检查失败、仓库错误或选择器未知时返回 1，命令行语法错误或报告文件已存在时返回 2。这次可选检查包含常规检查中的配对，按各命令的矩阵格数统计即可。

The separate `bodyChecks` controls use the 142 original recordings. For each ordered pair of different originals of a command, the checker keeps the correct input digest and supplies the other recording's proof body. The verifier must still report a certificate mismatch and exit 2. The report records the digest of each of these 488 probes, which are never submitted to Lean. The table counts only the regular input and certificate pairings.

另有一项 `bodyChecks` 测试使用 142 份实采原件。在同一命令的两份不同记录之间保留正确输入摘要，换入另一份证明正文。核验器仍须明确报告证书不匹配并返回 2。报告记录这 488 次测试的副本摘要，测试副本不会交给 Lean。下表只统计常规输入与证书的配对。

| All 37 commands · 37 条命令 | Pairs · 配对数 |
|---|---:|
| Accepted · 接受 | 267 |
| Verified refusal · 已核验的拒绝 | 128 |
| Certificate mismatch · 证书错配 | 4,162 |
| Total · 总计 | 4,557 |

### Upgrading older records · 升级旧记录

| Path · 路径 | Local compatibility check · 本地兼容性实测 |
|---|---|
| [KV cache](../PROJECTS.md#lean-seq-packing) | The old `swap.json` from `f45a28b` lacks per-layer `gathers`. Both new operations return 2 on it. Recapture with `scripts/capture_kv.py` and reissue from that output. The pinned example returns 0 for both operations. 旧记录缺少各层实际调用，发证、复验均退出 2。需重新采集，不能从计划顺序推定实际索引。 |
| [DLPack](../PROJECTS.md#lean-dlpack) | An early-release recording from a local event edit still works. Its refusal proof from `a99baaa` lacks `conclusion`, so the new verifier returns 2. Reissue with `tools/check_lifetime.py`. Issue and verify now both return 1 and the certificate proves `¬ SafeBatch`. 提前释放的原始输入可以复用，缺少结论的旧自定义拒绝证书需重签。退出码 1 表示已核验的业务拒绝。 |

### How to challenge a claim · 如何复核结论

1. Follow the project link below. The [reference](../PROJECTS.md) gives the exact files and commands, the general rule, checked fact and resulting theorem read from the compiled environment. Follow the linked library rule to inspect the general hypotheses.
2. Run the [certificate audit](../factory/certificates.py). It issues one certificate per project, invokes the project verifier, checks the fresh source with `lean --trust=0`, checks transitive axioms and replays it with `leanchecker`. A separate domain fault must return 1 with the recorded diagnostic. No submitted candidate is compiled by the audit.
3. Move the same files to a new path. Verification must still pass. Change one input at a time across 142 bindings to 141 distinct files before the additional fault records, keeping the representation valid by adding a line feed or padding a Safetensors header. Issue and verify a new proof. Reject both cross-pairings. Truncate each original proof and append an executable marker in a separate trial. Both edits must be rejected with the expected diagnostic and the marker must stay absent.
4. Read the [compiled dependency test](../factory/certificate.lean.in). The named result and the closed witness must both mention the chosen local data definition. The proof must retain direct references to the witness and library rule after reducing local bindings and lambda applications. The [dependency check](../factory/clean.lean.in) drops immediate constructor projections, traces arguments used by a definition or theorem and requires a link between the witness and the library rule. It recognizes direct applications, equivalence elimination, transport along equality and elimination of an existential with its proof passed to the rule. Mentioning the two names in separate conjuncts is insufficient. For both the library rule and its application, the audit checks nested or reordered conjunctions, reversed equalities, explicit falsehood and opposing premises. It rejects a result that simply repeats the premises or witness, even when padded with reflexive equalities, reflexive equivalences or trivial guards. At each comparison point it allows up to 32 ordinary head expansions in addition to reducible aliases. If another definition remains there, the audit stops with an error. Argument tracing follows up to ten steps inside helper declarations, including the proof branch of existential elimination. At the step limit, for expressions of approximate depth over 32 or when no body is available, the audit allows a possible use. This syntactic test cannot establish logical independence or detect every circular specification. The tables below describe the semantic checks and their limits.
5. Inspect the [typed edits](../factory/controls.py) and [counterexamples](../factory/refutations.py). The [control module](../factory/control.lean.in) substitutes one named value in two compiled propositions. One proof negates the original check on the changed data. A second negates the claimed result on the same data. A third proves the inputs really differ. An [independent pass](../factory/intervention.lean.in) compares the exact compiled propositions. A proof that a universal statement fails has to supply an admissible instance or otherwise derive a contradiction.
6. Review [additional commands](profiles.json). These additional replays face the same input, proof, dependency and [typed counterexample tests](../factory/profile_controls.py). Seven of the controls use the faulty CPU recording itself. In the Gloo case, the control also proves equality of the original inputs, reference and final sums. The blocked viem case returns 1 on issuance and 0 for verifying the refusal. For the seven CPU faults, both issuance and verification return 1 for the recorded fault. The driver requires exit 2 for a mismatched certificate, even when the supplied proof certifies a different rejection.

逐项打开[运行手册](../PROJECTS.md)，可查原文件、精确命令、编译后读出的库定理、已验事实与结论，以及库定理源码。每个项目先独立签发和核对，再用 `lean --trust=0`、传递公理检查和 `leanchecker` 复验原始证明。另用语义反例核对退出码 1 和具体诊断。输入换路径仍须通过。除额外实测故障外，142 次绑定涉及 141 份独立文件，每次只改一份，追加换行或填充 Safetensors 头，重新生成的证书须独立通过，两种新旧交叉组合均须拒绝。每份证明分别截断及追加带执行标记的源码，验证器须在执行外来源码前拒绝。证书错配的退出码随项目为 1 或 2，见[逐项记录](certificates.json)。

[编译依赖审计](../factory/certificate.lean.in)要求已验事实没有未消解的显式参数，该事实与结论都要引用指定记录，[化简](../factory/clean.lean.in)局部绑定、函数应用及直接构造后又丢弃的字段后，证明项仍须直接引用已验事实和库定理。审计还会跟踪定义和定理实际引用的参数，检查两者是否通过直接应用、等价消去、等式改写或使用存在性证据的分支相连。分别在两个合取项里提到这两个名字无法通过。审计会分别检查库定理和具体应用，除可约别名外，每个比较位置最多展开 32 层普通定义，仍有待展开的定义即报错。仅重排前提或已验事实、调换等式两端、附加自反等式或自反等价、加上平凡条件，都不能算新结论。审计还会拒绝显式为假或互相矛盾的前提。参数依赖最多追踪十步，也覆盖了存在性消解中的证明分支。步数耗尽、表达式近似深度超过 32，或声明体不可读时，仍视为可能用到该参数。语法检查无法自动识别所有逻辑等价或循环定义，因此还要逐项审查模型与原始输入。JSON、ABI 或张量文件的采集、解码和文件匹配使用可信程序。证书验证的是解析后的数据，不能认证数据来源。

90 个案例都在编译后同时替换已验事实与目标结论里的同一个值。Lean 分别证明改动后原事实不成立、结论不成立、输入确有不同。另一检查器核对反证实际否定的命题。这样能识别只绑定了检查器、没有触及目标结论的改动。53 个补充命令也执行相同的错配、源码篡改和[反证测试](../factory/profile_controls.py)。其中七组反证直接使用 CPU 实测故障记录。Gloo 反证还证明了输入、参考结果及最终和没有变化。Viem 的拒绝案例发证返回 1，复验正确的拒绝证明返回 0。七组 CPU 实验的接口约定不同，发证和核验实测故障都应返回 1，证书错配须返回 2。即使两份证明都正确记录了故障，也不能互换。

[The PEFT and wallet controls](CONTROL_CASES.md) go one step further. The edited PEFT file still reproduces both observed outputs. In six wallet alternatives the original positive witness holds on the edited record, while the original decision or attribution fails. These checks supplement the 90 baseline interventions.

[PEFT 和钱包对照](CONTROL_CASES.md#相同的观测能否支持不同的结论)进一步保留了部分原观测。修改后的 PEFT 文件仍能复现两路样本输出。六个钱包替换值都通过了原有的正向见证检查，同时推翻原来的决策或归属结论。这些实验另计，未增加 90 条路径的数量。

Three examples explain why the two tests matter. An incomplete first scan can leave the final chain index intact. A wrong inverse need not change an already stored expert response. A one-bit change in resolver return bytes leaves accounting over the same events intact. The controls prove these narrower equalities. The main counterexamples target the strict recovery stages, a restored value and a duplicated refund respectively.

三类弱结论仍可能成立。后续完整扫描可以补救第一次漏扫，替换逆置换可以保留已经保存的专家结果，改动回包也可以保留按相同事件计算的账本。附加定理分别证明这些等式。主反例则检验严格恢复阶段、恢复值和重复退款。

| Evidence · 证据 | Result · 结果 |
|---|---|
| [Offline certificates](certificates.json) | 37 originals with 319 theorem declarations, 49 separately verified variants, 98 wrong input pairings, 74 source edits and 37 domain faults. 37 份原证书经内核复验，另核验 49 份变体。错配、改证书、改语义三类共 209 次拒绝。 |
| [Additional replays](profiles.json) | 53 initial proofs and 37 second successes on 93 bindings. The other 37 captures are counted below. 正反例之外的每次输入格式改动也必须独立通过核验。 |
| [Typed controls](../factory/controls.py) | 90 edited checks and 90 edited results refuted in Lean. The 37 primary controls have 262 declarations and the [additional controls](../factory/profile_controls.py) have 440, including generated lemmas. 同一改动直接作用于原始证明中的类型化记录。 |
| Bindings · 输入绑定 | 90 paths, 142 bindings to 141 distinct files, 284 rejected exchanges with whitespace or header variants and 254 rejected source edits. 计入对照正例，两种 MXFP4 模式共用一份输入，故障记录另列。 |
| Trios and labs · 拒绝证书 | 44 files, 44 separately verified variants, 88 rejected exchanges with those variants and 88 rejected source edits. 实测失败记录的正确拒绝证书也要复验。 |
| [Crossed recordings](COMPARISONS.md) | 333 replays under fixed filenames across 37 trios. All 222 swaps return 2. The seven lab pairs add 14 swaps. 实测反例另有 37 项验收反证和 37 项针对原结论的反证。 |
| [JSON encoding](../factory/json_forms.py) | 74 derived inputs match their original typed records in Lean. Across 333 checks all 222 swaps return 2. 另有 370 份错误输入，发证和核验均退出 2，未签发证明。 |
| [Further results](COMPARISONS.md) | 31 recordings from 13 commands, 186 replays and 142 mismatches. Of 27 refusals, 25 refute the result. Two KV traces preserve stream equality despite invalid routing. 13 组联合模块共 438 条定理声明，包含自动生成的引理。 |
| [Standalone checks](../factory/standalone.py) | 223 separately compiled certificate sources with 2,136 theorem declarations. The 152 positive certificates also match the primary proof dependency and proposition types. 独立复验与联合证明使用同批证书，不重复计入路径数。 |
| [Optional source checks](SOURCES.md) | 37 projects, 260 files and 423 declarations in the 37 primary certificates. [来源对照](recapture.json)含 34 份与离线版完全相同的主证书和 3 份增加真实文件核对的主证书，另从 111 份三方对照记录和 31 份配套记录重签证书。 |
| [Wallet and order](../examples/EvmEnvelope.lean) | `delivery` has no remaining hypothesis for the parsed cases. The kernel checks two confirmations, a 324-byte request and all 3,840 response bytes. 回包末字节改变后仍可解析，但证明失败。 |

### Eight independent reviews · 八项独立复审

| L5 path · 有界路径 | Failure mode and repair · 修复 | L4 evidence and limits · 实测与边界 |
|---|---|---|
| [AdamW](../PROJECTS.md#lean-resharding) | Capture the optimizer state owner and compare shard-local updates after reassembly. 同形重排时核对动量、二阶矩、步数和参数组来源。 | 12 PyTorch DCP and positional cases, five divergent updates, 24 shard updates. 双逻辑 rank，信任完整导出及相同输入、随机状态和算术。 |
| [Collectives](../PROJECTS.md#lean-collectives) | Check destination elements for all six operations, including the ordinary exchanges. 补齐此前没有逐元素约束的通信，核对非连续子组。 | 216 Gloo rounds, 142 element and 279 field edits. 已完成的有序整数通信，假定无溢出。 |
| [Recovery](../PROJECTS.md#lean-reorg) | Derive the rebuilt index from retained-prefix, fork-separation and backfill conditions. 修复链身份与重复槽检查，严格模式不接受只比较末态。 | Ganache fork and 446 differential cases. 规范链、保留前缀和有序完整补扫可信。 |
| [Parquet](../PROJECTS.md#lean-parquet) | Retain the supplied null count and skip flag. Read DataFusion metrics from the same execution. 保留原始计数与剪枝判定，直接读取本次查询的实际指标。 | DataFusion 55.0.0 reproduced four losses in eight midnight runs for #26451. DuckDB had 306 skips in 228 controls with no lost rows. 该主路径限单文件单行组，另有[多行组复验](COMPARISONS.md)。 |
| [DDP](../PROJECTS.md#lean-seq-packing) | Derive the loss and all 64 gradient coordinates from source token pairs. 只改反向传播时损失仍相同，第 17 号坐标减半被检出。 | Two Gloo ranks, empty and tail windows, 28 TRL/Llama runs and eight controls. 实测证明限 8 × 8 探针和 10⁻¹² 网格。 |
| [Dynamic shapes](../PROJECTS.md#lean-stablehlo) | Check exported MLIR dataflow and prove read correspondence. 绑定真实图与 guard，拒绝形状看似正确但接线错误的导出。 | Three JAX exports, 16 NumPy matches and 102 rejected shapes, 14 modified graphs. 限已建模的 reshape、broadcast 和 slice 图。 |
| [Fees](../PROJECTS.md#lean-erc-vaults) | Bind the deposit, calls, reverts, logs and treasury balance. 补齐首笔存款及回滚，核验高水位、时间、舍入与费用不重复。 | 125 local EVM settlements, 21 reverts and 1,200 rational comparisons. 固定份额与费用策略由样例指定，超出 ERC-4626 自身要求。 |
| [Experts](../PROJECTS.md#lean-moe-routing) | Derive restoration using worker permutations and inverses. 等值任务交换编号时最终向量相同，按任务身份拒绝。 | 15 Gloo cases plus one live fault. 该主路径信任稠密评分、门控和专家整数响应。另有[专家本地输入复验](../examples/WorkerExchange.lean)。 |

### Sixteen additional projects · 其余十六项

| L5 path · 有界路径 | Differential or observed evidence · 实测与限制 |
|---|---|
| [PEFT](../PROJECTS.md#lean-lora) | Bind six original files and the stored projection. Four CPU cases include a half-precision difference of 6,148 vs 6,144. 逐层比较实存权重和输出，精确有理数模型不涵盖任意浮点舍入。 |
| [Wallet](../PROJECTS.md#lean-wallet-calls) | 37 native EVM batches with 70 transactions. Separate wallet, EVM and viem proofs checked on 102 local batches including 14 refusals. 普通模式信任日志归属，降级限两种错误和完整提交，不证明终局性。 |
| [ERC-7683](../PROJECTS.md#lean-erc7683) | Fixed resolver and prefix accounting, 4,681 histories and 234 amount cases. 两个本地 EVM 对照七条履约历史，信任托管、终局性与精确转账。 |
| [Eight CPU labs](../PROJECTS.md#lean-ai-labs) | 338 PyTorch backward passes, two FX captures and 14 further observations including a four-rank Gloo ring, E2M1 casts and compiled signed division. 八章都有实测正反例和内核复验。GPU 布局实验用 CPU 张量模拟固定读地址。 |
| [Arrow](../PROJECTS.md#lean-apache-arrow) | Bind the actual IPC indices and prove uniqueness. 130 Wine samples in partitions 2, 0, 1. 正确写回零错位，旧顺序错 90 项。限普通按 ID 比对。 |
| [Qwen INT8](../PROJECTS.md#lean-safetensors) | The 168 summaries remain conditional on frequency and per-word accuracy. Separate proofs derive both rows’ counts from 1,792 BF16 words and corresponding ONNX bytes. 两行的精确比例、FP64 除法与 FP32 倒数乘法差异数分别为 3/0/3 和 0/1/0。完整矩阵及推理仍在内核外。 |
| [DLPack](../PROJECTS.md#lean-dlpack) | 56 NumPy CPU transfers, 14 dtypes, 504 address pairs. 对照源数组、胶囊和接收视图，未验证释放时序、写入或 GPU。 |
| [MXFP4](../PROJECTS.md#lean-mxfp4-convert) | The offline pair has 10,560 coefficients. [Full replay](SOURCES.md) checks 5,760 rows on GPT-OSS 20B layer 0, expert 0. 错误布局改变 6,176,186 个权重，内核另证指定组 32 个权重翻倍且首项变化。完整证书覆盖该投影的六字段，不覆盖整个模型。旧精简版仍依赖外部字节观测。 |
| [GGML](../PROJECTS.md#lean-microscaling) | Generic and fused C loops matched 2,781 and 2,782 finite prefixes. 分步和融合乘加末字相同，第二块相差一位。证书最多 16 块。 |
| [INT8 rescale](../PROJECTS.md#lean-quantization) | ONNX and TOSA, 13 pairs and 5,376 inputs. 572 mismatches before repair, zero after. 每份证书限定静态标量 DQ→Q、秩不超过 32、总位置不超过 2,048。 |
| [Quantized projection](../PROJECTS.md#lean-quant-audit) | Preserve matrix bytes and Gather order. 65,536 pairs and CPU observations checked. 对照实际 CPU 批次，未外推任意后端行为。 |
| [Checkout](../PROJECTS.md#lean-agent-payments) | Freeze inconsistent x402 replies across retries. 68 SDK histories, 356 submissions and 343 edited observations. AP2 和 x402 限串行记录及模拟网络，未转移资金。 |
| [Execution requests](../PROJECTS.md#lean-eth-requests) | Electra payloads, 2,809 Reth comparisons and 34 kernel replays of encoding, production and queue histories. 从本地 EVM 日志和存储核验队列。相信记录完整、调用者可信，起始队列为空，每块一次系统调用，超额量至多 2,048。 |
| [Shuffle](../PROJECTS.md#lean-crypto-tactics) | Clang x86-64 comparison on 8,192 lane results. 证明指定 IR 交换两个八字节半区，未证明整个编译器。 |
| [ML-DSA codec](../PROJECTS.md#lean-ml-dsa-codec) | Canonical public byte round-trips at 44, 65 and 87. 633 RustCrypto comparisons. 限公开签名字节的编解码，未作签名验真。 |
| [ML-KEM encoding](../PROJECTS.md#lean-ml-kem-ntt) | Two public serializers and 75 RustCrypto records, 88,800 bytes. 对照公开 ACVP 样例，限定两到四行及 32 字节后缀的序列化。 |

## Earlier training and Web3 comparisons · 先前的训练与 Web3 对照

The following comparisons ran locally on 2026-12-29 at the earlier revisions. Each optional backend ran in its own environment. The commands and dependency versions are documented in each linked project. No funds moved and no live wallet, hosted deployment or external blockchain was used.

以下对照按当时版本分别执行。三套 CPU 环境单独安装依赖，Web3 对照只用模拟调用和本地 EVM。可选集成步骤不在默认离线套件内。

| Project | Default tests | Optional comparison | Scope |
|---|---|---|---|
| [Checkpoint Resharding](../PROJECTS.md#lean-resharding) | 14,630 small layouts and 97 damaged plans | PyTorch 2.10 CPU/Gloo, 1,516 plans and 7,687 reads matched field by field. Two writers to three readers restored 35 values. | Complete rectangular partitions, immutable source values. |
| [Sequence Packing](../PROJECTS.md#lean-seq-packing) | 511 ordered partitions and 5,621 mutations | Transformers 4.57.3 and PyTorch 2.8.0 matched 127 CPU traces, with attention and loss comparisons including gradients. | Full unpadded next-token supervision. No GPU execution guarantee. |
| [LoRA](../PROJECTS.md#lean-lora) | 160 exact rational cases, 480 mutated claims and seven generated certificates | PEFT 0.22.0 reproduced four projections. For one FP16 probe, merging first gave 6144, the separate branch gave 6148 and exact arithmetic gave 6147. | Fixed bias, evaluation mode. The exact proof does not assume floating-point reassociation. |
| [Wallet Calls](../PROJECTS.md#lean-wallet-calls) | Eight fixtures and 1,947 generated records | viem stub with eight native traces and six two-call fallback combinations. | Host-supplied journal and upgrade evidence. |
| [ERC-7683 Intents](../PROJECTS.md#lean-erc7683) | 4,681 short event sequences and 234 numeric combinations | viem matched six fixtures and 35 ABI request/response pairs. | One order and a prefunded escrow, with externally established finality. |
| [Vaults](../PROJECTS.md#lean-erc-vaults) | 4,165 ERC-7575 histories and 20,504 calls. Rejected 48 malformed inputs and 20 modified transcripts. | 113 local EVM calls including 24 reverts. The nine-step example retained 12 units of rounding value. | External share token, direct owner exits. Fixed positive prices are needed for the cross-asset value statement. |
| [Directory](../tests/directory.cjs) | The offline checks independently recompute the two projection paths and all 256 rounding results. | Chromium verified seven viewport widths, both languages, command copying, keyboard controls, all project links and 296 displayed cases. | Display of recorded Lean results, without browser-side execution of Lean. |

## Other recorded comparisons

The observations below were recorded before the license-only commits. The earlier vault row describes ERC-7887. See the table above for ERC-7575. Project-level comparisons are scoped to the specific inputs and backends shown.

以下记录来自单独添加许可证之前的对照实验。金库旧记录针对 ERC-7887，ERC-7575 结果见上表。

| Experiment | Observation | Boundary |
|---|---|---|
| [GPT-OSS projection](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/gpt_oss.json) | Converted and recovered 16,588,800 coefficients of layer 0, expert 0. Injecting the wrong scale layout changed 236,900 bytes. The Safetensors 0.8.0 check round-tripped all six fields of the test fixture. | A single projection and a specified layout. The incorrect layout was injected locally. |
| [DLPack](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/tests/numpy_diff.py) | NumPy 2.2.3 transferred 910 capsules with 14 dtypes and 10,780 address comparisons. | Host-supplied CPU allocation bounds. Native deleter behavior is outside the proof. |
| [Deployment](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/scripts/replay_quantization.py) | Six ONNX tests passed. Stored oneDNN prefill and decode increments matched after repair under all 24 primary orders. The MLAS comparison matched 2,002 recorded rows. | Local contributions from captured traces. Runtime fusion and kernel selection depend on the backend. |
| [Routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/onnx.json) | ONNX Runtime 1.24.4 CPU with optimizations both on and off and NumPy 2.4.3 matched 40 traces, 650 tokens and 2,470 assignments. | Integer scores and supplied responses. The error box is an input assumption. |
| [GGML](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/GGML/README.md) | 2,781 finite prefixes matched the pinned generic CPU path. A separate explicit FMA variant matched 2,782. A scale sweep covered 63,488 finite binary16 encodings. | The two paths model different rounding schedules. Neither result certifies a deployed binary. |
| [Payments](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/docs/durable.md) | The SQLite comparison covered 300 histories, 4,629 steps and six process exits. The SDK replay for recovery covered 66 histories and 4,857 events. | Synthetic requests, simulated settlement, trusted log and atomic receiver-side deduplication. |
| [Vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/docs/cancellation.md) | The ERC-7887 comparison covered 4,195 histories. The local Centrifuge v3.3.0 EVM run matched 130 calls, including 42 reverts. | Zero request ID and 1:1 rates, with local substitutes for external services. |
| [AI Labs](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/tests/reference.py) | Independent Python computations matched 2,647 sample rows. The suite checked 18 guides and eight bilingual Lean snippets. | The browser replays saved examples. Each lesson states its own simplified model. |
| [Router lab](../tests/browser.cjs) | Five viewport widths and both languages passed. The browser exercised 392,448 score cases and downloaded two Lean proofs. Both compiled. Changing the claimed winner caused a rejection. | JavaScript evaluates the display formulas. The downloaded Lean file checks its concrete row independently. |

## Maintenance · 维护

After reviewing a deliberate pin change, edit [the lock](../projects.json) and [reader metadata](../factory/guide.py). Generate fresh reports before replacing any evidence. The commands assume all selected repositories are present at their clean pins. Output files and directories must be new.

审核版本变更后，更新版本锁和项目说明。先在新目录生成报告并检查差异，再替换存档。运行以下命令前，确保工作目录包含所有锁定版本且没有未提交修改。

```sh
mkdir ../next-records
python3 factory.py --root ../work check --report ../next-records/coverage.json
python3 factory.py --root ../work demo --report ../next-records/examples.json
python3 -m factory.certificates --root ../work --artifacts ../next-records/proofs --out ../next-records/certificates.json
python3 -m factory.profiles --root ../work --artifacts ../next-records/profiles --out ../next-records/profiles.json
python3 -m factory.handoff --root ../work --out ../next-records/case > ../next-records/handoff.json
python3 -m factory.gallery --root ../work --out ../next-records/gallery.json
python3 -m factory.settlement --root ../work --out ../next-records/settlement.json
python3 -m factory.exchange --root ../work --out ../next-records/exchange.json
python3 -m factory.scan --root ../work --out ../next-records/scan.json
python3 -m factory.joins Rollout --root ../work --out ../next-records/rollout.json
python3 -m factory.joins Credit --root ../work --out ../next-records/credit.json
python3 -m factory.branch --root ../work --artifacts ../next-records/branch --out ../next-records/branch.json
python3 -m factory.implementation --root ../work --evm-envelope --out ../next-records/implementation.json
python3 ../work/lean-reorg/scripts/bridge.py | python3 -m json.tool > ../next-records/reorg.json
```

After refreshing the [readback](READBACK.md) and [controlled inputs](VARIANTS.md), rerun `python3 -m factory.derivations --root ../work --out ../next-records/derivations.json`. Review the resulting changes before replacing [the proof path report](derivations.json). Check the corresponding source, premises and limitations before updating the [bilingual notes](../factory/derivations/reviews.json). The directory generator checks the revision and certificate digest on every entry.

更新[读回实验](READBACK.zh-CN.md)与[派生输入](VARIANTS.zh-CN.md)后，运行 `python3 -m factory.derivations --root ../work --out ../next-records/derivations.json`。审核差异后再替换[证明路径记录](derivations.json)。修改[双语审阅说明](../factory/derivations/reviews.json)之前，逐项核对源码、前提和适用范围。目录生成器会核对每项的版本与证书摘要。

Also regenerate the [optional producer report](SOURCES.md) when changing any of its pins. After installing the reviewed JSON files in `evidence/`, run the following from the hub. The two Node checks use `playwright-core` and a local Chromium executable specified by `CHROMIUM`. Pass `--previews` to the directory check to refresh the optional offline guide previews linked from the home pages. The PyYAML check inspects all 15 workflow files across the 38 repositories locally. Only manual dispatch is enabled.

涉及[复采](SOURCES.md)的版本有变更时也要重新生成该报告。将审核过的十四份离线报告及复采 JSON 文件放入 `evidence/` 后，以下命令可重建并核验文档、库链接和浏览器交互。浏览器测试依赖 `playwright-core` 和 `CHROMIUM` 指定的可执行程序。黄页测试加 `--previews` 可更新首页链接指向的离线黄页预览图。PyYAML 在本地核对 38 个仓库的 15 份工作流，确认只有手动触发入口。

```sh
python3 -m factory.catalog
python3 -m factory.render
./scripts/check.sh
python3 -m factory.validate_tree ../work --yaml
node tests/directory.cjs
node tests/browser.cjs
# Optional, after building the proof reader · 生成证书阅读页后可选
node tests/reader.cjs ../verified
```
