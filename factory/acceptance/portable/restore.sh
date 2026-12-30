#!/usr/bin/env bash
set -euo pipefail
if (( $# != 1 )); then
    echo 'Usage: bash restore.sh NEW_WORKSPACE' >&2
    exit 2
fi
kit=$(cd -- "$(dirname -- "$0")" && pwd)
(cd -- "$kit" && sha256sum --quiet -c SHA256SUMS)
mkdir -- "$1"
root=$(cd -- "$1" && pwd)
n=0
while read -r name rev; do
    [[ $name =~ ^(LeanFactory|lean-[a-z0-9-]+)$ && $rev =~ ^[a-f0-9]{40}$ ]]
    dest="$root/$name"
    git init --quiet --initial-branch=main -- "$dest"
    git -C "$dest" fetch --no-tags --quiet "$kit/bundles/$name.bundle" HEAD
    [[ $(git -C "$dest" rev-parse --verify FETCH_HEAD) == "$rev" ]]
    git -C "$dest" checkout --quiet -b main FETCH_HEAD
    [[ -z $(git -C "$dest" status --porcelain) ]]
    printf 'OK  %s  %s\n' "$name" "$rev"
    n=$((n + 1))
done < "$kit/commits.txt"
(( n == 6 ))
echo "Restored six Git checkouts in $root"
echo "Run the included review with bash \"$kit/replay.sh\" \"$root\""
