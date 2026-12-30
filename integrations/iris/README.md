# Archive Circle GET responses for direct CCTP burns

[中文](README.zh-CN.md) · [Joint credit check](../credit/README.md) · [Bridge proof](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.md)

Preserve the merchant's order-to-burn mapping and one or more [Circle message queries](https://developers.circle.com/api-reference/cctp/all/get-messages-v2). This collector produces the `iris/` input of a merchant credit case. It performs no signing, minting, re-attestation or payment. **A complete capture alone does not authorize a credit.** The bridge verifier compares each message and its own attestation with the actual destination calldata and checks the receipts.

## Offline replay

Run from the LeanFactory root with Python 3.11+. The following example never contacts Circle.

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

The output has exactly `registration.json`, `orders.json` and `responses/{manifest.json,001.json,...}`. The two merchant files and response bodies retain their original bytes. The manifest preserves request order, path, HTTP status and origin, assigning one numbered file per poll. Keep stdout and the raw archive **outside** the credit input. The report gives byte lengths, SHA-256 hashes and counts. Offline `--verify` regenerates the tree and compares all files.

| Exit | Meaning | Files |
|---:|---|---|
| 0 | Every order has a complete latest observation in the supplied history. | Capture published or verified. No payment decision. |
| 3 | An order has no observation, or its last result was HTTP 404, an empty array, `pending` or `pending_confirmations`. | Pending evidence retained. Do not release credit. |
| 2 | Malformed data, wrong chain, inconsistent observations, unsupported HTTP response, transport failure or verification mismatch. | No usable new capture. Existing inputs are untouched. |

Output requires a fresh location with an existing parent directory. To preserve re-attestation history, pass `--previous PREVIOUS/iris` and choose a new output directory. The earlier merchant records must match byte for byte and origins must agree. New polls are appended in order, even if pending. Retain earlier complete responses because a later response can differ from the pair actually mined.

## Merchant inputs and scope

Use independently retained [registration.json](sample/registration.json) without `links` and [orders.json](sample/orders.json). The collector obtains each original 32-byte source transaction hash from the merchant's record. Record the order ID, depositor, beneficiary, maximum fee, expected net amount, destination chain ID and token at order time. Amounts are integer six-decimal base units. Do not infer an order from arrival position or a matching amount.

One route, 1–16 distinct direct `depositForBurn` transactions, at most 64 polls and 4 MiB total response archive are supported. Each merchant file is limited to 4 MiB. The JSON must be UTF-8 with unique members and integer numbers. Avoid symlinks and special files. A completed query must carry its source hash and one V2 message. [The parser](model.py) compares the native 376-byte message with the registered domains, messengers, token, order terms, full nonce and supplied decoded fields. It rejects cross-transaction nonce reuse, multiple burns per response and changes to immutable fields or executed fees across revisions. It allows changes to finality, expiry and signature bytes.

The explicit [chain table](model.py) combines [Circle domain IDs](https://developers.circle.com/crosschain-transfers/supported-blockchains) and [EVM chain IDs](https://developers.circle.com/pq-registry/references/supported-blockchains). For example, domain 0 to 6 means chains 1 to 8453 on mainnet or 11155111 to 84532 on testnet. Mixing networks or using an unknown pair fails before any network call. Arbitrum, EDGE and Plume are excluded as destinations because [their expiry checks use L1 heights](https://developers.circle.com/cctp/references/technical-guide). A deployment owner must independently verify contract addresses and height conventions.

## Import curl recordings

Use one clean directory of consecutively numbered `001.body`, `001.meta`, `002.body`, `002.meta`, etc. Each body is unmodified JSON. Each metadata line has four tab-separated fields from [curl write-out](https://everything.curl.dev/usingcurl/verbose/writeout.html), in order, method, effective HTTPS URL, status and redirect count. Only GET, one full transaction hash, a canonical decimal source domain, status 200 or 404, and zero redirects are accepted. The only production hosts are the two listed below. `--archive` never visits a URL. It also accepts an existing native `responses/` directory containing its manifest.

The following optional example **sends a source domain and transaction hash to Circle testnet**. Use only reviewed, authorized values from your own sandbox registration. Assign `DOMAIN` and `BURN_HASH` first. Choose a new number for each subsequent poll.

```sh
umask 077
mkdir raw
curl -q --silent --show-error --proto '=https' --max-time 15 \
  --output raw/001.body \
  --write-out '%{method}\\t%{url_effective}\\t%{http_code}\\t%{num_redirects}\\n' \
  "https://iris-api-sandbox.circle.com/v2/messages/${DOMAIN:?}?transactionHash=${BURN_HASH:?}" > raw/001.meta
```

## Explicit live mode

Only use `--live` when disclosing the source domain and registered burn hashes to Circle is authorized. Choose **one** [official host](https://developers.circle.com/cctp/references/technical-guide), either `iris-api-sandbox.circle.com` for testnet or `iris-api.circle.com` for mainnet.

```sh
python3 -BS -m integrations.iris registration.json orders.json CASE/iris --live iris-api-sandbox.circle.com
```

The transport constructs one direct HTTPS GET per order on port 443 with certificate and hostname checks, a 15-second socket timeout and a 256 KiB body limit. No redirections, custom URLs, extra query parameters, credentials, proxy configuration or background polling. It does not send the merchant file, amounts or recipient addresses. HTTP 429 and other unsupported statuses stop the run. Review before retrying with a fresh directory.

## Handoff and tests

Place the captured tree at `CASE/iris` alongside the independently exported `bridge/` and `merchant/`. Follow the [credit workflow](../credit/README.md). To derive `bridge/deployment.json`, call the sibling's [offline verifier](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/docs/iris.md) with both merchant input files, the original native source, destination and journal files, then `CASE/iris/responses`. Use only the deployment emitted after exit 0. Keep verifier outputs separate.

```sh
python3 -BS -m unittest -v integrations.iris.test_capture
python3 -BS -m integrations.iris.check --cctp ../lean-cctp --ledger ../lean-stablecoin-ledger
```

The second test builds private copies of the trusted checkouts and runs the Lean proofs. Omit `--ledger` for just the bridge handoff. The fixtures reproduce [local Circle and FiatTokenV2_2 executions](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/iris). The HTTP archive is simulated. Its `synthetic-local` label is accepted only offline for the 31336 to 31337 fixture. Transport tests use an HTTP loopback server and replace the connection factory in tests only. They do not demonstrate public TLS connectivity or a genuine Circle response. The tests show that a structurally complete capture containing another payment's signature is rejected by the downstream proof. The caller remains responsible for merchant records, request provenance, order of observations, authoritative RPC data, signatures and chain finality.
