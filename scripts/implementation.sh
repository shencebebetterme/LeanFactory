#!/usr/bin/env bash
# Internal driver used by python3 -m factory.implementation. The two programs
# only read files and never load an RPC client or a machine learning framework.
set -euo pipefail
if (( $# < 4 || $# > 5 )) || [[ $# == 5 && $5 != --evm-envelope ]]; then
  echo 'usage: scripts/implementation.sh ROOT CASES TRAINING WALLET [--evm-envelope]' >&2
  exit 2
fi
root=$(cd -- "$1" && pwd)
cases=$(cd -- "$2" && pwd)
train=$(cd -- "$3" && pwd)
wallet=$(cd -- "$4" && pwd)
cd -- "$(dirname -- "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export LEAN_PATH="$scratch"
for lib in lean-resharding lean-seq-packing lean-lora lean-wallet-calls lean-erc7683; do
  LEAN_PATH+=":$root/$lib/.lake/build/lib/lean"
done
for name in ResumeSFT SettlementLink EvmLink; do
  lean -DwarningAsError=true --root=examples -o "$scratch/$name.olean" "examples/$name.lean"
done
# Generate separate names for the two typed records. Each CLI prints a
# single import first. Keep the rest of its definitions and proofs unchanged.
for label in A B; do
  checkpoint=expected
  if [[ $label == B ]]; then checkpoint=other; fi
  folder="$train/$checkpoint"
  {
    printf 'import Lora.Check\nimport Reshard\nnamespace %s\n' "$label"
    "$root/lean-lora/.lake/build/bin/lora" --emit-lean "$cases/$checkpoint.json" | tail -n +2
    "$root/lean-resharding/.lake/build/bin/reshard" emit-restore "$folder/restore.json" \
      "$folder/hf/model.safetensors.index.json" lm_head.weight | tail -n +2
    echo "end $label"
  } > "$scratch/Captured$label.lean"
done
"$root/lean-seq-packing/.lake/build/bin/packing" --emit-sft-lean \
  "$root/lean-seq-packing/examples/sft/trl.json" > "$scratch/CapturedBatch.lean"
"$root/lean-seq-packing/.lake/build/bin/window" --emit-lean --sft \
  "$root/lean-seq-packing/examples/sft/llama-batch.json" \
  "$root/lean-seq-packing/examples/sft/llama-window.json" > "$scratch/CapturedWindow.lean"
for name in CapturedA CapturedB CapturedBatch CapturedWindow; do
  lean -DwarningAsError=true --root="$scratch" -o "$scratch/$name.olean" "$scratch/$name.lean"
done
export LEAN_PORTFOLIO_WALLET="$wallet"
for name in ResumeCases EvmCases; do
  LEAN_NUM_THREADS=1 lean -DwarningAsError=true --root=examples -o "$scratch/$name.olean" "examples/$name.lean"
done
sed -e 's/^-- IMPORTS$/import EvmCases\nimport ResumeCases/' \
    -e 's/-- MODULES/`EvmLink, `ResumeSFT, `CapturedA, `CapturedB, `CapturedBatch, `CapturedWindow, `ResumeCases, `EvmCases/' \
    factory/audit.lean.in > "$scratch/Audit.lean"
lean -DwarningAsError=true "$scratch/Audit.lean"
# Replay the larger certificates sequentially to limit memory use.
for module in ResumeSFT SettlementLink EvmLink CapturedA CapturedB CapturedBatch CapturedWindow ResumeCases EvmCases; do
  leanchecker "$module"
done
if [[ ${5:-} == --evm-envelope ]]; then
  # The kernel expands long hex strings. Keep one proof in memory at a time.
  export LEAN_NUM_THREADS=1
  lean -DwarningAsError=true --root=examples -o "$scratch/EvmEnvelope.olean" examples/EvmEnvelope.lean
  sed -e 's/^-- IMPORTS$/import EvmEnvelope/' -e 's/-- MODULES/`EvmEnvelope/' \
      factory/audit.lean.in > "$scratch/AuditEnvelope.lean"
  lean -DwarningAsError=true "$scratch/AuditEnvelope.lean"
  leanchecker EvmEnvelope
fi
lean -DwarningAsError=true --run examples/CheckResume.lean "$root/lean-seq-packing/examples/sft/trl.json" \
  "$cases/expected.json" "$train/expected" "$cases/other.json" "$train/other" \
  "$cases/expected.json" "$train/other" "$cases/other.json" "$train/expected" \
  "$cases/expected.json" "$cases/flipped" "$cases/swapped.json" "$train/other"
lean -DwarningAsError=true --run examples/CheckEvm.lean "$wallet/order.json" \
  "$wallet/full.json" "$wallet/short.json" "$cases/argument.json" \
  "$cases/amount.json" "$cases/owner.json" "$cases/log.json"
