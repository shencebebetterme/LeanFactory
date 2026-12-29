#!/usr/bin/env bash
# Compile the joined proofs against the four locally built libraries.
# An optional second argument names a directory of generated certificates.
set -euo pipefail
if (( $# > 2 )); then echo "usage: scripts/bridge.sh [PARENT [CERTIFICATES]]" >&2; exit 2; fi
here=$(cd -- "$(dirname -- "$0")/.." && pwd)
root=$(cd -- "${1:-"$here/.."}" && pwd)
if (( $# == 2 )); then records=$(cd -- "$2" && pwd); fi
cd -- "$here"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export LEAN_PATH="$scratch"
for project in lean-deployment-audit lean-moe lean-model-conversion lean-dlpack; do
    LEAN_PATH+=":$root/$project/.lake/build/lib/lean"
done

compile_example() {
    lean -DwarningAsError=true --root="$1" -o "$scratch/$2.olean" "$1/$2.lean"
}
modules=(Handoff Bridge Batch Checkpoint)
for example in "${modules[@]}"; do compile_example examples "$example"; done
if (( $# == 2 )); then
    for item in Addresses Mismatch Split Dispatch; do
        compile_example "$records" "$item"
        modules+=("$item")
    done
    compile_example examples Replay
    modules+=(Replay)
    lean -DwarningAsError=true --run examples/Emit.lean "$records/fields"
fi

# Check every theorem (including generated private helpers) and replay the modules.
wanted=$(printf '\x60%s, ' "${modules[@]}")
last=${modules[${#modules[@]}-1]}
sed -e "s/^-- IMPORTS$/import $last/" -e "s/-- MODULES/${wanted%, }/" \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean"
leanchecker -v "${modules[@]}"
