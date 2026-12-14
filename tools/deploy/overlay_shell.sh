#!/bin/bash
# Overlay the repo's production shell onto a deploy mirror, then prove the copy landed.
#
# Why: the mirror is rebuilt from the live deployment, so without this step a deploy ships the shell
# that is already live while the repo holds something else. That is how a shell change gets lost, and
# how a stale one gets shipped. After this runs, the mirror's shell is the repo's shell by
# construction, and the assertion proves it rather than assuming it.
#
# Order in the pipeline: rebuild mirror -> overlay (this) -> preview -> gate -> publish.
#
#   usage: overlay_shell.sh <mirror>            copy, then assert
#          overlay_shell.sh <mirror> --assert   assert only, change nothing
#
# Paths come from tools/deploy/live-shell.sha256. A repo file that no longer matches the manifest is
# reported as SHELL CHANGE: that is what shipping a shell edit looks like. Refresh the manifest with
# check_shell_drift.py --write after the deploy that carried the change.
#
# A path that the previous overlay put in the mirror and the manifest no longer carries is removed
# from the mirror and named here, so the deletion gate in publish.sh sees it and stops the deploy
# until the removal is approved. Nothing else in the mirror is ever touched.
set -u
MIRROR="${1:?usage: overlay_shell.sh <mirror> [--assert]}"
MODE="${2:-apply}"
MODE="${MODE#--}"
case "$MODE" in apply|assert) ;; *) echo "OVERLAY FAILED: unknown mode $MODE (apply or assert)"; exit 2 ;; esac
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
MANIFEST="$REPO/tools/deploy/live-shell.sha256"
STATE="${MYE_SHELL_STATE:-/tmp/mye/shell-overlay.json}"

[ -d "$MIRROR" ] || { echo "OVERLAY FAILED: mirror $MIRROR missing"; exit 2; }
[ -f "$MANIFEST" ] || { echo "OVERLAY FAILED: no manifest at $MANIFEST"; exit 2; }

sha() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }

fail=0
total=0
changed=0
same=0
removed=0
declare -a current=()
declare -a edits=()

while read -r hash served; do
  case "$hash" in ''|'#'*) continue ;; esac
  served="${served#/}"
  src="$REPO/$served"
  dst="$MIRROR/$served"
  total=$((total + 1))
  current+=("$served")

  if [ ! -f "$src" ]; then
    echo "OVERLAY FAILED: the repo has no $served, and the manifest names it"
    fail=1
    continue
  fi
  repo_sha=$(sha "$src")
  if [ "$repo_sha" != "$hash" ]; then
    edits+=("$served")
  fi

  if [ "$MODE" = "assert" ]; then
    if [ ! -f "$dst" ]; then
      echo "OVERLAY FAILED: $served is missing from the mirror"
      fail=1
    elif [ "$(sha "$dst")" != "$repo_sha" ]; then
      echo "OVERLAY FAILED: $served in the mirror is $(sha "$dst" | cut -c1-12), repo is $(echo "$repo_sha" | cut -c1-12)"
      fail=1
    fi
    continue
  fi

  mkdir -p "$(dirname "$dst")"
  if ! cp -f "$src" "$dst" 2>/dev/null; then
    echo "OVERLAY FAILED: could not copy $served into the mirror"
    fail=1
    continue
  fi
  if [ "$(sha "$dst")" != "$repo_sha" ]; then
    got=$(sha "$dst" 2>/dev/null)
    echo "OVERLAY FAILED: $served did not land in the mirror (copy is ${got:-not a readable file}, repo is $(echo "$repo_sha" | cut -c1-12))"
    fail=1
    continue
  fi
  if [ "$repo_sha" = "$hash" ]; then
    same=$((same + 1))
  else
    changed=$((changed + 1))
  fi
done < "$MANIFEST"

# Removals: a path the last overlay put in the mirror that the manifest no longer carries. Delete it
# so the deploy tree really reflects the repo, and let publish.sh's deletion gate name it.
if [ "$MODE" != "assert" ] && [ -f "$STATE" ]; then
  while IFS= read -r old; do
    [ -n "$old" ] || continue
    keep=0
    for now in "${current[@]}"; do [ "$now" = "$old" ] && { keep=1; break; }; done
    if [ "$keep" = "0" ] && [ -f "$MIRROR/$old" ]; then
      rm -f "$MIRROR/$old"
      echo "OVERLAY REMOVED: $old was in the mirror, the repo no longer carries it (the deletion gate must name it)"
      removed=$((removed + 1))
    fi
  done < "$STATE"
fi

if [ "$MODE" != "assert" ]; then
  mkdir -p "$(dirname "$STATE")"
  printf '%s\n' "${current[@]}" > "$STATE"
fi

for e in "${edits[@]:-}"; do
  [ -n "$e" ] && echo "SHELL CHANGE: /$e differs from the last recorded live hash"
done

if [ "$fail" != "0" ]; then
  echo "OVERLAY BLOCKED: the mirror's shell is not the repo's shell. Do not preview or publish."
  exit 1
fi

if [ "$MODE" = "assert" ]; then
  echo "OVERLAY OK: mirror shell equals repo shell ($total files)"
else
  echo "SHELL OVERLAY: $total files, $changed changed, $same unchanged, $removed removed"
fi
exit 0
