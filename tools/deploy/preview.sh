#!/bin/bash
# Preview deploy for gating. Prints the preview URL. Does not touch production.
set -u
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
# 15 Dec 2026: this was an npx cache path that no longer exists, so the script cd'd into the
# tree, ran nothing, and printed no URL - a preview that silently did not happen. wrangler
# lives in /tmp/wr and pages_deploy.sh already points there; override with WR if it moves.
WR="${WR:-/tmp/wr/node_modules/.bin/wrangler}"
[ -x "$WR" ] || { echo "PREVIEW REFUSED: no wrangler at $WR" >&2; exit 2; }
HERE="$(cd "$(dirname "$0")" && pwd)"   # absolute before the cd below, or fpr.sh resolves inside the tree
cd "$MIRROR" || exit 1
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
URL=$("$WR" pages deploy . --project-name=mye-med --branch gate --commit-dirty=true 2>&1 | grep -oE 'https://[a-z0-9]+\.mye-med\.pages\.dev' | head -1)
[ -n "$URL" ] || { echo "PREVIEW FAILED: wrangler printed no URL" >&2; exit 3; }
# gate_run.sh refuses without this file, and nothing wrote it: the pipeline had a step whose
# only output was a file no script created, so the supported route could not be walked at all
# on 15 Dec 2026. The value is fpr.sh's whole line, because that is what pages_deploy compares
# the verdict against.
python3 - "$URL" "$(bash "$HERE/fpr.sh")" <<'JSON'
import json, sys
json.dump({"url": sys.argv[1], "fingerprint": sys.argv[2]}, open("/tmp/preview-fingerprint.json", "w"))
JSON
echo "$URL"
