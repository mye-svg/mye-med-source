#!/bin/bash
# Every .js file this deploy ships must parse. A truncated data/*.js or a lesson map with
# one stray comma reaches production, and the section that depends on it dies at runtime
# while the deploy reports success. On 13 Dec a lesson map with a syntax error was shipped
# for about a minute because the build step printed the error and nothing acted on it.
#
#   tools/deploy/check_js.sh --tree /tmp/msk22      (or MYE_MIRROR, default /tmp/prodD)
# Exits 22 on any parse failure.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/mirror.conf"
TREE="${MYE_MIRROR:-$MYE_MIRROR_DEFAULT}"
[ "${1:-}" = "--tree" ] && TREE="${2:?--tree needs a path}"
cd "$TREE" || { echo "CHECK_JS: tree $TREE missing"; exit 22; }
BAD=0; N=0
while IFS= read -r f; do
  N=$((N+1))
  if ! node --check "$f" >/tmp/checkjs.err 2>&1; then
    BAD=$((BAD+1))
    echo "CHECK_JS FAIL: $f -> $(head -3 /tmp/checkjs.err | tr '\n' ' ')"
  fi
done < <(find . -name '*.js' -not -path './node_modules/*' -not -path './.git/*' -not -path './paid-packs/*' | sort)
echo "CHECK_JS: $N files checked, $BAD bad"
[ "$BAD" -eq 0 ] || { echo "CHECK_JS: BLOCKED - a shipped .js file does not parse"; exit 22; }
echo "CHECK_JS: OK"
