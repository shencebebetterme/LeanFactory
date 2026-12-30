# Which evidence does the theorem use?

[中文](DERIVATIONS.zh-CN.md) · [Premises by project](PREMISES.md) · [All 163 results](derivations.json) · [Input readback](READBACK.md) · [Changing the input](VARIANTS.md)

A witness can appear in a proof without contributing to its result. In [the small examples](../tests/derivations/FactoryReplay.lean), `pairSelect` builds a pair containing a use of the library rule, then returns the other member. `pairLive` returns the first member. Both prove the same true equality and pass the kernel. Only the second proof uses the registered witness to obtain the result.

## Follow one cache record

Run these commands in the trusted hub. Use Git, Python 3.11 or newer with assertions enabled, and the [pinned Lean toolchain](../lean-toolchain) with Lake and `leanchecker`. The clone command reuses only clean checkouts at the locked revisions.

```sh
python3 factory.py --root .. clone lean-seq-packing --https
python3 -S -m factory.derivations --root .. --check lean-seq-packing
```

Find `kv-decode/R1` in the output. The input is `examples/kv/swap.json`. Its bytes and the freshly issued Lean source each have a digest. The compiled `KVReplay.result` applies `Packing.KV.decode_equivalence` to the recorded sample and `KVReplay.checked`.

- `rulePath` is `/@2`. The theorem heads an application with two arguments.
- `witnessPaths` contains `/Packing.KV.decode_equivalence[2:2]`. The second argument supplies the proof. Positions start at one and include implicit arguments. `/λ` descends into a function body.
- `kv-decode/R15` uses the same theorem with a different input. Its `location` is the generator label `masked-twin`. The next recording, R16, fails the routing check. Its [readback and original conclusion](RECOMPUTE.md) can still be checked separately.

## Check the whole directory

```sh
python3 factory.py --root .. --jobs 4 clone --https
out=$(mktemp -d)
python3 -S -m factory.derivations --root .. --jobs 4 --check --out "$out/routes.json"
cmp evidence/derivations.json "$out/routes.json"
```

The [runner](../factory/derivations/runner.py) builds the selected projects, [regenerates each input and certificate](../factory/derivations/sources.py) and runs its verifier. It compiles the emitted source with `--trust=0`, checks axiom dependencies, inspects the compiled terms and runs `leanchecker`. The statement, witness and library rule are checked against the existing certificate and profile reports. With `--check`, the full key set and each selected entry must match [the published record](derivations.json). The command accepts one or more project names and defaults to all 37. Omit `--out` to print JSON. A file must be new. Exit 0 means the requested checks passed, 1 means a check or data operation failed, and 2 indicates invalid use.

There are 178 ordered input references across 163 results. The [37 primary cases](certificates.json) and [16 other individual cases](profiles.json) contribute 53. The [206 records](readback.json) for 37 paired commands contribute 110 more, retaining their original R numbers. The other 96 records exercise refusal paths and lack this successful command's proof structure. They remain in the readback experiment. Of the 163 entries here, 162 issued with exit 0. The wallet case `viem-blocked` issued evidence of a policy refusal with exit 1. All 163 verifiers exited 0.

| Compiled form | Count | What the auditor follows |
| --- | ---: | --- |
| `application` | 150 | The rule consumes the witness at a parameter of the required type. The applied rule gives the declared result. |
| `conjunct` | 4 | The first part of the wallet result contains this application. Other witness references are also recorded. |
| `rewrite` | 3 | An observed output replaces a computation. Check the equality, its direction, the predicate, the instantiated rule and the public target. |
| `decomposition` | 2 | Both Qwen results unpack a rule into three equalities. Check each rewrite at its own position before the closed arithmetic step. |
| `equivalence` | 1 | The witness establishes the left side of an equivalence. Use the forward implication. |
| `projection` | 1 | Apply the right component of that implication's result to four arguments. |
| `membership` | 1 | Obtain the checked property for a member of a recorded list and use it in the rule. |
| `existential` | 1 | Pass the decoded value and its equation to the rule and return the same value and equation. |

## Review limits

The [structural checks](../factory/derivations/route.lean.in) supplement [premise and dependency checks](../factory/certificate.lean.in). A new proof shape can require review even if the kernel accepts it. The path list reports occurrences in the inspected term after local reductions. In particular, the wallet check follows the first conjunct. Listing more occurrences does not establish that every one is necessary. Inspection of helper bodies is [bounded](../factory/clean.lean.in). This procedure cannot decide arbitrary logical implication, consistency of every hypothesis or semantic dependence on every input field.

The [regression tests](../tests/test_derivations.py) include unused conditional branches, discarded pair members, ignored higher-order arguments and declarations whose observed value occurs only in an unselected branch. Keeping the digest and checking the declared types provide separate safeguards. The runner executes trusted project code and assumes the recorded events, extraction and interpretation are faithful within each project's stated scope. The examples establish properties of those inputs. Framework behavior on other executions needs separate evidence.
