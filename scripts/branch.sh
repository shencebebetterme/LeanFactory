#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$1" && pwd)
scratch=$(cd -- "$2" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export LEAN_PATH="$scratch:$root/lean-reorg/.lake/build/lib/lean:$root/lean-wallet-calls/.lake/build/lib/lean"
lean --trust=0 -s64000 -DwarningAsError=true --root="$scratch" -o "$scratch/BranchCases.olean" "$scratch/BranchCases.lean"
lean --trust=0 -s64000 -DwarningAsError=true --root=examples -o "$scratch/Branch.olean" examples/Branch.lean
sed -e 's/^-- IMPORTS$/import Branch/' -e 's/-- MODULES/`BranchCases, `Branch/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean --trust=0 -DwarningAsError=true "$scratch/Audit.lean"
leanchecker BranchCases Branch
