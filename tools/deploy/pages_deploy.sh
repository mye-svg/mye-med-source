#!/bin/bash
# Deploy a tree to Cloudflare Pages - the only supported way.
#
# Two things this exists to prevent:
#  1. `wrangler pages deploy <dir>` resolves functions/ from the WORKING DIRECTORY,
#     not from <dir>. Run from anywhere else and the static files deploy while every
#     proxied route (/exe, /apk, /dl, /pf) silently disappears and answers 404.
#  2. A deploy that drops a route looks like a success. So this checks the routes the
#     app depends on afterwards, and fails loudly if any of them is not answering.
#
#   usage: tools/deploy/pages_deploy.sh <tree> [project-name]
set -u
TREE="${1:?usage: pages_deploy.sh <tree> [project] [--manual]}"
PROJ="${2:-mye-med}"
MANUAL="${3:-}"
# The supported way in is publish.sh, which runs the gates before this. A manual run
# skips those gates, so it says so out loud instead of looking like a normal publish.
if [ "${MYE_PUBLISH_RUN:-}" != "1" ] && [ "$MANUAL" != "--manual" ]; then
  echo "DEPLOY REFUSED: run this through publish.sh (the gates live there)."
  echo "For a deliberate recovery deploy, pass --manual and the gates you skip are on you."
  exit 23
fi
[ "$MANUAL" = "--manual" ] && echo "MANUAL DEPLOY: publish.sh gates skipped by request; the route smoke check below still runs."
WR=/tmp/wr/node_modules/.bin/wrangler
[ -d "$TREE" ] || { echo "DEPLOY REFUSED: $TREE is not a directory"; exit 13; }
[ -d "$TREE/functions" ] || { echo "DEPLOY REFUSED: $TREE has no functions/ - every proxied route would 404"; exit 20; }
cd "$TREE" || exit 13
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/account 2>/dev/null || echo bb4e7184eb527fd010fdcb596f4d23ff)

OUT=$("$WR" pages deploy . --project-name="$PROJ" --branch main --commit-dirty=true 2>&1)
RC=$?
echo "$OUT" | tail -12
[ "$RC" = "0" ] || { echo "DEPLOY FAILED: wrangler exited $RC"; exit 19; }
if ! echo "$OUT" | grep -q "Functions bundle"; then
  echo "DEPLOY FAILED: no functions bundle was uploaded - the proxied routes (/exe /apk /dl /pf) would 404"
  exit 21
fi

# Smoke: the routes the app itself depends on, read back from the public site.
BASE="https://mye-med.pages.dev"
fail=0
probe() { # path, expected-code-regex, min-bytes, label
  local path="$1" want="$2" min="$3" label="$4" code len
  read -r code len < <(curl -s -r 0-64 -o /dev/null -w '%{http_code} %{size_download}' "$BASE$path?cb=$RANDOM")
  if [[ ! "$code" =~ $want ]]; then echo "SMOKE FAIL: $label ($path) answered $code"; fail=1; return; fi
  local total
  total=$(curl -s -I "$BASE$path" | awk 'tolower($1)=="content-length:"{print $2}' | tr -d '\r')
  if [ -n "$total" ] && [ "$total" -lt "$min" ]; then echo "SMOKE FAIL: $label ($path) is $total bytes, expected at least $min"; fail=1; return; fi
  echo "smoke ok: $label ($code, ${total:-?} bytes)"
}
probe "/lessons.json" '^200$' 1000 "lessons.json"
probe "/exe/latest.yml" '^200$' 100 "windows update feed"
EXE=$(python3 -c "import json;print(json.load(open('version.json')).get('exe',''))" 2>/dev/null)
APK=$(python3 -c "import json;print(json.load(open('version.json')).get('apk',''))" 2>/dev/null)
[ -n "$EXE" ] && probe "${EXE#$BASE}" '^(200|206)$' 10000000 "windows installer"
[ -n "$APK" ] && probe "${APK#$BASE}" '^(200|206)$' 10000000 "android apk"
[ "$fail" = "0" ] || { echo "DEPLOY SMOKE FAILED: the site is deployed but a route the app needs is not answering"; exit 22; }
echo "DEPLOY OK: files + functions uploaded, routes verified"
