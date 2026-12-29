# LeanFactory

Build isolated Lean 4 projects at fixed commits and check the axiom dependencies of their library proofs. This index uses Git, Python 3.11+ and the Lean version in [lean-toolchain](lean-toolchain). Each project keeps its original repository, documentation and tests.

## One byte changes the route

[Run an experiment across four repositories](examples/README.md) · [中文实验说明](examples/README.zh-CN.md)

At input `[255,255,128,0]`, pairwise saturation changes a top-1 router's choice from expert 0 to expert 1. The output flips sign. Lean characterizes all 65,536 failing rows of the four-byte input space for this router, proves a repair over arbitrary batches and recomputes the recorded results from MXFP4 weights. See the [joint proof](examples/Replay.lean), [replay record](evidence/handoff.json) and [library audit](evidence/coverage.json).

## Reproduce locally

From this directory, choose a new parent directory. SSH access to the selected GitHub repositories is required by default. Add `--https` to the clone command to use HTTPS credentials.

```sh
python3 factory.py list
python3 factory.py --root ../work clone lean-arrow lean-stablehlo
python3 factory.py --root ../work check lean-arrow lean-stablehlo
```

Omit the project names to select the full [lock file](projects.json). To use existing sibling checkouts omit `--root`. The clone command leaves existing directories alone and refuses revision mismatches. It does not reset, update or switch a working tree. Only run the checks on code you trust.

- `check` requires clean, pinned revisions and runs `lake build` inside each repository. Use `check --working-tree` during development to include changes to tracked files. Run `git add` on new library sources before checking local edits.
- `--jobs 2` before the command selects the number of simultaneous checkouts. Each process defaults to four Lean workers.
- `check --report results.json` saves the exact revisions and per-project result to a fresh file. A failed project causes a nonzero exit, even if other projects succeeded.
- `./scripts/check.sh` tests the runner itself against temporary local repositories, including rejection of incomplete proofs, extra axioms, missing imports and mismatched revisions.

### What the count means

The [audit](factory/audit.lean.in) imports tracked Lean library sources named by the flat Lake libraries in this collection. It checks all theorem declarations in these modules, including private and generated helpers. The transitive dependency allowlist consists of `propext`, `Classical.choice` and `Quot.sound`. It rejects direct axiom declarations and requires each listed module to be present. Standalone executables, tests, example programs, Academy demo entrypoints and vendored libraries do not contribute to the totals. A theorem count does not measure standards coverage.

The runner uses the installed Lean environment and local build cache. It does not attest the toolchain, run every external integration, or validate the fidelity of a mathematical model to a production system. See the individual project's validation instructions for independent kernel checks, backend comparisons and limitations.
