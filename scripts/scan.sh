#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$1" && pwd)
scratch=$(cd -- "$2" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export LEAN_PATH="$scratch:$root/lean-parquet/.lake/build/lib/lean:$root/lean-apache-arrow/.lake/build/lib/lean"
lean --trust=0 -s64000 -DwarningAsError=true --root="$scratch" -o "$scratch/ScanCases.olean" "$scratch/ScanCases.lean"
lean --trust=0 -s64000 -DwarningAsError=true --root=examples -o "$scratch/Scan.olean" examples/Scan.lean
sed -e 's/^-- IMPORTS$/import Scan/' -e 's/-- MODULES/`ScanCases, `Scan/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean --trust=0 -DwarningAsError=true "$scratch/Audit.lean"
leanchecker ScanCases Scan
