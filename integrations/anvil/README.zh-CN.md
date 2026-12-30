# 在两条本地 Anvil 链上对账 CCTP 到款

[English](README.md) · [RPC 采集](../rpc/README.zh-CN.md) · [入账规则](../credit/README.zh-CN.md) · [实采结果](fixture/expected-live.json)

两张同价订单逆序到账。SQLite 记账程序如果只看付款人和金额，就会给两张订单各记 1.000000，却把交易归属记反。两份期末余额表**逐字相同**。这个演练验证 Lean 能否识别每张订单对应的收款地址和事件，只放行正确流水。

实采模式在两个新启动的 Anvil 节点上运行现有的 `integrations.rpc.reconcile --live --bulk --canonical`，还会在读取历史余额时切换目标链分支。仓库已附原生区块头、交易、回执、代币读取结果、模拟 Iris 响应和 SQLite 导出，可重新生成证明。

## 离线重放

在主仓根目录运行。使用 Python 3.11 或更高版本、Git、[指定版本的 Lean 和 Lake](../../lean-toolchain)，以及可信工作区内[锁定版本的两个子仓](../../projects.json)。新工作区可先用 `python3 -BS -m factory.acceptance setup credit --root ..` 获取并构建。准备好后无需联网、npm 或 Anvil。

```sh
set -eu
work=$(mktemp -d)
python3 -BS -m unittest -v integrations.anvil.test
python3 -BS -m integrations.anvil --recorded --root .. --out "$work/offline"
python3 -BS -m factory.acceptance batch "$work/offline/accepted/plan.json" \
  --root .. --verify "$work/offline/accepted/review"
```

单元测试检查原生数据重放、块内回执顺序、余额对应的区块哈希、订单归属和只读范围。演练命令重新执行两次完整核验及 Lean 检查。两种预期判定和输入比对都符合要求时，演练命令退出 0。每次使用新的输出目录。

## 重新部署和采集

实采模式使用 Linux x86-64、Node 22.14 或更高版本，以及 `lean-cctp` 中固定版本的 Circle 源码。下面的准备步骤会下载依赖，已有环境可复用。安装器按[固定摘要](install.py)核验 npm 官方压缩包和 Anvil 1.7.1 可执行文件。宿主机 glibc 低于 2.35 时，加 `--compat`，通过 `ar` 从固定 Debian 软件包提取私有加载器、libc 和 libm，系统库保持原样。

```sh
set -eu
work=$(mktemp -d)
(cd ../lean-cctp && npm ci --ignore-scripts --no-audit --no-fund && npm run fetch)
python3 -BS -m integrations.anvil.install --out "$work/tools" --compat
python3 -BS -m integrations.anvil --live --root .. --tools "$work/tools" --out "$work/live"
cmp integrations/anvil/fixture/expected-live.json "$work/live/summary.json"
```

省略 `--tools` 时，程序会尝试复用 `lean-wallet-calls/integration/evm/node_modules` 中经过同样校验的文件。演练忽略已有 RPC 配置，启动两条独立的 Shanghai 测试链，链 ID 固定为 31336 和 31337，无远端分叉，预生成账户数为零。时间戳固定，按提交顺序手动出块，节点仅监听 `127.0.0.1` 临时端口。

程序核对 Unix 套接字对端的进程号、用户、客户端版本、链 ID 和创世状态后，所有写入均走这条私有连接。仅在本机模拟公开测试地址的发送方，燃料余额由测试节点生成，无需钱包、真实资金或私钥。请在可信隔离主机上运行，本机其他进程也能访问 Anvil 自身的回环监听端口。正常退出和捕获异常时程序都会终止两个子进程。

## 采集选项与覆盖范围

`integrations.rpc.reconcile` 和[第二观察方](../corroborate/README.zh-CN.md)可以分别选择两个选项。本演练的两次 HTTP 核验总是同时启用它们。

* 两端都支持用区块哈希和 `requireCanonical=true` 指定历史 `eth_call` 时可加 `--canonical`，省略时按高度读取历史状态。只能读取最新状态的节点无法完成整段历史采集。
* 目标链节点的 `eth_getBlockReceipts` 能按交易顺序返回非空块的全部回执，且响应在采集器大小限制内时可加 `--bulk`，省略时逐笔获取。源链仍读取选定交易的回执。
* 不支持相应请求时采集会停止，不自动切换模式。在固定分支上，演练还通过私有 IPC 执行四种组合，逐项比对源链、目标链和商户观察。`summary.json` 的 HTTP 计数不包含这些独立对照查询。

| 测试 | 订单绑定 | 节点覆盖范围 |
|---|---|---|
| 本次 Anvil 部署及[归档](fixture/credit) | 普通 `depositForBurn`，模拟 Iris 关联源交易和目标链完整 nonce | Anvil 实测四种读取组合。两次 HTTP 核验和三种故障场景均启用两个选项 |
| [Hook 样例](../credit/sample) | `depositForBurnWithHook` 携带八字节订单号 | 文件重放四种组合 |
| [普通样例](../credit/sample-iris) | 普通销毁和 Iris 归档 | 文件重放四种组合 |

安装依赖后可用 `python3 -BS -m integrations.rpc.check --root .. --live` 跑 Ganache 上的 Hook 和普通销毁，按高度读取并逐笔取回执。此处的 Anvil 部署只覆盖普通销毁。[通用采集器](../rpc/README.zh-CN.md)还支持用 `--deployment` 提供单独审批的普通销毁关联。本演练不生成真实签名，也未测试任意 Hook 载荷。

桥侧与商户侧用不同方法读取**同一个目标链节点**。结果相同只说明同一来源的观察得到一致处理。重复启动两组 Anvil 也共享软件、配置和测试向量。生产核对请让[独立的提供方](../corroborate/README.zh-CN.md)使用相同的已审批订单、区块范围和账务记录。重放两遍样例无法建立来源独立性。

## 观察结果

[编译脚本](compile.mjs)使用 Solidity 0.7.6 构建 Circle CCTP V2 合约 `4061786a`，用 Solidity 0.6.12 构建 FiatTokenV2_2 合约 `405efc10`，包括代理及链接的 SignatureChecker。演练核对部署地址、运行时代码指纹、跨链路由、铸币权限、精度、历史供应量和余额。两条链的代币地址相同，付款标识中必须保留链 ID。

* 源链区块 24 的两笔无 Hook `depositForBurn` 共销毁 2,000,027 个最小单位。目标链使用已有公开测试签名逆序执行 `receiveMessage`。Iris 模拟响应由真实交易调用数据和 `MessageSent` 日志生成，不访问公共 Iris 服务。
* 目标链区块 21 有两笔授权与两笔接收交易交错出现，区块 22 还有一笔授权，区块 23 为空。两次 `eth_getBlockReceipts` 共采集 5 笔回执、13 条日志，桥侧只选取两笔接收交易。SQLite 程序通过独立的 `eth_getLogs` 查询取得转账数据。
* 每次核验的采集器发送 10 次带 EIP-1898 `blockHash` 和 `requireCanonical=true` 的 `eth_call`。其中两次读取代币精度，八次读取两个受益地址在锚点和其后三个区块上的余额。另有独立读取总量和手续费账户的对照。`summary.json` 目标链余额依次对应 4101、4102 和手续费账户。

| 订单 | 目标链交易序号 | 块内日志序号 | 销毁 | 手续费 | 净入账 |
|---|---:|---:|---:|---:|---:|
| 4102 | 1 | 2 | 1,000,000 | 0 | 1,000,000 |
| 4101 | 3 | 7 | 1,000,027 | 27 | 1,000,000 |

| 案例 | 对账退出码 | 核验结果 |
|---|---:|---|
| 正确流水 | 0 | 两笔入账，双方共有回执完全匹配 |
| 只按金额分配 | 1 | 订单意图、链数据和余额相同。Lean 反驳商户流水，无入账标识 |
| 删掉一笔无关授权的回执 | 2 | 保留两笔铸币回执，整块数量与区块头不符 |
| 在读取余额前回滚并重挖 | 2 | 旧哈希请求收到 Anvil 错误 `-32001`，新分支同一高度的总供应量为零 |
| 重组后重试 | 3 | 原交易回执消失，等待补证 |

后三项只在实采时执行，均不生成可放行的核验目录。缺回执故障由只读 HTTP 适配器注入。分支切换使用本机节点实际执行的 `evm_snapshot` 和 `evm_revert`。正常查询和被中断的历史读取都原样转给 Anvil，保留请求中的规范块哈希。

## 查阅证据与适用边界

`request/` 保存两份账务导出、交易选择和模拟 Iris 归档。可在 `accepted/` 和 `amount-only/` 中查阅 `collection.json`、`inputs/credit`、`review/report.html` 及 `review/cases/credit/result.json`。两份核验输入只有 `merchant/journal.csv` 不同。实采模式还会比对归档输入、[合约指纹](fixture/deployed.json)及汇总结果。若只复验一个成功案例，可直接将 `integrations/anvil/fixture/credit` 交给[入账核验器](../credit/README.zh-CN.md)。

本演练验证所给观察和账务记录的一致性。它依赖可信的本机环境、编译器、节点、测试签名及账务导出。这里的重组使 Anvil 丢弃了旧区块。节点保留旁支的情况、公链共识、Iris 可用性、生产最终性和其他供应商行为均超出该样例范围。后续重组需要重新核验，跨批次防重还需要[持久化历史](../REGISTRY.md)。
