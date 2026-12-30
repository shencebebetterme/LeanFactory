#!/usr/bin/env bash
# Rebuild the evidence and run the pinned local project suites.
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
jobs=${JOBS:-2}
./scripts/check.sh
if [[ ${2:-} == --local ]]; then
    root=$(cd .. && pwd)
else
    root="$out/work"
    opts=()
    if [[ ${2:-} == --https ]]; then opts+=(--https); fi
    python3 factory.py --root "$root" --jobs "$jobs" clone "${opts[@]}"
fi
python3 factory.py --root "$root" --jobs "$jobs" check --report "$out/coverage.json"
python3 factory.py --root "$root" --jobs "$jobs" demo --report "$out/examples.json"
python3 -m factory.validate_tree "$root"
python3 -BS scripts/check_intake.py --root "$root" --jobs "$jobs"
python3 -m factory.recompute --root "$root" --check | cmp evidence/recompute.json -
echo "Recomputed the recorded observations and checked the paired edits."
cmp evidence/examples.json "$out/examples.json"
cmp evidence/coverage.json "$out/coverage.json"
python3 -m factory.certificates --root "$root" --jobs "$jobs" --artifacts "$out/certificates" --out "$out/certificates.json"
cmp evidence/certificates.json "$out/certificates.json"
python3 -m factory.profiles --root "$root" --jobs "$jobs" --artifacts "$out/profiles" --out "$out/profiles.json"
cmp evidence/profiles.json "$out/profiles.json"
python3 -m factory.derivations --root "$root" --jobs "$jobs" --check | cmp evidence/derivations.json -
echo "Rechecked 163 compiled proof routes."
python3 -m factory.handoff --root "$root" --out "$out/case" > "$out/handoff.json"
cmp evidence/handoff.json "$out/case/report.json"
cmp "$out/handoff.json" "$out/case/report.json"
python3 -m factory.gallery --root "$root" --out "$out/gallery.json"
cmp evidence/gallery.json "$out/gallery.json"
python3 -m factory.settlement --root "$root" --out "$out/settlement.json"
cmp evidence/settlement.json "$out/settlement.json"
python3 -m factory.exchange --root "$root" --out "$out/exchange.json"
cmp evidence/exchange.json "$out/exchange.json"
python3 -m factory.scan --root "$root" --out "$out/scan.json"
cmp evidence/scan.json "$out/scan.json"
for name in Rollout Credit; do
    python3 -m factory.joins "$name" --root "$root" --out "$out/${name,,}.json"
    cmp "evidence/${name,,}.json" "$out/${name,,}.json"
done
python3 -m factory.branch --root "$root" --artifacts "$out/branch" --out "$out/branch.json"
cmp evidence/branch.json "$out/branch.json"
python3 "$root/lean-reorg/scripts/bridge.py" | python3 -m json.tool > "$out/reorg.json"
cmp evidence/reorg.json "$out/reorg.json"
python3 -m factory.implementation --root "$root" --evm-envelope --out "$out/implementation.json"
cmp evidence/implementation.json "$out/implementation.json"
echo "Certificate checks, joint proofs and the fork replay passed. All fourteen records match."
./scripts/substitute.sh "$root" "$out/case"
python3 factory.py list > "$out/suites.txt"
python3 factory.py --root "$root" --jobs "$jobs" suite --logs "$out/suites"
echo "All local suites passed. Evidence and logs are in $out"
