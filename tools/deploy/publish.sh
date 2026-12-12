#!/bin/bash
# Step 2 of the publish pipeline. Publishes to production ONLY if a fresh PASS
# verdict exists for exactly this content. Separate command from gate_run.sh - never chain.
#   usage: tools/deploy/publish.sh [check|deploy]
set -u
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
# Credit audit: every CC BY / CC BY-SA image must carry a credit line.
if ! python3 /tmp/src/tools/deploy/credit_audit.py "$MIRROR/practical/data.json"; then
  echo "PUBLISH REFUSED: CC-licensed images without a credit line"; exit 14
fi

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

[ "$MODE" = "check" ] && exit 0
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
mv "$VERDICT" "$VERDICT.used.$(date +%s)"
"$WR" pages deploy . --project-name=mye-med --branch main --commit-dirty=true
