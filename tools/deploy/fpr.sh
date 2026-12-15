#!/bin/bash
# One fingerprint of the deploy tree: sorted relative paths, each file's sha256, hashed once.
# It records what was gated; it decides nothing.
# node_modules is build tooling that happens to live in the deploy tree, and wrangler
# rewrites node_modules/.cache/wrangler/pages.json on every deploy - a fingerprint that a
# deploy changes by itself describes the deploy, not the content. Excluded as a directory.
# 15 Dec 2026: hashing 16,426 files one at a time took 57 s, which is most of what pushed
# gate_run.sh past the two-minute limit. Eight hashers in parallel with the same lines, sorted
# back into path order before the final hash, gives the identical digest.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/mirror.conf"
TREE="${MYE_MIRROR:-$MYE_MIRROR_DEFAULT}"
cd "$TREE" || { echo "FPR: tree $TREE missing" >&2; exit 1; }
LIST="$(mktemp)"; LINES="$(mktemp)"
trap 'rm -f "$LIST" "$LINES"' EXIT
find . -path ./node_modules -prune -o -path ./.wrangler -prune -o -type f -printf '%P\n' | LC_ALL=C sort > "$LIST"
N=$(wc -l < "$LIST")
tr '\n' '\0' < "$LIST" | xargs -0 -r -P 8 -n 32 sha256sum -- 2>/dev/null > "$LINES"
LC_ALL=C sort -k2 "$LINES" | sha256sum | cut -d' ' -f1 > /tmp/.fpr-hash
FPR=$(cat /tmp/.fpr-hash)
printf '%s | %s files hashed | node_modules excluded (build tooling, not deploy content)\n' "$FPR" "$N"
