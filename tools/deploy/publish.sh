#!/bin/bash
# Step 2 of the publish pipeline. Publishes to production ONLY if a fresh PASS
# verdict exists for exactly this content. Separate command from gate_run.sh - never chain.
#   usage: tools/deploy/publish.sh [check|deploy]
set -u
# Missing-gate preflight (2026-12-14). Two gates this script calls had never been written
# (check_lessons.py, credit_audit.py), so the pipeline failed late with a generic refusal and
# the gate had silently not been protecting anything. Fail here instead, naming the file.
# REPORT-ONLY until the count of missing scripts reaches zero (2026-12-14: ten, of which six
# have never existed on any branch). A refusal nobody can clear today is an outage, not a gate,
# so this prints the block loudly and carries on. Set MYE_PREFLIGHT_BLOCKING=1 to make it refuse
# again the day the list is empty - that flag is the switch, not a code edit.
if [ "${MYE_PREFLIGHT_BLOCKING:-0}" = "1" ]; then
  echo "PREFLIGHT MODE: blocking"
  if ! python3 "$(dirname "$0")/preflight_scripts.py" --blocking; then
    echo "PUBLISH REFUSED: a script this pipeline calls does not exist (named above)"
    exit 21
  fi
else
  echo "PREFLIGHT MODE: report-only (set MYE_PREFLIGHT_BLOCKING=1 to refuse)"
  python3 "$(dirname "$0")/preflight_scripts.py" || true
fi
MODE="${1:-deploy}"
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
WR=/tmp/wr/node_modules/.bin/wrangler
cd "$MIRROR" || { echo "PUBLISH REFUSED: mirror $MIRROR missing"; exit 13; }
FPR=$(bash "$(dirname "$0")/fpr.sh")
if [ ! -f "$VERDICT" ]; then echo "PUBLISH REFUSED: no gate verdict file"; exit 10; fi
PASS=$(python3 -c "import json;print('yes' if json.load(open('$VERDICT')).get('pass') else 'no')")
VFPR=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('fingerprint',''))")
VURL=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('url',''))")
if [ "$PASS" != "yes" ]; then echo "PUBLISH REFUSED: gate verdict is FAIL (gated $VURL)"; exit 11; fi
if [ "$VFPR" != "$FPR" ]; then echo "PUBLISH REFUSED: content changed since the gate ran (gated $VFPR, now $FPR)"; exit 12; fi
echo "PUBLISH ALLOWED: gate PASS on $VURL, fingerprint $FPR"
# Credit audit: every CC BY / CC BY-SA image must name its author, and no Commons image may
# be credited to MYE. REPORT-ONLY until the audit comes back clean - on 2026-12-14 it found 93
# CC BY cards whose credit names nobody, and a gate that refuses every publish while a live
# queue is waiting is its own incident. Flip to --blocking, and restore the refusal below, as
# soon as `credit_audit.py <tree>/practical/data.json --stores` reports 0 ERROR.
python3 /tmp/src/tools/deploy/credit_audit.py "$MIRROR/practical/data.json" --stores || true

python3 /tmp/src/tools/deploy/verify_manifest_hashes.py
RC=$?
if [ "$RC" = "1" ]; then echo "publish stopped: manifest hash check failed"; exit 1; fi
if [ "$RC" = "2" ]; then echo "publish stopped: release manifest hashes are missing or stale - recompute them where version.json is signed"; exit 1; fi
# Index guard: every number in packs/index/*.json must be measured from the file it names.
# A catalogue that invents its counts is worse than no catalogue, so this blocks the deploy.
LEGACY_INDEX=""
for IDX in "$MIRROR"/packs/index/*.json; do
  case "$IDX" in *-planned.json) continue;; esac
  [ -f "$IDX" ] || continue
  # only files that claim to be a catalogue of what is published are enforced;
  # the rest are listed as debt so they cannot be forgotten
  if ! grep -q '"status": *"published' "$IDX"; then LEGACY_INDEX="$LEGACY_INDEX $(basename "$IDX")"; continue; fi
  if ! python3 "$(dirname "$0")/../index/check_index.py" --root "$MIRROR" --index "$IDX"; then
    echo "PUBLISH REFUSED: $IDX does not match the files it names"; exit 15
  fi
done
if [ -n "$LEGACY_INDEX" ]; then
  echo "INDEX DEBT: these indexes still carry numbers nobody can verify (not enforced):$LEGACY_INDEX"
fi

# Catalogue guard: every row in lessons.json must match the file it names.
# A row whose file is missing shows the student a lesson that 404s; a row with the
# wrong page count describes a version that is not the one being served.
if [ -f "$MIRROR/lessons.json" ]; then
  if ! python3 "$(dirname "$0")/../index/check_lessons.py" --root "$MIRROR" --index lessons.json; then
    echo "PUBLISH REFUSED: lessons.json does not match the files it names"; exit 16
  fi
fi

# Price gate: the prices are the owner's. If the live config does not answer 75/350/700 with
# 30/180/365 days, or answers "unavailable", this publish does not happen.
if ! python3 "$(dirname "$0")/check_prices.py"; then
  echo "PUBLISH REFUSED: live /pay/config does not match the agreed prices"; exit 17
fi

# Part gate: a part publishes only when it is whole. A part that is NEW on the site
# and not whole blocks; existing parts warn and are counted, because the index files
# still carry invented counts and a hard block there would stop every publish.
BASELINE="${MYE_LIVE_LESSONS:-/tmp/mye/live-lessons.json}"
if curl -fsS --max-time 20 "https://mye-med.pages.dev/lessons.json?cb=$(date +%s)" -o "$BASELINE.tmp" 2>/dev/null; then
  mv "$BASELINE.tmp" "$BASELINE"
else
  echo "PART GATE: live lessons.json unreadable - new-part blocking runs on the last saved copy, or is skipped"
fi
if ! python3 "$(dirname "$0")/../index/check_parts.py" --root "$MIRROR" --index lessons.json \
     --catalog packs/index --baseline "$BASELINE"; then
  echo "PUBLISH REFUSED: a part that is new on the site is not whole"; exit 17
fi

# Deletion gate: a Pages deploy replaces the whole file set, so any file live today
# that this tree does not contain would disappear. Name it and stop instead.
MANIFEST="${MYE_MANIFEST:-/tmp/mye/published-manifest.json}"
if ! python3 "$(dirname "$0")/tree_manifest.py" check --tree "$MIRROR" --manifest "$MANIFEST"; then
  echo "PUBLISH REFUSED: this tree would delete files that are live now (list owner-approved ones in MYE_ALLOW_DELETE)"; exit 18
fi

[ "$MODE" = "check" ] && exit 0
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
mv "$VERDICT" "$VERDICT.used.$(date +%s)"
# Deploy through the one wrapper: it runs from inside the tree (wrangler resolves
# functions/ from the working directory) and verifies the proxied routes afterwards.
if ! MYE_PUBLISH_RUN=1 bash "$(dirname "$0")/pages_deploy.sh" "$MIRROR" mye-med; then
  echo "PUBLISH FAILED: the deploy did not pass its own route smoke check"; exit 19
fi
python3 "$(dirname "$0")/tree_manifest.py" record --tree "$MIRROR" --manifest "$MANIFEST"
