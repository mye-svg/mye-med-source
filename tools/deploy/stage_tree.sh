#!/bin/bash
# Stage a deploy tree from a live tree without sharing writable files.
#
# `cp -al` is how these trees fit on a small disk, but a hardlink means an edit in the
# new tree is an edit in the old one too: writing lessons.json in a staged tree silently
# rewrote the same file in every tree it was copied from, and a deploy shipped rows that
# were never meant to go out. This breaks the link on every file a deploy is likely to
# change, so an edit lands in one tree only.
#
#   tools/deploy/stage_tree.sh /tmp/current-live /tmp/next
set -eu
SRC="${1:?usage: stage_tree.sh <src-tree> <new-tree>}"
DST="${2:?usage: stage_tree.sh <src-tree> <new-tree>}"
[ -d "$SRC" ] || { echo "stage_tree: $SRC is not a directory"; exit 13; }
rm -rf "$DST"
cp -al "$SRC" "$DST"
cd "$DST"
broken=0
break_link() {
  [ -f "$1" ] || return 0
  [ "$(stat -c %h "$1")" -gt 1 ] || return 0
  cp -p "$1" "$1.stage-tmp" && mv -f "$1.stage-tmp" "$1" && broken=$((broken+1))
}
for f in lessons.json version.json version.json.sig version.json.pub \
         version.json.rsa.sig version.json.rsa.pub _headers _routes.json \
         index.html sw.js data/*.json packs/index/*.json; do
  break_link "$f"
done
if [ -d functions ]; then
  while IFS= read -r f; do break_link "$f"; done < <(find functions -type f)
fi
echo "stage_tree: $DST staged from $SRC, $broken hardlink(s) broken"
left=$(find . -maxdepth 2 -type f -newer "$SRC" -name '*.json' 2>/dev/null | head -0; stat -c %h lessons.json 2>/dev/null || echo 0)
[ "${left:-0}" -le 1 ] || echo "stage_tree: WARNING lessons.json still has $left links"
