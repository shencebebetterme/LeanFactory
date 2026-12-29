#!/usr/bin/env bash
# Replace one valid dispatch certificate with another. The joint check must
# reject it specifically at the checkpoint table, even though the grid passes.
set -euo pipefail
if (( $# != 2 )); then
    echo "Usage: scripts/substitute.sh PARENT CASE" >&2
    exit 2
fi
root=$(cd -- "$1" && pwd)
records=$(cd -- "$2" && pwd)
cd -- "$(dirname -- "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cp "$records"/{Mismatch,Split,Addresses}.lean "$scratch/"
(
    cd -- "$root/lean-moe-routing"
    .lake/build/bin/moe --emit-lean "$records/Unobserved.json" > "$scratch/Dispatch.lean"
    lake env lean -DwarningAsError=true "$scratch/Dispatch.lean" > "$scratch/separate.log"
)
if ./scripts/bridge.sh "$root" "$scratch" > "$scratch/joint.log" 2>&1; then
    echo 'Unexpected acceptance of a substituted response table' >&2
    exit 1
fi
if ! grep -Fq 'aligned Captured.values = true' "$scratch/joint.log" ||
   ! grep -Fq 'is false' "$scratch/joint.log" ||
   [[ $(grep -c 'error:' "$scratch/joint.log") != 1 ]]; then
    cat "$scratch/joint.log" >&2
    exit 1
fi
echo 'The substitute certificate passed alone and failed the checkpoint comparison.'
