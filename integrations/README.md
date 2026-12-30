# From checkpoint bytes and wallet receipts to effects

[中文](README.zh-CN.md) · [Project directory](../README.md) · [Machine-readable results](../evidence/implementation.json)

**[Review a deployment](ACCEPTANCE.md)** using the [model serving](serving/README.md), [Iceberg](iceberg/README.md) or [CCTP and merchant](rpc/README.md) adapters. See [review history](REGISTRY.md) to prevent conflicts across batches. The two earlier training and wallet studies follow.

Two independent records can each pass a checker and still disagree about the same operation. These experiments use small synthetic inputs with real implementations. Both include an executable rejection and a theorem about the check that rejected it.

## Replay the saved evidence

From the portfolio root, use Git, Bash, Python 3.11 or newer, a C compiler and [Lean 4.35.0](../lean-toolchain). Choose a fresh report path. Only the first line needs GitHub access once the toolchain is installed.

```sh
python3 factory.py --root ../work clone --https replay
python3 factory.py --root ../work demo replay
python3 -m factory.implementation --root ../work --out ../replayed.json
cmp evidence/implementation.json ../replayed.json
```

The [driver](../scripts/implementation.sh) compiles the joint proofs, generates four Lean modules from the captured data, audits the nine default modules and rechecks them sequentially with `leanchecker`. The [runner](../factory/implementation.py) also invokes the six project CLIs at their pinned commits, checks the expected failures, compares measured arrays and records SHA-256 digests. The replay needs no model downloads, Python ML packages, JavaScript dependencies or blockchain access.

## Which adapter was restored?

A and B have the same base weights, rank 2 and scale 3/2. Only A's first adapter factor at row 0, column 2 differs from B's. This changes **14 of the merged head's 64 weights**. Both heads agree on the supplied probe `[1, -2, 0, 1]`. With `[0, 0, 1, 0]` their first logits are **−17/32** and **19/32**. The [concrete proof](../examples/ResumeCases.lean) checks both results in the kernel.

1. [PEFT](https://huggingface.co/docs/peft/en/developer_guides/checkpoint) saves each adapter and merges it into a linear projection. [Hub serialization](https://huggingface.co/docs/huggingface_hub/v1.6.0/en/package_reference/serialization) writes an index and two safetensors shards. The separate SafeTensors and Reshard tools check the index. [PyTorch DCP](https://docs.pytorch.org/docs/2.10/distributed.checkpoint.html) restores the head by rows on two CPU ranks and replicates the final normalization vector. The loader skips the integer step marker. The capture contains 68 distinct tensor elements and 72 observations per checkpoint.
2. [TRL](https://huggingface.co/docs/trl/v0.26.2/en/sft_trainer) packs five examples. We check attention support, shifted labels and both supervision masks. A tiny Llama reads the restored head and normalization vector. A separate, unmerged PEFT branch reads hidden states from individually evaluated examples. The [independent calculation](../factory/observed.py) recomputes logits and mean cross entropy at the seven active positions.
3. A second batch has four microbatches and **2, 4, 3, 0** active targets. Two fresh Gloo ranks each read their own restored words and gather the head. They run two accumulation steps, scaling each local sum by **2/9** before DDP averaging. We compare all 12 parameter gradients per head with individual examples and reconstruct the output gradient from the saved hidden states and the derivative of mean cross entropy.

| CPU measurement | A | B |
|---|---:|---:|
| Mean loss, first batch | 3.1209476 | 3.9842644 |
| Largest PEFT vs Llama logit difference | 2.38e−7 | 4.10e−7 |
| Mean loss, second batch | 2.8694501 | 3.7616284 |
| Largest DDP vs individual gradient difference | 2.98e−8 | 5.96e−8 |

[ResumeSFT](../examples/ResumeSFT.lean) finds the owner of each weight, reads the observed word on that rank and interprets finite binary32 as an exact rational. The binding test compares **every** coefficient with the nominated adapter's checked merge. Both crossed pairs fail even though the independent merge, copy and packing checks pass. Two further controls flip a rank bit or substitute a candidate matrix. [CheckResume](../examples/CheckResume.lean) executes the proved predicate.

The exact result assumes the same deterministic causal encoder and per-event score. It covers rational contributions, including a gradient coordinate supplied as a score. Floating-point agreement within `2e-6` is an observation. There is no proof of autograd, attention kernels, parsing, the entire model, optimizer continuation or training randomness. The model has one layer, one attention head, four hidden features, vocabulary size 16 and eager CPU attention. Only the head and final norm come from DCP.

## Did the beneficiary receive 1000 units?

[The fixture contracts](wallet/Profile.sol) implement one [ERC-7683](https://ercs.ethereum.org/ERCS/erc-7683) resolver profile, an [OpenZeppelin Multicall](https://github.com/OpenZeppelin/openzeppelin-contracts/blob/v5.6.1/contracts/utils/Multicall.sol) gateway and a test ERC-20 token. [viem](https://viem.sh/docs/actions/wallet/sendCalls) sends two requests to the pinned project's local EIP-1193 adapter. It submits a single atomic transaction. We capture status 100 then 200, the mined receipt and the call trace. Operations 0 and 1 generate three logs with owners `[0, 1, 1]`.

| Destination run | Requested | Received | Remaining allowance | Delivery check |
|---|---:|---:|---:|---|
| [Gateway](wallet/fixtures/full.json) | 1000 | 1000 | 0 | Accept |
| [ShortGateway](wallet/fixtures/short.json) | 1000 | 999 | 1 | Reject |

Two separate local worlds have different code at the same address. The same signed test transaction has the same hash and different block hashes. Both receipts report success. The prior calldata check matches request 1 in both. [EvmLink](../examples/EvmLink.lean) requires the successful nested `transferFrom` at that exact index and a single matching delivery-token log in the receipt. [EvmCases](../examples/EvmCases.lean) embeds parsed constructor values. The kernel verifies that both wallet transcripts report confirmation, the typed order history closes the escrow and no index rescues the short delivery. The kernel also checks both ABI encodings. Both records match the same call and transaction hash. [CheckEvm](../examples/CheckEvm.lean) evaluates the complete EVM and ABI checks on the saved data. Four additional **synthetic** edits change the nested amount, event amount, event owner or only the tracer log.

Only the full result is relayed to a separate local origin chain. Its Solidity resolver returns the same 3840 bytes as the independent viem fixture. The [order](wallet/fixtures/order.json) pays 101 and refunds 9 from an escrow of 110. [Origin logs](wallet/fixtures/origin.json) and [destination balances](wallet/fixtures/destination.json) are checked independently. Pairing the short run with the successful order is a negative test. We never settle that run.

The profile assumes an honest recorder, trusted relay, token behavior and finality. Neither [EIP-5792](https://eips.ethereum.org/EIPS/eip-5792) nor ERC-7683 requires this particular gateway or effect policy. The test harness injects runtime code at fixed addresses with `anvil_setCode`. All chains use local IPC, ephemeral accounts, zero fees and synthetic units. No public node, real asset, bridge or external wallet is used.

### Full confirmations and a one-byte control

[EvmEnvelope.delivery](../examples/EvmEnvelope.lean) has no hypotheses. The default replay checks both confirmations, the 324-byte request and the entire 3,840-byte response. The reader slices the observed return value using the ABI field widths, checks that joining the pieces recovers the original string and embeds their literal characters. Lean compares every piece to the expected encoding, then lifts that equality to the joined string. The wallet and order verifiers also regenerate standalone certificates from the three original JSON files. Parsing and RPC capture remain trusted.

Use `--evm-envelope` to change only the final byte in a temporary copy. Parsing must succeed and the kernel proof of the chunks must fail. The full reproduction runs this control. The nine-module report stays identical.

```sh
python3 -m factory.implementation --root ../work --evm-envelope --out ../envelope.json
cmp evidence/implementation.json ../envelope.json
```

## Recapture the data

See [local setup](SETUP.md) for the optional Python and Node environments. The [CPU exporter](training/cpu_capture.py), [two-rank test](training/ddp.py) and [Anvil exporter](wallet/capture.mjs) write into fresh directories. Saved evidence stays intact.
