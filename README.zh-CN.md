# Lean Portfolio

[English](README.md) · [项目索引](PROJECTS.md) · [联合证明](examples/README.zh-CN.md) · [审计记录](evidence/README.md) · [方向取舍与相邻工作](DIRECTIONS.zh-CN.md)

**一个字节能改变专家路由吗？** 输入为 `[255,255,127,0]` 时，配对计算中的 16 位饱和让两个专家同分。把第三个字节加一，配对路径就改选专家 1，参考计算仍选专家 0。仿射输出从 **488.34375** 变成 **−719.4375**。

在本地浏览器打开 [index.html](index.html)，切换“同分”和“反超”即可看到变化。调节任意四个字节后，点击“下载 Lean 证明”，用 Lean 4.35.0 执行 `lean RouterCase.lean`。页面离线可用，下载的文件独立证明路由与修复。[四仓库联测](examples/README.zh-CN.md) 还核对专家输出和分发记录。

[![参考、配对和拆分修复的得分与选中专家](lab/route-zh.png)](examples/README.zh-CN.md)

## 本批项目

总仓库锁定了 16 个独立项目。[项目索引](PROJECTS.md) 里的仓库名指向本次实际验证的提交，短提交号指向代表性证明或指南。每个项目可以单独构建和测试。

| 项目 | 在对应仓库运行 `lake build` 后试一试 |
|---|---|
| [模型转换](https://github.com/shencebebetterme/lean-mxfp4-convert) | `python3 examples/one_bit.py --out "$(mktemp -d)"` 演示一次点积漏掉的权重字节差异。 |
| [DLPack](https://github.com/shencebebetterme/lean-dlpack) | `.lake/build/bin/dlpack-check examples/square.json` 找出地址合法但转置错误的读操作，预期退出码为 1。 |
| [部署审计](https://github.com/shencebebetterme/lean-quant-audit) | `./lean-audit verify examples/fanout.json examples/fanout.repaired.json` 核对 U8 × S8 修复后的文件。 |
| [MoE](https://github.com/shencebebetterme/lean-moe-routing) | `lake exe moe examples/tie.json` 求出整数分数扰动下保证无丢弃的最小统一容量。 |
| [AI Labs](https://github.com/shencebebetterme/lean-ai-labs) | `lake exe academy --zh` 跑八个独立实验。每课配有一般性证明、反例、练习和解答。 |
| [微缩放](https://github.com/shencebebetterme/lean-microscaling) | `.lake/build/bin/mx demo ggml` 查看通用 CPU 内核模型中 MXFP4 × Q8_0 的逐块舍入。 |
| [智能体支付](https://github.com/shencebebetterme/lean-agent-payments) | `lake exe payments examples/durable.json` 复现并发结算中确认丢失后的恢复。 |
| [金库标准](https://github.com/shencebebetterme/lean-erc-vaults) | `lake exe vault examples/cancellation.json` 查看 ERC-7887 撤销期间继续履约时的领取与退款。 |

## 从空目录复现

需要 Git、Bash、可用于 Lake 可执行文件的 C 编译器、Python 3.11 以上、[锁定版本的 Lean](lean-toolchain) 和相应 GitHub 仓库的读取权限。在总仓库根目录运行以下命令，输出目录须为新目录。

```sh
./scripts/reproduce.sh ../proof-run
```

脚本通过 SSH 克隆项目，构建并审计全部库，逐字节核对两份报告，再运行上表的八套本地测试。可加 `--https` 使用 HTTPS 凭证，或用 `--local` 复用已有的同级仓库。外部后端的可选对照步骤见各仓库的说明。全程无需启动 GitHub 工作流。

只复现路由实验时可以使用[四仓库命令](examples/README.zh-CN.md#复现)。仅证明哪些输入会发生分歧时，运行 `lean examples/Handoff.lean` 即可。

## 只检查选中的项目

```sh
python3 factory.py list
python3 factory.py --root ../work clone lean-apache-arrow lean-stablehlo
python3 factory.py --root ../work check lean-apache-arrow lean-stablehlo
```

`new`、`extended`、`existing` 分别选中[版本锁](projects.json)里的新仓库、本批扩展和其他项目。省略名称则选择全部项目。工作目录默认是总仓库的父目录。克隆命令保留已有目录，版本不一致时会报错。请只对可信代码运行检查。

- `check` 要求工作区干净、提交与版本锁一致，并在每个仓库执行 `lake build`。开发时可用 `check --working-tree` 检查已跟踪文件的改动，新库文件需要先暂存。
- 子命令前可加 `--jobs 3` 指定同时构建的项目数，每个项目默认使用四个 Lean 线程。
- `check --report results.json` 将通过和失败的结果写入新文件。只要有项目失败，命令就返回非零状态。
- `./scripts/check.sh` 在临时仓库测试总控工具，覆盖未完成证明、额外公理、缺失导入、未提交修改和版本不一致等拒绝场景。
- 主动更新实验记录后，可用 `python3 -m factory.catalog` 和 `python3 -m factory.render` 重新生成索引与离线页面。[浏览器测试](tests/browser.cjs) 需要 Node.js、playwright-core 和环境变量 `CHROMIUM` 指定的浏览器。安装 PyYAML 后，可用 `python3 -m factory.validate_tree ../work --yaml` 检查更新仓库的工作流只含手动触发。

## 如何理解数字

[统一审计](factory/audit.lean.in) 导入当前集合使用的平铺 Lake 库中的已跟踪模块。它逐一定理检查传递公理依赖，涵盖私有及自动生成的引理。只允许 `propext`、`Classical.choice` 和 `Quot.sound`。项目自建的公理或缺失的模块会让检查失败。独立命令行程序、测试、示例、Academy 演示入口和外置依赖不计入总数。部分单仓审计另计命令行模块。

[联测报告](evidence/handoff.json) 单独记录九个 Lean 模块的重放。定理声明数量无法代表标准覆盖率。模型假设、数据来源、外部对照及证明边界见各仓库说明。
