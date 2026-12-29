#!/usr/bin/env bash
# Compile the joint proof, audit all local theorems, then emit the reader tables.
set -euo pipefail
if (( $# != 1 )); then echo 'usage: scripts/training.sh WORKSPACE' >&2; exit 2; fi
root=$(cd -- "$1" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export LEAN_PATH="$scratch"
for name in lean-resharding lean-seq-packing lean-lora lean-wallet-calls lean-quantization lean-stablehlo; do
    LEAN_PATH+=":$root/$name/.lake/build/lib/lean"
done
for name in Training TrainingCase; do
    lean -DwarningAsError=true --root=examples -o "$scratch/$name.olean" "examples/$name.lean"
done
sed -e 's/^-- IMPORTS$/import TrainingCase/' -e 's/-- MODULES/`Training, `TrainingCase/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean"
leanchecker Training TrainingCase
lean -DwarningAsError=true --run examples/EmitDirectory.lean "$root/lean-wallet-calls/examples/atomic.json"
