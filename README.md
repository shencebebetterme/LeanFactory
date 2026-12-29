# Lean Portfolio

[中文说明](README.zh-CN.md) · [Project map](PROJECTS.md) · [Joint proof](examples/README.md) · [Recorded audit](evidence/README.md) · [Related work and priorities (中文)](DIRECTIONS.zh-CN.md)

**Can a single byte reroute a token?** At input `[255,255,127,0]`, two experts tie after a pairwise 16-bit operation. Increase the third byte by one and the paired kernel chooses expert 1. The wide reference still picks expert 0. The affine output changes from **488.34375** to **−719.4375**.

Open [index.html](index.html?lang=en) locally and try the two presets. Use **Download Lean proof** to get a self-contained `RouterCase.lean` for any input. Run `lean RouterCase.lean` with Lean 4.35.0. The page works offline. The downloaded proof covers the router, and the [four-project replay](examples/README.md) checks the expert outputs and dispatch.

[![Wide, paired and repaired scores and selected experts](lab/route-en.png)](examples/README.md)

## What the projects check

This hub pins 16 independent repositories. Every name in the [project map](PROJECTS.md) opens the exact revision used for the [library audit](evidence/coverage.json). Each checkout keeps its own build, tests and documentation.

| Project | Try it after running `lake build` in that project |
|---|---|
| [Model conversion](https://github.com/shencebebetterme/lean-mxfp4-convert) | `python3 examples/one_bit.py --out "$(mktemp -d)"` shows a byte mismatch invisible to one dot product. |
| [DLPack](https://github.com/shencebebetterme/lean-dlpack) | `.lake/build/bin/dlpack-check examples/square.json` finds an in-bounds but incorrect transpose. Expected exit 1. |
| [Deployment audit](https://github.com/shencebebetterme/lean-quant-audit) | `./lean-audit verify examples/fanout.json examples/fanout.repaired.json` checks the stored U8 × S8 split. |
| [MoE](https://github.com/shencebebetterme/lean-moe-routing) | `lake exe moe examples/tie.json` finds the minimum capacity under integer score perturbations. |
| [AI Labs](https://github.com/shencebebetterme/lean-ai-labs) | `lake exe academy` runs eight independent teaching examples. Each has a theorem, a counterexample and a guided exercise. |
| [Microscaling](https://github.com/shencebebetterme/lean-microscaling) | `.lake/build/bin/mx demo ggml` traces MXFP4 × Q8_0 rounding in a generic CPU kernel model. |
| [Agent payments](https://github.com/shencebebetterme/lean-agent-payments) | `lake exe payments examples/durable.json` models a lost acknowledgement during a concurrent checkout. |
| [Vault standards](https://github.com/shencebebetterme/lean-erc-vaults) | `lake exe vault examples/cancellation.json` tracks ERC-7887 refunds and claims as cancellation races a fill. |

## Reproduce from a fresh directory

Use Git, Bash, a working C compiler for Lake executables, Python 3.11+ and the [pinned Lean toolchain](lean-toolchain). You need read access to the selected GitHub repositories. Run in this checkout.

```sh
./scripts/reproduce.sh ../proof-run
```

This creates a fresh directory, clones with SSH, checks the pinned libraries, compares both reports byte for byte and runs the eight local project suites listed above. Add `--https` for HTTPS credentials or `--local` to use existing sibling checkouts without cloning. Optional third-party integrations are documented in each project. No GitHub workflow is needed.

For just the routing experiment, use the [four-project command](examples/README.md#reproduce) or run `lean examples/Handoff.lean` for the failure set alone.

## Work on a subset

```sh
python3 factory.py list
python3 factory.py --root ../work clone lean-apache-arrow lean-stablehlo
python3 factory.py --root ../work check lean-apache-arrow lean-stablehlo
```

The selectors `new`, `extended` and `existing` choose groups in [projects.json](projects.json). Omitting selectors chooses every project. The default root is the parent of this hub. Cloning leaves existing directories alone and rejects mismatched revisions. Only run checks on code you trust.

- `check` requires a clean pinned checkout and runs `lake build`. Use `check --working-tree` for local development on tracked files. Stage new library sources before checking local edits.
- Use `--jobs 3` before the command to set parallelism. Each project defaults to four Lean workers.
- `check --report results.json` writes successes and failures to a new file. Any failed project gives a nonzero exit.
- `./scripts/check.sh` tests the hub offline, including rejection of incomplete proofs, extra axioms, missing imports, dirty trees, stale reports and mismatched revisions.
- To regenerate documentation after an intentional evidence update, run `python3 -m factory.catalog` and `python3 -m factory.render`. The [browser check](tests/browser.cjs) uses Node.js, playwright-core and a local Chromium executable specified by `CHROMIUM`. With PyYAML installed, `python3 -m factory.validate_tree ../work --yaml` additionally parses the workflows for the updated projects and checks that only manual triggers are present.

## Reading the evidence

The [audit](factory/audit.lean.in) imports tracked library modules from the flat Lake layouts in this collection. It checks the transitive axiom dependencies of every theorem in those modules, including private and generated helpers. It permits only `propext`, `Classical.choice` and `Quot.sound`. It rejects direct axiom declarations and missing modules. Standalone executables, tests, examples, Academy demo entrypoints and vendored dependencies are outside this count. Individual project audits may also count their CLI.

The [joint report](evidence/handoff.json) records a separate replay of nine modules. A theorem count measures declarations. It cannot establish how much of a standard is modeled. The proof assumptions, data provenance, optional backend comparisons and unverified boundaries are documented per project.
