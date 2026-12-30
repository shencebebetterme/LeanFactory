#!/usr/bin/env bash
# Offline verification of the industrial projects. Only the clone step needs network access.
set -euo pipefail
if (( $# < 1 || $# > 2 )) || [[ ${2:---https} != --https && ${2:-} != --local ]]; then
    echo "Usage: scripts/reproduce-industrial.sh FRESH_OUTPUT_DIR [--https|--local]" >&2
    exit 2
fi
jobs=${JOBS:-2}
if ! [[ $jobs =~ ^[1-9][0-9]*$ ]]; then echo "Use a positive JOBS count" >&2; exit 2; fi
mkdir -- "$1"
out=$(cd -- "$1" && pwd)
cd -- "$(dirname -- "$0")/.."
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-4}" OPENBLAS_NUM_THREADS=1 PYTHONOPTIMIZE=0
root="$out/work"
if [[ ${2:-} == --local ]]; then
    root=$(cd .. && pwd)
else
    python3 factory.py --root "$root" --jobs "$jobs" clone --https industrial
fi

python3 factory.py list industrial > "$out/pins.txt"
names=()
labels=()
while read -r group name commit; do
    [[ $name == lean-* && -n $group && -n $commit ]]
    names+=("$name")
    labels+=("${name#lean-}")
done < "$out/pins.txt"
(( ${#names[@]} > 0 ))
factory=(python3 factory.py --root "$root" --jobs "$jobs")
"${factory[@]}" check industrial --report "$out/coverage.json"
"${factory[@]}" demo industrial --report "$out/examples.json"
"${factory[@]}" certify industrial --artifacts "$out/proofs" --report "$out/certificates.json"
"${factory[@]}" crosscheck industrial --report "$out/crosscheck.json"

python3 -BS scripts/check_intake.py --root "$root" --jobs "$jobs" | tee "$out/intake.log"
python3 -BS -m factory.exports --root "$root" --out "$out/exports"
python3 -BS -m factory.iceberg_grid --root "$root" --jobs "$jobs" --out "$out/iceberg"
python3 -m factory.readback --root "$root" --jobs "$jobs" --check --out "$out/readback" "${labels[@]}"
python3 -BS -m factory.recompute --readback "$out/readback" --check --out "$out/recompute.json" "${labels[@]}"
python3 -m factory.derivations --root "$root" --jobs "$jobs" --check --out "$out/derivations.json" "${names[@]}"
for name in Rollout Credit; do
    python3 -m factory.joins "$name" --root "$root" --artifacts "$out/$name" --out "$out/$name.json"
    cmp "evidence/${name,,}.json" "$out/$name.json"
done
"${factory[@]}" suite industrial --logs "$out/suites"
echo "Industrial checks passed in ${#names[@]} projects. Evidence and logs are in $out"
