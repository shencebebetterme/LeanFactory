#!/usr/bin/env bash
# Use the built libraries in WORKSPACE. Input file paths are relative to the caller.
set -euo pipefail
if (( $# < 3 || $# % 2 == 0 )); then
  echo 'usage: scripts/settlement.sh WORKSPACE WALLET ORDER [WALLET ORDER ...]' >&2
  exit 2
fi
root=$(cd -- "$1" && pwd)
shift
hub=$(cd -- "$(dirname -- "$0")/.." && pwd)
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export LEAN_PATH="$scratch:$root/lean-wallet-calls/.lake/build/lib/lean:$root/lean-erc7683/.lake/build/lib/lean"
lean -DwarningAsError=true --root="$hub/examples" -o "$scratch/SettlementLink.olean" "$hub/examples/SettlementLink.lean"
sed -e 's/^-- IMPORTS$/import SettlementLink/' -e 's/-- MODULES/`SettlementLink/' \
  "$hub/factory/audit.lean.in" > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean" >&2
leanchecker SettlementLink >&2
lean -DwarningAsError=true --run "$hub/examples/CompareRecords.lean" "$@"
