#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$1" && pwd)
scratch=$(cd -- "$2" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export LEAN_PATH="$scratch:$root/lean-collectives/.lake/build/lib/lean:$root/lean-moe-routing/.lake/build/lib/lean"
lean -DwarningAsError=true --root="$scratch" -o "$scratch/ExpertCase.olean" "$scratch/ExpertCase.lean"
lean -DwarningAsError=true --root=examples -o "$scratch/Exchange.olean" examples/Exchange.lean
sed -e 's/^-- IMPORTS$/import Exchange/' -e 's/-- MODULES/`ExpertCase, `Exchange/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean"
leanchecker ExpertCase Exchange
