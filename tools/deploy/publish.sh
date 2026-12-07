#!/bin/bash
# Step 2 of the publish pipeline. Publishes to production ONLY if a fresh PASS
# verdict exists for exactly this content. Separate command from gate_run.sh - never chain.
#   usage: tools/deploy/publish.sh [check|deploy]
set -u
MODE="${1:-deploy}"
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
WR=/home/sandbox/.npm/_npx/c943b712072b77c4/node_modules/.bin/wrangler
cd "$MIRROR" || { echo "PUBLISH REFUSED: mirror $MIRROR missing"; exit 13; }
FPR=$( { cat version.json sw.js index.html practical/data.json; cat practical/d/*.json; } | md5sum | cut -d' ' -f1)
if [ ! -f "$VERDICT" ]; then echo "PUBLISH REFUSED: no gate verdict file"; exit 10; fi
PASS=$(python3 -c "import json;print('yes' if json.load(open('$VERDICT')).get('pass') else 'no')")
VFPR=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('fingerprint',''))")
VURL=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('url',''))")
if [ "$PASS" != "yes" ]; then echo "PUBLISH REFUSED: gate verdict is FAIL (gated $VURL)"; exit 11; fi
if [ "$VFPR" != "$FPR" ]; then echo "PUBLISH REFUSED: content changed since the gate ran (gated $VFPR, now $FPR)"; exit 12; fi
echo "PUBLISH ALLOWED: gate PASS on $VURL, fingerprint $FPR"
[ "$MODE" = "check" ] && exit 0
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
mv "$VERDICT" "$VERDICT.used.$(date +%s)"
"$WR" pages deploy . --project-name=mye-med --branch main --commit-dirty=true
