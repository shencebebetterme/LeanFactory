#!/usr/bin/env bash
set -euo pipefail
if (( $# < 1 || $# > 2 )); then
    echo 'Usage: bash replay.sh WORKSPACE [runtime|divergence|cutover|mismatch|physical|reject|waiting|sample|alternate|overlap|all]' >&2
    exit 2
fi
kit=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd -- "$1" && pwd)
(cd -- "$kit" && sha256sum --quiet -c SHA256SUMS)
cd -- "$root/LeanFactory"
[[ $(git rev-parse --verify HEAD) == "$(awk '$1=="LeanFactory"{print $2}' "$kit/commits.txt")" ]]
[[ -z $(git status --porcelain) ]]
scenario=${2:-physical}
cases=("$scenario")
if [[ $scenario == all ]]; then cases=(runtime divergence cutover mismatch physical reject waiting sample alternate overlap); fi
for name in "${cases[@]}"; do
    case $name in
      runtime|cutover|physical|sample|alternate) expected=0 ;;
      divergence|mismatch|reject|overlap) expected=1 ;;
      waiting) expected=3 ;;
      *) echo "Unknown example: $name" >&2; exit 2 ;;
    esac
    base="$kit/examples/$name"
    rc=0
    summary=$(python3 -EBS -m factory.acceptance batch "$base/sealed.json" --root "$root" \
        --expect-intent "$(sha256sum "$base/intent.json" | cut -d' ' -f1)" \
        --expect-plan "$(sha256sum "$base/sealed.json" | cut -d' ' -f1)" \
        --verify "$base/review") || rc=$?
    [[ $rc == "$expected" ]]
    python3 -EBS -c 'import json,sys
result = json.load(sys.stdin)
if result["replayed"] is not True or result["exit"] != int(sys.argv[2]):
    raise SystemExit("incomplete replay")
print(sys.argv[1], result["status"], "replayed", result["planSHA256"])' "$name" "$rc" <<< "$summary"
done
