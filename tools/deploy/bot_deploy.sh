#!/bin/bash
# Deploy the bot, then prove the money is still right. If the price check fails after the
# deploy, roll back to the version that was live before it - automatically.
#
# A gate that runs before the deploy cannot catch a deploy that breaks the prices, so this
# runs the same check after, and undoes the deploy when it fails.
#
#   tools/deploy/bot_deploy.sh            # deploy + post-check + rollback on failure
#   tools/deploy/bot_deploy.sh --dry      # show the versions and stop
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
BOT="${MYE_BOT_DIR:-/tmp/src/bot}"
WR="${MYE_WRANGLER:-/tmp/wr/node_modules/.bin/wrangler}"
TOK="$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)"
ACC="bb4e7184eb527fd010fdcb596f4d23ff"
API="https://api.cloudflare.com/client/v4/accounts/$ACC/workers/scripts/medmaster-bot"

api() { curl -s -m 25 -H "authorization: Bearer $TOK" "$@"; }

BEFORE=$(api "$API/deployments" | python3 -c "
import json,sys
d=json.load(sys.stdin)
dep=(d.get('result') or {}).get('deployments') or []
print((dep[0].get('versions') or [{}])[0].get('version_id','') if dep else '')
")
[ -n "$BEFORE" ] || { echo "BOT DEPLOY REFUSED: cannot read the live version id"; exit 30; }
echo "live version before: $BEFORE"
[ "${1:-}" = "--dry" ] && exit 0

cd "$BOT" || exit 31
export CLOUDFLARE_API_TOKEN="$TOK" CLOUDFLARE_ACCOUNT_ID="$ACC"
if ! "$WR" deploy 2>&1 | tail -4; then echo "BOT DEPLOY FAILED"; exit 32; fi

if python3 "$HERE/check_prices.py"; then
  echo "POST-CHECK OK: prices unchanged"
  exit 0
fi

echo "POST-CHECK FAILED: prices are wrong after the deploy - rolling back to $BEFORE"
api -X POST "$API/deployments" -H 'content-type: application/json' \
  -d "{\"versions\":[{\"version_id\":\"$BEFORE\",\"percentage\":100}],\"strategy\":\"percentage\"}" > /tmp/bot-rollback.json
python3 - <<'PY'
import json
try:
    d = json.load(open('/tmp/bot-rollback.json'))
    print('rollback response ok:', d.get('success'))
except Exception as e:
    print('rollback response unreadable:', e)
PY
sleep 5
if python3 "$HERE/check_prices.py"; then echo "ROLLED BACK: prices correct again on the previous version"; exit 0; fi
echo "ROLLBACK DID NOT RESTORE THE PRICES - STOP AND REPORT"; exit 33
