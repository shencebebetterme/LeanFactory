#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
python3 -m unittest discover -s tests -v
lean -DwarningAsError=true --root=examples examples/Handoff.lean
