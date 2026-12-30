# 为普通 CCTP 销毁订单留存 Circle 查询响应

[English](README.md) · [联合入账核验](../credit/README.zh-CN.md) · [跨链证明](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.zh-CN.md)

采集器保留商户订单与源链销毁交易的对应关系，以及一次或多次 [Circle 消息查询](https://developers.circle.com/api-reference/cctp/all/get-messages-v2)，生成联合入账案例的 `iris/` 输入。它不执行签名、铸币、重签或支付。**采集完整不能单独作为入账依据。** 跨链验证器还需把同一次响应的消息和证明字节与目标链实际交易输入逐字节对齐，并核验两端回执。

## 离线复验

在 LeanFactory 根目录使用 Python 3.11+。下面的示例不会连接 Circle。

```sh
set -eu
d=integrations/iris/sample
out=$(mktemp -d)
python3 -BS -m integrations.iris "$d/registration.json" "$d/orders.json" "$out/iris" \
  --archive "$d/curl" > "$out/report.json"
python3 -BS -m integrations.iris "$d/registration.json" "$d/orders.json" "$out/iris" \
  --archive "$d/curl" --verify > "$out/review.json"
cmp "$out/report.json" "$out/review.json"
```

输出目录中只有 `registration.json`、`orders.json` 和 `responses/{manifest.json,001.json,...}`。两个商户文件与各响应正文保留原始字节。清单按采集顺序记录请求路径、HTTP 状态、来源和每次轮询的文件编号。标准输出的报告包括文件长度、SHA-256 和数量统计。报告与原始存档放在联合入账输入目录**之外**。离线 `--verify` 从原始留档重建整个目录，再逐文件比对。

| 退出码 | 结论 | 文件处理 |
|---:|---|---|
| 0 | 当前历史中每笔订单末次观察均已完成 | 已保存或核对存档，尚未作出付款判断 |
| 3 | 某笔订单尚无观察，或末次结果为 HTTP 404、空消息数组、`pending` 或 `pending_confirmations` | 保留待定证据，暂缓入账 |
| 2 | 数据格式异常、链不匹配、记录冲突、HTTP 状态不支持、传输失败或复验不符 | 无可用的新存档，不改原始输入 |

输出位置必须原先不存在，父目录需已存在。若要保留重签历史，传入 `--previous PREVIOUS/iris`，输出到另一个新目录。早前商户输入的字节与本次必须完全相同，采集来源也必须一致。新增轮询按顺序追加，包括待定结果。请保留旧的完整响应，因为重签后返回的字节可能与已经上链的交易不同。

## 商户输入和范围

使用独立留存、没有 `links` 的[部署登记](sample/registration.json)和[商户订单](sample/orders.json)。每笔订单须有原始 32 字节源交易哈希。登记订单时保存订单号、付款人、收款人、费用上限、应收净额、目的链 ID 和代币。金额使用六位小数代币的最小单位整数。不能根据到达次序或金额相同反推订单。

每批支持同一路由的 1–16 笔不同的直接 `depositForBurn` 交易，最多 64 次轮询，响应存档总计不超过 4 MiB。两个商户文件各不超过 4 MiB。JSON 使用 UTF-8、唯一键和整数。拒绝软链接和特殊文件。完成的查询要有源交易哈希和唯一一条 V2 消息。[采集检查](model.py)将原生 376 字节与登记的域、消息合约、代币、订单约定、完整 nonce 和响应中的解码字段核对。禁止跨交易复用 nonce、在单次响应中混入多笔销毁或在不同重签版本中修改原始意图及已收费用。允许终局性、到期高度及签名字节变化。

[显式链映射](model.py)使用 [Circle 域表](https://developers.circle.com/crosschain-transfers/supported-blockchains)及 [EVM 链 ID 表](https://developers.circle.com/pq-registry/references/supported-blockchains)。例如域 0 到 6 在主网对应链 1 到 8453，在测试网对应 11155111 到 84532。混用环境或未登记组合会在发出请求之前失败。Arbitrum、EDGE 和 Plume 的[到期检查使用 L1 高度](https://developers.circle.com/cctp/references/technical-guide)，这里不支持它们作为目的链。部署方仍需独立核对合约地址和高度语义。

## 导入 curl 原始留档

单独目录里放连续编号的 `001.body`、`001.meta`、`002.body`、`002.meta` 等。正文直接保存原始 JSON。每条元数据使用 [curl write-out](https://everything.curl.dev/usingcurl/verbose/writeout.html) 输出，依次记录请求方法、实际 HTTPS URL、状态码、重定向次数，用制表符分隔。仅允许 GET 方法、单个完整交易哈希、规范十进制源域、200 或 404 状态和零次重定向。真实服务只允许下文两个主机名。`--archive` 从不访问留档中的 URL，也可直接接收含清单的原生 `responses/` 目录。

下面的可选命令**会向 Circle 测试网发送源域和交易哈希**。只使用自行核对过且获授权的测试网记录。先从登记表设置 `DOMAIN` 和 `BURN_HASH`。后续每次轮询使用一个新编号。

```sh
umask 077
mkdir raw
curl -q --silent --show-error --proto '=https' --max-time 15 \
  --output raw/001.body \
  --write-out '%{method}\\t%{url_effective}\\t%{http_code}\\t%{num_redirects}\\n' \
  "https://iris-api-sandbox.circle.com/v2/messages/${DOMAIN:?}?transactionHash=${BURN_HASH:?}" > raw/001.meta
```

## 显式联网

只在获准向 Circle 提交源域和源交易哈希时使用 `--live`。从[官方主机](https://developers.circle.com/cctp/references/technical-guide)中选择一个，测试网用 `iris-api-sandbox.circle.com`，主网用 `iris-api.circle.com`。

```sh
python3 -BS -m integrations.iris registration.json orders.json CASE/iris --live iris-api-sandbox.circle.com
```

联网模式为每笔订单构造一次独立的 HTTPS GET 请求，使用 443 端口、证书及主机名校验、15 秒套接字超时和 256 KiB 响应上限。禁用重定向，不接收自定义 URL、额外参数、凭证或代理配置，不在后台轮询。不发送商户文件、金额或收款地址。遇到 429 等不支持的状态会终止本次采集。排查后使用新目录重新运行。

## 交接与验证

把采集目录放到 `CASE/iris`，与独立导出的 `bridge/`、`merchant/` 并列，然后按[联合入账说明](../credit/README.zh-CN.md)核验。如需生成 `bridge/deployment.json`，调用相邻仓的[离线验证器](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.zh-CN.md)，依次提供两份商户输入、源链和目的链导出、桥侧入账记录以及 `CASE/iris/responses`。只使用退出码为 0 时生成的部署文件。证明目录单独留存。

```sh
python3 -BS -m unittest -v integrations.iris.test_capture
python3 -BS -m integrations.iris.check --cctp ../lean-cctp --ledger ../lean-stablecoin-ledger
```

第二条命令在临时目录构建受信任仓库的副本并实际运行 Lean 证明。只检查桥侧时可以省去 `--ledger`。样例来自[本地 Circle 和 FiatTokenV2_2 合约演练](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/iris)。HTTP 存档是模拟的，`synthetic-local` 标签只允许离线链 31336 到 31337 的样例使用。传输测试使用本地回环 HTTP 服务，只在测试中替换连接工厂。它没有验证公网 TLS 连通性或真实 Circle 响应。测试还演示了格式完整、但使用另一笔付款签名字节的存档会被下游证明拒绝。商户原始记录、请求来源、观察顺序、RPC 数据真实性、签名真实性和链终局性仍需外部保证。
