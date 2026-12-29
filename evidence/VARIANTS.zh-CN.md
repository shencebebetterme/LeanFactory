# 一份拒绝证书究竟推翻了什么

[English](VARIANTS.md) · [证明记录](variants.json) · [框架对照](measurements.json) · [独立读回](READBACK.zh-CN.md) · [原始案例](COMPARISONS.md)

假定训练中断前后保存的状态完全一致，两支记录也逐项相同。现在把两支记录最后一次学习率衰减同时删掉。恢复训练的等价定理还成立吗？

在这个例子里，**仍然成立**。Lean 核对了三个事实。初始检查点满足恢复条件，从这里开始执行相同确定性运算可以得到相同结果，提供的后续记录却违反了另一项一致性要求。用 PyTorch 的 StepLR 在 CPU 上重新执行，可以定位到漏掉的那次衰减。

## 分别核对三个问题

八条已有命令各增加四份接受样本、四份拒绝样本。64 份新输入由锁定的实采记录推导，并逐一重签。下表的“原前提”和“原结论”指把该输入代入原正例的具名命题后，Lean 证明的真假。实验覆盖已有 64 条路径中的八条，路径数保持不变。

| 预期与实际命令结果 | 原前提 | 原结论 | 数量 |
|---|---|---|---:|
| 0，接受 | 真 | 真 | 32 |
| 1，拒绝证书有效 | 真 | 真 | 4 份续训记录 |
| 1，拒绝证书有效 | 假 | 真 | 3 份 KV 记录和 2 份专家记录 |
| 1，拒绝证书有效 | 假 | 假 | 23 |

例如，[专家记录的证明](../factory/variants/statements.py)只需比较部分运行字段和参考加权和。若两个位置恰好存了相同的特征，交换读取偏移之后，投影出来的字段可以保持不变。两项门控权重的错误也可以刚好抵消。逐项检查偏移和门控仍能发现问题。

## 单独复验一组

在可信的总仓目录下运行，输出位置须为新路径。第一条命令可下载锁定的子仓。后两条只需要本地 Lean 和 Python 标准库。

```sh
python3 factory.py --root .. clone lean-resharding --https
out=$(mktemp -d)
python3 -m factory.variants --root .. --out "$out/proofs" --check continuation
python3 -m factory.variants --root .. --verify "$out/proofs" continuation
```

先看 `continuation/missed-final-decay.json` 和同名的 `.lean` 文件，再在 `FactoryChanges.lean` 中查找 `Change2`。编号对应报告的 `variants` 数组，从 1 起算。编译后的命题由 `Inspect.lean` 复核。未改动的原件和证明分别是 `FactoryReplay.json` 与 `FactoryReplay.lean`。

复验全部八组可使用下面的命令。最后一条是可选的框架对照，需要按[采集说明](SOURCES.md)安装相关依赖。若 Python 环境单独存放，给最后一条补上 `--venvs "$envs"`。两个 Node 项目的依赖装在对应子仓中。

```sh
python3 factory.py --root .. clone --https lean-resharding lean-collectives lean-reorg lean-parquet \
  lean-seq-packing lean-stablehlo lean-erc-vaults lean-moe-routing
out=$(mktemp -d)
python3 -m factory.variants --root .. --jobs 2 --out "$out/proofs" --check
python3 -m factory.variants --root .. --jobs 2 --verify "$out/proofs"
python3 -m factory.variants.measure --root .. --jobs 2 --out "$out/results.json" --check
```

两条入口命令都接受下表的标签。全部核对符合预期时返回 0，包括预期拒绝的情况。核对失败返回 1。重复标签、已经存在的输出路径等参数错误返回 2。失败时可能留下部分文件，仅应采纳成功生成的完整报告。[标准复现](README.md)与离线证明 ZIP 覆盖原路径。这里的两份补充报告单独生成和验证。

## 框架对照覆盖的内容

第一列链接到输入构造程序，最后一列说明实测方法及边界。

| 标签 | 受控变化 | 本地对照及边界 |
|---|---|---|
| [continuation](../factory/variants/continuation.py) | 移动检查点、调整参数组编号或重新分片。两支历史同时出错，涉及学习率、短尾批游标、二阶矩或随机数状态。 | [PyTorch](../factory/variants/live/continuation.py) 恢复模型、AdamW 和 StepLR。每对相同的历史只重放一次，合计 14 步、46 个样本、32 次分片更新。单进程内各逻辑 rank 共用一次反传，未重做 DCP 加载与跨进程通信。 |
| [overlap](../factory/variants/overlap.py) | 保留组内载荷，改变等待、提交顺序或句柄。两个环形等待均无可行的严格完成顺序。 | [CPU Gloo](../factory/variants/live/overlap.py) 按安全顺序各重放一次六组共享载荷，核对 24 份逐进程输出。另在离线模型中枚举 84,960 个候选顺序。首次超时等待按阻塞处理，未执行死锁次序或预测真实超时。 |
| [receipt-window](../factory/variants/receipt_window.py) | 修改主题、复用旧结果，或占用已被过滤的日志索引。八组计数都吻合。 | [进程内 Ganache](../factory/variants/live/receipt_window.mjs) 重放两条本地分支。`hidden-collision` 的过滤结果逐条相同，未过滤扫描才暴露区块全局索引冲突。另列原收据中的编号差异。分支选择与最终性仍由外部保证。 |
| [groups](../factory/variants/groups.py) | 保留扫描规模但更换行组，隐去空值统计，或将严格截止点移动一微秒。 | [PyArrow、DataFusion 与 DuckDB](../factory/variants/live/groups.py) 核对全表和手选行组。两份当前没有漏行的记录仍允许潜在匹配。在保持已披露统计不变的情况下替换一行，两个引擎分别新增行号 3 或 5。下文另列原生剪枝。 |
| [kv-decode](../factory/variants/kv_decode.py) | V 逆向轮转、K 重复选取、错用旧层序或读取数值相同的掩码槽位。 | [CPU Llama](../factory/variants/live/kv_decode.py) 有缓存和独立无缓存的正常运行均与 544 个记录 logit 一致。再由 PyTorch 在记录的 K/V 网格上重放改动，七份事件流仍相同。未对故障模型重新前向求值。 |
| [window](../factory/variants/window.py) | 每次只改变一个有符号起点区间。两个端点都正确时，内部位置仍可能错误。 | [JAX 与 StableHLO](../factory/variants/live/window.py) 重新导出四张图，进行 80 次 XLA CPU、解释器与来源地址枚举的对照。20 组起点中有 6 组来源不同，其中 4 组的数值完全相等。限这些图和区间。 |
| [custody](../factory/variants/custody.py) | 拼接两轮已结清的记录，把一次正额退款提前。四对样本的最终余额和日志多重集均相同。 | [ethers](../factory/variants/live/custody.mjs) 解码并重新编码 448 条事件，在 336 步的每一步重建 12 项读数，发现四处中途超付。信任角色、起始余额和日志采集，未重跑合约字节码。 |
| [workers](../factory/variants/workers.py) | 变更偏移、特征、隐藏激活或门控权重。所有最终合并值保持不变。 | [PyTorch CPU 与双进程 Gloo](../factory/variants/live/workers.py) 核对 54 个任务和 30 个 token 的合并结果，并用记录的输入重放 24 次 AllToAll。通信和局部计算分别测试。 |

两份 `twins` 样本的全表结果均为 `[3, 9, 10, 16]`。手选计划分别得到全表结果和 `[3, 16]`。另用 DataFusion 55.0.0 直接查询真实 Parquet 文件，两次都得到 `[9, 10, 16]`。单独执行扫描叶节点时，读取的行组都是 `[3, 4, 5]`。变体证书核对指定的手选计划与全表记录。[原生剪枝案例](COMPARISONS.md)有单独的实采记录。

## 输入、测量与证明怎样对应

1. [生成器](../factory/variants/__init__.py)将每份原件与锁定的 Git 对象和复采摘要核对。新 JSON 值必须与本命令的全部原件和其他变体不同。用局部不变量或参考计算预判验收结果。
2. [复验程序](../factory/variants/runner.py)对每组原件和八个变体重新签发、验证证书。在隔离目录中逐份用 `lean --trust=0` 和 `leanchecker` 复验新证明。[联合模块](../factory/variants/proof.py)将新记录代入原件编译后的命题。[第二次检查](../factory/variants/probe.lean.in)核对记录、命题正反方向和正向见证的使用。续训还单独核对历史测量条件。
3. 八个 9 × 9 矩阵共 648 次配对。576 次错配全部返回 2。另做 576 次保留正确输入摘要的证书正文互换，复验程序全部拒绝。改动后的证明只交给 CLI。`--verify` 从可信输入重建，按字节对照整个目录，不执行待核对的文件。
4. [实测程序](../factory/variants/measure.py)重新生成输入并签发证书，将两者的摘要与证明报告核对。测量报告按命令与样本标签逐项列出。对照只覆盖表中列出的观测，未验证采集器、数值内核或 RPC 服务的一般正确性，也不能认证外部数据来源。
