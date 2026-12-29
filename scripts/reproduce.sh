#!/usr/bin/env bash
# Rebuild the evidence and run the eight local project suites.
# Refuse to overwrite earlier evidence, even if that run was interrupted.
set -euo pipefail
if (( $# < 1 || $# > 2 )) || [[ ${2:-} != "" && $2 != "--https" && $2 != "--local" ]]; then
    echo "Usage: scripts/reproduce.sh FRESH_OUTPUT_DIR [--https|--local]" >&2
    exit 2
fi
mkdir -- "$1"
out=$(cd -- "$1" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
export PYTHONOPTIMIZE=0
./scripts/check.sh
if [[ ${2:-} == --local ]]; then
    root=$(cd .. && pwd)
else
    root="$out/work"
    opts=()
    if [[ ${2:-} == --https ]]; then opts+=(--https); fi
    python3 factory.py --root "$root" clone "${opts[@]}"
fi
python3 factory.py --root "$root" check --report "$out/coverage.json"
python3 -m factory.validate_tree "$root"
cmp evidence/coverage.json "$out/coverage.json"
python3 -m factory.handoff --root "$root" --out "$out/case" > "$out/handoff.json"
cmp evidence/handoff.json "$out/case/report.json"
cmp "$out/handoff.json" "$out/case/report.json"
echo 'The joint proof and both evidence files match.'
./scripts/substitute.sh "$root" "$out/case"
python3 factory.py list new extended > "$out/suites.txt"
while read -r group project revision; do
    echo "Checking $group project $project"
    if ! (cd -- "$root/$project" && ./scripts/check.sh) > "$out/$project.log" 2>&1; then
        tail -n 35 "$out/$project.log" >&2
        exit 1
    fi
    test "$(git -C "$root/$project" rev-parse HEAD)" = "$revision"
    test -z "$(git -C "$root/$project" status --porcelain)"
done < "$out/suites.txt"
echo "All local suites passed. Evidence and logs are in $out"
