#!/bin/bash
# Preview deploy for gating. Prints the preview URL. Does not touch production.
set -u
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
# 15 Dec 2026: this was an npx cache path that no longer exists, so the script cd'd into the
# tree, ran nothing, and printed no URL - a preview that silently did not happen. wrangler
# lives in /tmp/wr and pages_deploy.sh already points there; override with WR if it moves.
WR="${WR:-/tmp/wr/node_modules/.bin/wrangler}"
[ -x "$WR" ] || { echo "PREVIEW REFUSED: no wrangler at $WR" >&2; exit 2; }
cd "$MIRROR" || exit 1
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
"$WR" pages deploy . --project-name=mye-med --branch gate --commit-dirty=true 2>&1 | grep -oE 'https://[a-z0-9]+\.mye-med\.pages\.dev' | head -1
