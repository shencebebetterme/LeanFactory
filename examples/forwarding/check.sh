#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 || (${3:-} != "" && ${3:-} != --live) ]]; then
    echo "Usage: $0 CCTP_ROOT LEDGER_ROOT [--live]" >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
python3 -E -B -S "$here/forward.py" "$1" "$2" "$work/offline" --recorded "$here/records"
diff -ru "$here/records" "$work/offline"
if [[ ${3:-} == --live ]]; then
    python3 -E -B -S "$here/forward.py" "$1" "$2" "$work/live"
    diff -ru "$here/records" "$work/live"
fi
