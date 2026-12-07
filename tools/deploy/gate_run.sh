#!/bin/bash
# Step 1 of the publish pipeline (NEVER chain with && into step 2).
# Runs the pre-publish gate on a preview URL and writes a verdict file bound to a
# fingerprint of the exact mirror content that was gated.
#
# One automatic retry is allowed, and only for the cold-load console flake:
# the first attempt must fail with nothing but "[browser] console errors" FAIL
# lines. Any other failure type stops immediately. A PASS is only ever written
# after a run whose own output says "GATE: OK".
#
#   usage: tools/deploy/gate_run.sh <preview-url>
set -u
URL="${1:?usage: gate_run.sh <preview-url>}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
GATE="$REPO/tools/gate/gate.sh"
cd "$MIRROR" || { echo "GATE: mirror $MIRROR missing"; exit 21; }
FPR=$( { cat version.json sw.js index.html practical/data.json; cat practical/d/*.json; } | md5sum | cut -d' ' -f1)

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

ATTEMPT=1
OUT=$(run_once 1)
D=$(decide "${VERDICT%.json}.attempt1.log")
RETRY=false
if [ "$D" = retry ]; then
  echo "GATE: first attempt failed only on cold-load console errors -> retrying once on the same URL"
  ATTEMPT=2; RETRY=true
  OUT=$(run_once 2)
  D=$(decide "${VERDICT%.json}.attempt2.log")
fi
cp "${VERDICT%.json}.attempt$ATTEMPT.log" "${VERDICT%.json}.log"
if [ "$D" = pass ]; then PASS=true; else PASS=false; fi
python3 - "$URL" "$FPR" "$PASS" "$VERDICT" "$ATTEMPT" "$RETRY" <<'PY'
import json,sys,time
url,fpr,p,v,att,retry=sys.argv[1],sys.argv[2],sys.argv[3]=="true",sys.argv[4],int(sys.argv[5]),sys.argv[6]=="true"
json.dump({"url":url,"fingerprint":fpr,"pass":p,"attempts":att,"retried":retry,
           "at":time.strftime("%Y-%m-%dT%H:%M:%S")},open(v,'w'))
PY
echo "GATE VERDICT pass=$PASS url=$URL fingerprint=$FPR attempts=$ATTEMPT retried=$RETRY"
[ "$PASS" = "true" ] || exit 20
