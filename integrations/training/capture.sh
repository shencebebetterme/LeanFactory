#!/usr/bin/env bash
# Recreate in a fresh directory without replacing any fixture.
set -euo pipefail
if (( $# != 5 )); then echo "usage: capture.sh ROOT PEFT_PY DCP_PY TRL_PY FRESH_OUTPUT" >&2; exit 2; fi
script=$(cd -- "$(dirname -- "$0")" && pwd)/cpu_capture.py
mkdir -- "$5"
"$2" "$script" adapters "$1" "$5"
"$3" "$script" storage "$1" "$5"
"$4" "$script" llama "$1" "$5"
"$4" "$(dirname -- "$script")/ddp.py" "$1" "$5"
"$2" "$script" separate "$1" "$5"
