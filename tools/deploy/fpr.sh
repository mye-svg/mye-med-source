#!/bin/bash
# One fingerprint of the deploy tree: sorted relative paths, each file's sha256,
# hashed once. It records what was gated; it decides nothing.
# node_modules is build tooling that happens to live in the deploy tree, and wrangler
# rewrites node_modules/.cache/wrangler/pages.json on every deploy - a fingerprint that a
# deploy changes by itself describes the deploy, not the content. Excluded as a directory.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/mirror.conf"
TREE="${MYE_MIRROR:-$MYE_MIRROR_DEFAULT}"
cd "$TREE" || { echo "FPR: tree $TREE missing" >&2; exit 1; }
LIST="$(mktemp)"
trap 'rm -f "$LIST"' EXIT
find . -path ./node_modules -prune -o -type f -printf '%P\n' | LC_ALL=C sort > "$LIST"
N=$(wc -l < "$LIST")
FPR=$(while IFS= read -r f; do
        printf '%s  %s\n' "$(sha256sum -- "$f" | cut -d' ' -f1)" "$f"
      done < "$LIST" | sha256sum | cut -d' ' -f1)
printf '%s | %s files hashed | node_modules excluded (build tooling, not deploy content)\n' "$FPR" "$N"
