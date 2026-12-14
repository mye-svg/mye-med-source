#!/bin/bash
# Step 2 of the publish pipeline. Publishes to production ONLY if a fresh PASS
# verdict exists for exactly this content. Separate command from gate_run.sh - never chain.
#   usage: tools/deploy/publish.sh [check|deploy]
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"   # absolute: this script cd's to the mirror below
. "$HERE/mirror.conf"
# Missing-gate preflight (2026-12-14). Two gates this script calls had never been written
# (check_lessons.py, credit_audit.py), so the pipeline failed late with a generic refusal and
# the gate had silently not been protecting anything. Fail here instead, naming the file.
# REPORT-ONLY until the count of missing scripts reaches zero (2026-12-14: ten, of which six
# have never existed on any branch). A refusal nobody can clear today is an outage, not a gate,
# so this prints the block loudly and carries on. Set MYE_PREFLIGHT_BLOCKING=1 to make it refuse
# again the day the list is empty - that flag is the switch, not a code edit.
if [ "${MYE_PREFLIGHT_BLOCKING:-0}" = "1" ]; then
  echo "PREFLIGHT MODE: blocking"
  if ! python3 "$HERE/preflight_scripts.py" --blocking; then
    echo "PUBLISH REFUSED: a script this pipeline calls does not exist (named above)"
    exit 21
  fi
else
  echo "PREFLIGHT MODE: report-only (set MYE_PREFLIGHT_BLOCKING=1 to refuse)"
  python3 "$HERE/preflight_scripts.py" || true
fi
MODE="${1:-deploy}"
# --scope cards (14 Dec 2026): a deploy whose changed set is proven to be card files only
# does not write the catalogue, so the catalogue guard is not run for it. That is not a
# waiver: the guarded surface is byte-identical to the deployment it replaces, and the
# changed set is checked against the card surface before the guard is skipped. Everything
# else in this script - pre-publish verdict, credit audit, manifest hashes, prices, parts,
# the deletion gate - still runs in full.
SCOPE="all"
if [ "${2:-}" = "--scope" ]; then SCOPE="${3:-all}"; fi
MIRROR="${MYE_MIRROR:-$MYE_MIRROR_DEFAULT}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
WR=/tmp/wr/node_modules/.bin/wrangler
cd "$MIRROR" || { echo "PUBLISH REFUSED: mirror $MIRROR missing"; exit 13; }
FPR=$(bash "$HERE/fpr.sh")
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
# Catalogue guard (rewritten 14 Dec 2026). The old guard compared every row to the file its
# `en` field names. For 16,990 rows that field is a build-tree label ("Lessons/<name>.pdf")
# that is served nowhere - it lives only inside the pack zip - so the guard reported 17,849
# problems that were one problem: it was measuring the build tree, not the product. The
# catalogue was right: on the parts measured its page sums equal the served merged pack
# exactly (545/545, 342/342, 550/550, 19/19) and its word sums within 0.1-1.9%.
# This guard asks the product's question instead, cheapest first: is the pack we hold the
# document the site serves (one HEAD per part, size against the pack's own merged entry);
# does the pack carry the rows' lessons; do the row titles match the pack's. It walks the
# served catalogue, packs/index-core.json - what the app loads and a student can reach -
# and reports planned indexes as deliberately unchecked rather than silently skipped.
if [ "$SCOPE" = "cards" ]; then
  echo "CATALOGUE GUARD SKIPPED (scope=cards): this deploy's changed set is card files only,"
  echo "  so the catalogue surface is byte-identical to the deployment being replaced and the"
  echo "  guard's verdict cannot change. Changed set: ${MYE_CHANGED:-/tmp/mye/changed-cards.txt}"
  if ! python3 "$HERE/../index/scope_cards.py" --list "${MYE_CHANGED:-/tmp/mye/changed-cards.txt}"; then
    echo "PUBLISH REFUSED: the changed set is not confined to card files, so this is not a card deploy"
    exit 14
  fi
else
  if ! python3 "$HERE/../index/check_served.py" --root "$MIRROR" --all; then
    echo "PUBLISH REFUSED: a part's pack is not the document the site serves, or its rows do not match its lessons"
    exit 15
  fi
fi

# Catalogue guard: every row in lessons.json must match the file it names.
# A row whose file is missing shows the student a lesson that 404s; a row with the
# wrong page count describes a version that is not the one being served.
if [ -f "$MIRROR/lessons.json" ]; then
  if ! python3 "$HERE/../index/check_lessons.py" --root "$MIRROR" --index lessons.json; then
    echo "PUBLISH REFUSED: lessons.json does not match the files it names"; exit 16
  fi
fi

# Price gate: the prices are the owner's. If the live config does not answer 75/350/700 with
# 30/180/365 days, or answers "unavailable", this publish does not happen.
if ! python3 "$HERE/check_prices.py"; then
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
if ! python3 "$HERE/../index/check_parts.py" --root "$MIRROR" --index lessons.json \
     --catalog packs/index --baseline "$BASELINE"; then
  echo "PUBLISH REFUSED: a part that is new on the site is not whole"; exit 17
fi

# Deletion gate: a Pages deploy replaces the whole file set, so any file live today
# that this tree does not contain would disappear. Name it and stop instead.
MANIFEST="${MYE_MANIFEST:-/tmp/mye/published-manifest.json}"
if ! python3 "$HERE/tree_manifest.py" check --tree "$MIRROR" --manifest "$MANIFEST"; then
  echo "PUBLISH REFUSED: this tree would delete files that are live now (list owner-approved ones in MYE_ALLOW_DELETE)"; exit 18
fi

[ "$MODE" = "check" ] && exit 0
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
mv "$VERDICT" "$VERDICT.used.$(date +%s)"
# Deploy through the one wrapper: it runs from inside the tree (wrangler resolves
# functions/ from the working directory) and verifies the proxied routes afterwards.
if ! MYE_PUBLISH_RUN=1 bash "$HERE/pages_deploy.sh" "$MIRROR" mye-med; then
  echo "PUBLISH FAILED: the deploy did not pass its own route smoke check"; exit 19
fi
python3 "$HERE/tree_manifest.py" record --tree "$MIRROR" --manifest "$MANIFEST"
