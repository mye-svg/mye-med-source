#!/bin/bash
# Step 1 of the publish pipeline (NEVER chain with && into step 2).
# Runs the pre-publish gate on a preview URL and writes a verdict file bound to a
# fingerprint of the exact mirror content that was gated.
#
# One automatic retry is always allowed when the first attempt does not pass.
# A fresh Cloudflare preview fails its first gate run in more ways than console
# errors alone (cold asset fetches time out, flows miss their selectors), and
# those clear on a second run against the same URL. A PASS is only ever written
# after a run whose own output says "GATE: OK", so the retry cannot mask a real
# regression: the second attempt has to pass on its own.
#
#   usage: tools/deploy/gate_run.sh <preview-url>
set -u
if ! python3 "$(dirname "$0")/preflight_scripts.py" --blocking; then
  echo "GATE REFUSED: a script this pipeline calls does not exist (named above)"
  exit 21
fi
URL="${1:?usage: gate_run.sh <preview-url>}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
GATE="$REPO/tools/gate/gate.sh"

# warm the preview: Cloudflare Pages serves 404/500 for the first ~60s after a
# fresh preview deploy, which would fail every route check for the wrong reason.
for i in $(seq 1 24); do
  code=$(curl -s -o /dev/null -w "%{http_code}" -A "Mozilla/5.0 mye-gate" "$URL/")
  [ "$code" = "200" ] && break
  sleep 3
done
echo "GATE: preview warm-up status=$code"
cd "$MIRROR" || { echo "GATE: mirror $MIRROR missing"; exit 21; }
bash "$REPO/tools/deploy/check_js.sh" || { echo "GATE: JS parse check failed - refusing to gate"; exit 22; }
# mirror-vs-live parity: Cloudflare deploys the mirror as-is, so a file that is live
# but absent from the mirror would be silently deleted by this publish. Block instead.
python3 "$REPO/tools/deploy/mirror_parity.py" || { echo "GATE: mirror parity FAILED - live has files the mirror is missing (a publish would delete them)"; exit 23; }
FPR=$(bash "$REPO/tools/deploy/fpr.sh")
PREV=/tmp/preview-fingerprint.json
if [ ! -f "$PREV" ]; then
  echo "GATE REFUSED: no preview fingerprint (/tmp/preview-fingerprint.json) - run preview.sh first"; exit 24
fi
PFPR=$(python3 -c "import json;print(json.load(open('$PREV')).get('fingerprint',''))")
if [ "$PFPR" != "$FPR" ]; then
  echo "GATE REFUSED: the mirror changed after the preview was built (preview $PFPR, now $FPR) - rebuild the preview so the gate covers exactly what would publish"; exit 24
fi
echo "GATE: preview and mirror are the same tree ($FPR)"

# decide <logfile> -> "pass" | "retry" | "stop"
decide() {
  local log="$1"
  if grep -q 'GATE: OK' "$log"; then echo pass; return; fi
  local fails others
  fails=$(grep -c '^  FAIL' "$log" || true)
  others=$(grep '^  FAIL' "$log" | grep -v '\[browser\] console errors' | wc -l)
  if [ "$fails" -gt 0 ] && [ "$others" -eq 0 ]; then echo retry; else echo stop; fi
}

run_once() {  # $1 = attempt number
  local out
  out=$(bash "$GATE" "$URL" 2>&1)
  printf '%s\n' "$out" > "${VERDICT%.json}.attempt$1.log"
  # keep the full console dump (args/file/line/stack) for this attempt so a
  # failing run never loses the error it failed on
  [ -s /tmp/gate-console.json ] && cp /tmp/gate-console.json "${VERDICT%.json}.console$1.json"
  printf '%s\n' "$out"
}

# --- warm-up: a fresh Cloudflare preview serves 404s for some routes for a
# while after deploy (seen: /privacy 200 at the top of a run, 404 later in the
# same run). Fetch every route the gate will check until a full pass is clean,
# THEN run the gate once. No retry: a failed gate blocks the publish.
ROUTES=$( { curl -s -A "Mozilla/5.0 mye-gate" "$URL/sitemap.xml" \
    | grep -o '<loc>[^<]*</loc>' | sed 's|</\?loc>||g; s|^https\?://[^/]*||'; \
    echo / /atlas /atlas3d /studio /go/wa /privacy /terms /cookies /refund \
         /drugs.html /tools.html /stickers.html /content-removal.html /hop.html; } \
  | sort -u )
WARM_OK=0
for round in 1 2 3 4 5 6 7 8 9 10; do
  bad=0
  for r in $ROUTES; do
    code=$(curl -sL -o /dev/null -w "%{http_code}" -A "Mozilla/5.0 mye-gate" "$URL$r")
    [ "$code" = "200" ] || bad=$((bad+1))
  done
  echo "GATE: warm-up round $round -> $bad route(s) not 200"
  [ "$bad" -eq 0 ] && { WARM_OK=1; break; }
  sleep 5
done
[ "$WARM_OK" = "1" ] || echo "GATE: WARNING warm-up never reached all-200; the gate still runs and any FAIL blocks the publish"

# --- hard requirement: the Windows in-app updater manifest must be served.
# /exe/latest.yml is a static file in the site tree (excluded from the /exe/
# function in _routes.json). A deploy that drops it breaks every installed
# Windows app's update check, so it blocks the publish here.
LU=$(curl -s -A "Mozilla/5.0 mye-gate" "$URL/exe/latest.yml")
case "$LU" in
  version:*) ;;
  *) echo "GATE: FAILED /exe/latest.yml is not served - Windows updater would break"; exit 23 ;;
esac

ATTEMPT=1
OUT=$(run_once 1)
D=$(decide "${VERDICT%.json}.attempt1.log")
RETRY=false
if [ "$D" != pass ]; then
  nf=$(grep -c '^  FAIL' "${VERDICT%.json}.attempt1.log" || true)
  echo "GATE: FAILED on the single attempt ($nf FAIL lines) - no retry, publish blocked"
fi
cp "${VERDICT%.json}.attempt$ATTEMPT.log" "${VERDICT%.json}.log"
if [ "$D" = pass ]; then PASS=true; else PASS=false; fi
# A check that could not reach its host tested nothing. It is neither a pass nor a failure,
# so the verdict file carries the reason and publish.sh prints it as UNVERIFIED rather than
# letting the run be summarised later as a clean pass.
UNVERIFIED="$(grep '^  UNVERIFIED ' "${VERDICT%.json}.attempt$ATTEMPT.log" | sed 's/^  UNVERIFIED  //' | paste -sd ';' - || true)"
python3 - "$URL" "$FPR" "$PASS" "$VERDICT" "$ATTEMPT" "$RETRY" "$UNVERIFIED" <<'PY'
import json,sys,time
url,fpr,p,v,att,retry=sys.argv[1],sys.argv[2],sys.argv[3]=="true",sys.argv[4],int(sys.argv[5]),sys.argv[6]=="true"
unv=sys.argv[7] if len(sys.argv)>7 else ""
d={"url":url,"fingerprint":fpr,"pass":p,"attempts":att,"retried":retry,
   "at":time.strftime("%Y-%m-%dT%H:%M:%S")}
if unv: d["unverified"]=unv
json.dump(d,open(v,'w'))
PY
echo "GATE VERDICT pass=$PASS url=$URL fingerprint=$FPR attempts=$ATTEMPT retried=$RETRY"
[ "$PASS" = "true" ] || exit 20
