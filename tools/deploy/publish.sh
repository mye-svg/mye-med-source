#!/bin/bash
# Step 2 of the publish pipeline. Publishes to production ONLY if a fresh PASS
# verdict exists for exactly this content. Separate command from gate_run.sh - never chain.
#   usage: tools/deploy/publish.sh [check|deploy]
set -u
MODE="${1:-deploy}"
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
WR=/tmp/wr/node_modules/.bin/wrangler
# The repo's shell goes onto the mirror before the fingerprint, the gates or the deploy read it.
# The overlay asserts that what it copied is what the repo holds, so "mirror equals repo" is proven
# here rather than assumed, and a shell edit that fails to land stops the publish.
if ! bash "$(dirname "$0")/overlay_shell.sh" "$MIRROR"; then
  echo "PUBLISH REFUSED: shell overlay failed - the mirror's shell is not the repo's"
  exit 20
fi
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

# The master index names a file for every lesson the app offers, across every subject. It was never
# checked against the files, and it drifted: on 2026-12-14 it named 31 anatomy English lessons by a
# name nothing serves and advertised Arabic lessons that exist nowhere. A name here that resolves
# nowhere is a lesson a student can see and cannot open, so it blocks.
if ! MYE_MIRROR="$MIRROR" python3 "$(dirname "$0")/../index/check_content_index.py" --root "$MIRROR"; then
  echo "PUBLISH REFUSED: packs/content-index.json names files that do not resolve"; exit 21
fi

# Catalogue guard: every row in lessons.json must match the file it names.
# A row whose file is missing shows the student a lesson that 404s; a row with the
# wrong page count describes a version that is not the one being served.
if [ -f "$MIRROR/lessons.json" ]; then
  if ! python3 "$(dirname "$0")/../index/check_lessons.py" --root "$MIRROR" --index lessons.json; then
    echo "PUBLISH REFUSED: lessons.json does not match the files it names"; exit 16
  fi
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

# The deploy itself demands proof that these gates ran on this tree, because for two days deploys
# went around publish.sh and nothing failed when they did. Reaching this line means every gate above
# returned 0, so the stamp records each one by name with its exit code.
python3 "$(dirname "$0")/gate_stamp.py" write --tree "$MIRROR" \
  --commit "$(git -C "$(dirname "$0")/../.." rev-parse HEAD 2>/dev/null || echo unknown)" \
  --gate overlay=0 --gate verdict=0 --gate credit_audit=0 --gate manifest=0 \
  --gate content_index=0 --gate index=0 --gate lessons=0 --gate parts=0 --gate deletion=0 || {
  echo "PUBLISH REFUSED: the gate stamp could not be written, so a deploy could not prove these gates ran"; exit 26
}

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
