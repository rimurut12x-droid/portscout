#!/usr/bin/env bash
# Shallow-clone the qnx-ports forks used by `portscout bench`.
# Usage: scripts/fetch-forks.sh train|holdout <dest-dir>
set -euo pipefail
set_name="${1:?train or holdout}"; dest="${2:?destination directory}"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$dest"
while read -r repo; do
  [ -z "$repo" ] && continue
  [ -d "$dest/$repo" ] && continue
  git clone -q --depth 1 "https://github.com/qnx-ports/$repo" "$dest/$repo" || echo "skip $repo"
done < "$here/forks-$set_name.txt"
