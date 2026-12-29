#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$1" && pwd)
scratch=$(cd -- "$2" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export LEAN_PATH="$scratch:$root/lean-collectives/.lake/build/lib/lean:$root/lean-moe-routing/.lake/build/lib/lean"
lean --trust=0 -s64000 -DwarningAsError=true --root="$scratch" -o "$scratch/ExpertCase.olean" "$scratch/ExpertCase.lean"
lean --trust=0 -s64000 -DwarningAsError=true --root=examples -o "$scratch/Exchange.olean" examples/Exchange.lean
lean --trust=0 -s64000 -DwarningAsError=true --root="$scratch" -o "$scratch/WorkerCase.olean" "$scratch/WorkerCase.lean"
lean --trust=0 -s64000 -DwarningAsError=true --root=examples -o "$scratch/WorkerExchange.olean" examples/WorkerExchange.lean
sed -e 's/^-- IMPORTS$/import Exchange\nimport WorkerExchange/' -e 's/-- MODULES/`ExpertCase, `Exchange, `WorkerCase, `WorkerExchange/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean"
leanchecker ExpertCase Exchange WorkerCase WorkerExchange
