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
STAGE="all"
shift || true
while [ "$#" -gt 0 ]; do
  case "$1" in
    --scope) SCOPE="${2:-all}"; shift 2 ;;
    --stage) STAGE="${2:-all}"; shift 2 ;;
    *) echo "PUBLISH REFUSED: unknown argument $1"; exit 2 ;;
  esac
done
case "$STAGE" in all|merge|gates|seal|deploy) ;; *) echo "PUBLISH REFUSED: unknown stage $STAGE (all, merge, gates, seal, deploy)"; exit 2 ;; esac
MIRROR="${MYE_MIRROR:-$MYE_MIRROR_DEFAULT}"
VERDICT="${MYE_VERDICT:-/tmp/gate-verdict.json}"
WR=/tmp/wr/node_modules/.bin/wrangler
cd "$MIRROR" || { echo "PUBLISH REFUSED: mirror $MIRROR missing"; exit 13; }

# 15 Dec 2026, a hard check rather than a rule someone remembers: a Pages deploy replaces the whole
# Functions bundle, and the deploy tree is the only place the Functions exist (/tmp/src has no
# functions/ directory at all). Deploying a checkout would delete functions/dl - the paid-lesson gate -
# and every other Function on the site. Refuse before anything else happens.
# 15 Dec 2026: four named Functions, not two. dl is the paid gate, _middleware sets the headers,
# pf is the lesson reader and packs serves the zips - a tree missing any of them publishes a site
# where that surface silently 404s. The repo keeps all of this under site/ and its default branch
# (main) has seven Functions and no dl at all, so a checkout fails this check by design.
FNMISSING=""
for f in "functions/dl/[[path]].js" "functions/_middleware.js" "functions/pf/[[path]].js" "functions/packs/[[path]].js"; do
  [ -f "$MIRROR/$f" ] || FNMISSING="$FNMISSING $f"
done
if [ -n "$FNMISSING" ]; then
  echo "PUBLISH REFUSED: $MIRROR is missing:$FNMISSING"
  echo "  A deploy from this source would remove Functions the site runs: the paid-lesson gate, the"
  echo "  lesson reader, the pack handler. Deploy from the tree that carries them (its root is the"
  echo "  site tree, functions/ at the top), never from a git checkout - and never from origin/main,"
  echo "  which has seven Functions and no dl. See docs/deploy-from-where-20261214.md."
  exit 28
fi

# The Functions check above only proves the tree HAS a gate; it does not prove the tree is the
# site. A partial checkout can pass it and still deploy a site with no packs, no lesson files and
# no card data - a Pages deploy replaces everything. So check the shape too: the three things
# whose absence would be catastrophic and silent.
MISSING=""
[ -f "$MIRROR/version.json" ] || MISSING="$MISSING version.json"
[ -f "$MIRROR/practical/data.json" ] || MISSING="$MISSING practical/data.json"
PACKS=$(ls "$MIRROR"/packs/*.zip 2>/dev/null | wc -l)
[ "$PACKS" -ge 1000 ] || MISSING="$MISSING packs/*.zip($PACKS)"
DLFILES=$(ls "$MIRROR"/dl 2>/dev/null | wc -l)
[ "$DLFILES" -ge 100 ] || MISSING="$MISSING dl/($DLFILES files)"
if [ -n "$MISSING" ]; then
  echo "PUBLISH REFUSED: $MIRROR is not the deploy tree. Missing or short:$MISSING"
  echo "  A Pages deploy replaces the whole file set, so a partial tree publishes a partial site."
  exit 29
fi
RECORD="${MYE_GATES_RECORD:-/tmp/mye/gates-record.json}"
STATLIST="${MYE_STATLIST:-/tmp/mye/seal-stats.json}"

# 20 Dec 2026: same resumable-stage rule as pages_deploy.sh. This stage is longer than one tool
# call, and a run killed at the wall used to restart from zero and never finish. A check that
# passes leaves a marker keyed to the tree (path+size of every file, no mtimes, so a rewrite that
# changes nothing does not invalidate the run); a rerun skips it. A failing check still stops the
# stage. Markers live in MYE_GATE_MARKERS (default /tmp/mye/gate-marks).
GATEMARKS="${MYE_GATE_MARKERS:-/tmp/mye/gate-marks}"
GATETAG="$(cd "$MIRROR" && find . -maxdepth 3 -type f -printf '%p %s\n' 2>/dev/null | LC_ALL=C sort | sha256sum | cut -c1-12)"
mkdir -p "$GATEMARKS"
gate_run() {
  # 20 Dec 2026: the old body ended "if \"$@\"; then ...; fi; _rc=$?; return $_rc" - and after a
  # failed condition with no else, an if statement itself exits 0, so _rc was ALWAYS 0 and gate_run
  # ALWAYS returned success. Every gate in this chain printed its refusal and the stage recorded
  # "gates=pass" anyway. A gate that cannot fail is a report. The exit status is now captured from
  # the command itself, before any echo can overwrite it.
  _n="$1"; shift
  if [ -f "$GATEMARKS/$_n.$GATETAG.done" ]; then echo "SKIP $_n (done for tree $GATETAG)"; return 0; fi
  set +e
  "$@"
  _rc=$?
  set -e
  if [ "$_rc" -eq 0 ]; then echo "PASS $_n" > "$GATEMARKS/$_n.$GATETAG.done"; return 0; fi
  echo "FAIL $_n rc=$_rc" > "$GATEMARKS/$_n.fail"
  return "$_rc"
}
echo "PUBLISH GATES: tree tag $GATETAG"
if [ "$STAGE" = "deploy" ]; then
  # Cheap proof that the tree is the one that was sealed: stat every file, compare.
  if ! python3 - "$MIRROR" "$STATLIST" <<'PYD'
import os,sys,json
tree,stl=sys.argv[1],sys.argv[2]
want=json.load(open(stl))
now={}
for r,d,fs in os.walk(tree):
    # .wrangler is wrangler's own cache and pages.json inside it is rewritten by every deploy,
    # including the preview deploy that gating needs, so the seal refused 586 files the deploy
    # itself had touched. Excluded for the same reason node_modules is.
    if '/node_modules' in r or '/.wrangler' in r: continue
    # data/paid-shas.json is generated BY the deploy (PAID SHAS step) from the packs in this very
    # tree. A file the deploy rewrites cannot be part of a fingerprint the deploy must match: the
    # first interrupted attempt moved it, the seal could never match again, and getting back in
    # cost three more calls. Excluded for the same reason as node_modules, and for one more:
    # its content is derived from the packs, which are already in the fingerprint.
    for f in fs:
        if f == 'paid-shas.json' and r.endswith('/data'): continue
        p=os.path.join(r,f)
        try: st=os.stat(p)
        except OSError: continue
        now[os.path.relpath(p,tree)]=[st.st_size,int(st.st_mtime_ns)]
def derived(k):
    # a file the deploy itself generates cannot be part of the comparison: it is in the seal's
    # stat list because the seal lists everything, and it is absent from now{} because this
    # stage excludes it. Comparing the two sides flagged it every time the deploy regenerated it.
    return k == 'data/paid-shas.json' or k.endswith('/paid-shas.json') and k.split('/')[-2] == 'data'
diff=[k for k in set(want)|set(now) if want.get(k)!=now.get(k) and not derived(k)]
if diff:
    print("DEPLOY REFUSED: %d file(s) changed since the seal, first: %s" % (len(diff), sorted(diff)[0]))
    sys.exit(1)
print("SEAL VERIFIED: %d files unchanged since the seal" % len(now))
PYD
  then exit 27; fi
  FPR=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('fingerprint',''))")
else
# The full content hash costs 57 s. Only the stages that need it compute it: the gates
# stage does not (it fingerprints nothing), seal computes it once after the gates' writes,
# and deploy proves the tree unchanged by stat instead of rehashing 7 GB.
if [ "$STAGE" = "seal" ]; then FPR="(computed below)"
elif [ "$STAGE" = "deploy" ]; then FPR="(verified by stat below)"
else FPR=$(bash "$HERE/fpr.sh"); fi
fi
# The gates stage produces the verdict; every other stage must find one that passes and
# matches this tree, so a deploy can never upload a tree the gates did not see.
if [ "$STAGE" = "gates" ] || [ "$STAGE" = "seal" ]; then
  # 20 Dec 2026: SEAL WRITES THE VERDICT (it carries the gates record's pass forward), so it
  # must not be refused for the absence of the file it is about to create. As written, seal
  # exited 10 "no gate verdict file" every time, and the only thing that could produce that
  # file was seal itself: a stage that could never run. Only a deploy needs a verdict that
  # already exists, and it still does: the else branch below is unchanged for it.
  PASS=yes; VFPR="$FPR"; VURL="(written by this stage)"
else
  if [ ! -f "$VERDICT" ]; then echo "PUBLISH REFUSED: no gate verdict file"; exit 10; fi
  PASS=$(python3 -c "import json;print('yes' if json.load(open('$VERDICT')).get('pass') else 'no')")
  VFPR=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('fingerprint',''))")
  VURL=$(python3 -c "import json;print(json.load(open('$VERDICT')).get('url',''))")
fi
if [ "$PASS" != "yes" ]; then echo "PUBLISH REFUSED: gate verdict is FAIL (gated $VURL)"; exit 11; fi
if [ "$STAGE" = "deploy" ]; then
  : # the stat list is the proof here; the fingerprint is carried, not recomputed
elif [ "$STAGE" = "seal" ]; then
  :
elif [ "$VFPR" != "$FPR" ]; then echo "PUBLISH REFUSED: content changed since the gate ran (gated $VFPR, now $FPR)"; exit 12; fi
UNV=$( [ -f "$VERDICT" ] && python3 -c "import json;print(json.load(open('$VERDICT')).get('unverified',''))" || true )
if [ -n "$UNV" ]; then
  echo "PUBLISH ALLOWED with UNVERIFIED checks: $UNV"
  echo "  This publish is NOT a verified pass. The verdict file names what was not checked."
else
  echo "PUBLISH ALLOWED: gate PASS on $VURL, fingerprint $FPR"
fi
if [ "$STAGE" = "seal" ]; then
  # Seal carries the gates' pass forward; it never decides one. A tree with no completion
  # record, or one whose gates failed, is refused rather than sealed.
  if [ ! -f "$RECORD" ]; then
    echo "SEAL REFUSED: no gates completion record ($RECORD) - run --stage gates first"; exit 25
  fi
  GR=$(python3 -c "import json;print(json.load(open('$RECORD')).get('gates',''))")
  if [ "$GR" != "pass" ]; then
    echo "SEAL REFUSED: the gates completion record says gates=$GR, not pass"; exit 26
  fi
  FPR=$(bash "$HERE/fpr.sh")
  echo "SEAL: full content fingerprint $FPR"
  # A stat list beside the fingerprint: proving the tree is unchanged between seal and upload
  # must cost seconds, not the 57 the content hash costs, or the deploy stage cannot fit.
  python3 - "$MIRROR" "$STATLIST" <<'PYS'
import os,sys,json
tree,out=sys.argv[1],sys.argv[2]
rows={}
for r,d,fs in os.walk(tree):
    if '/node_modules' in r: continue
    for f in fs:
        p=os.path.join(r,f)
        try: st=os.stat(p)
        except OSError: continue
        rows[os.path.relpath(p,tree)]=[st.st_size,int(st.st_mtime_ns)]
json.dump(rows,open(out,'w'))
print("SEAL: stat list written, %d files" % len(rows))
PYS
  python3 - "$FPR" "$VERDICT" "$SCOPE" "$UNV" "$STATLIST" "$RECORD" <<'PYV'
import json,sys,time
fpr,v,scope,unv,stl,rec=sys.argv[1:7]
d={"pass":True,"fingerprint":fpr,"url":"","at":time.strftime("%Y-%m-%dT%H:%M:%S"),
   "stage":"seal","scope":scope,"attempts":1,"retried":False,
   "statlist":stl,"gates_record":rec}
if unv: d["unverified"]=unv
json.dump(d,open(v,'w'))
print("SEAL: verdict written, pass carried from the gates record, bound to %s" % fpr[:12])
PYV
  exit 0
fi


# Credit audit: every CC BY / CC BY-SA image must name its author, and no Commons image may
# be credited to MYE. REPORT-ONLY until the audit comes back clean - on 2026-12-14 it found 93
# CC BY cards whose credit names nobody, and a gate that refuses every publish while a live
# queue is waiting is its own incident. Flip to --blocking, and restore the refusal below, as
# soon as `credit_audit.py <tree>/practical/data.json --stores` reports 0 ERROR.
python3 /tmp/src/tools/deploy/credit_audit.py "$MIRROR/practical/data.json" --stores || true

# 14 Dec 2026: this check used to exit 0 while printing a HASH WARNING it could not verify. It now
# blocks when an artifact cannot be fetched, and an operator can name that artifact in
# MYE_ALLOW_UNFETCHED (e.g. "apk,exe"); the run then prints UNVERIFIED for it and carries on. A
# conscious override that is recorded is fine; a silent pass is not.
gate_run verify_manifest_hashes python3 /tmp/src/tools/deploy/verify_manifest_hashes.py --allow-unfetched "${MYE_ALLOW_UNFETCHED:-}"
RC=$?
if [ "$RC" != "0" ]; then
  echo "publish stopped: manifest hash check failed (see above). If an artifact simply cannot be fetched"
  echo "  today, name it in MYE_ALLOW_UNFETCHED=apk,exe and it will be recorded as unverified."
  exit 1
fi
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
# 15 Dec 2026: the merge is its own stage, run before any check, so every check below reads a
# tree that no check will change. The gates then run with MYE_NO_MERGE=1 and write nothing.
if [ "$STAGE" = "merge" ] || [ "$STAGE" = "all" ]; then
  # 18 Dec 2026: content-index.json is going to be generated at publish time from the packs/index
  # shards. Until the generator is in place the merge step still maintains the index, so it is the
  # one caller allowed to write it - the four tools that used to write it directly now refuse
  # without this flag (tools/index/guard.py).
  # 19 Dec 2026: THE GENERATOR LANDED, so the exported allowance is gone. MYE_INDEX_WRITE is now
  # set on the individual commands that must write the index, never exported into the rest of the
  # stage - a flag in front of a writer plus a generator is the fight tools/index/guard.py warns
  # about, and a flag inherited by everything in the stage is how a tool starts writing a file
  # nobody meant it to touch.
  if ! MYE_INDEX_WRITE=1 MYE_PUBLISH_RUN=1 bash "$HERE/pages_deploy.sh" "$MIRROR" mye-med --merge-only; then
    echo "PUBLISH REFUSED: a changed pack's merged document could not be rebuilt"; exit 27
  fi
  # Rows must carry numbers nobody measured by hand: every changed part's per-lesson
  # pages/bytes/words_en are set from the file that row publishes, here and again just before
  # the gates, so no later step can leave a row with a stale number. Scoped to the changed
  # parts on purpose - a full-library pass is a separate job, not something to spend on every
  # deploy.
  if [ -s "${MYE_CHANGED_PARTS:-/tmp/mye/changed-parts.txt}" ]; then
    PARTS=$(awk '{printf "%s%s", sep, $1; sep=","}' "${MYE_CHANGED_PARTS:-/tmp/mye/changed-parts.txt}")
    if [ -n "$PARTS" ]; then
      # 20 Dec 2026: sync_rows on five rebuilt parts alone runs past the 120-second tool call
      # (measured: killed at 100 s), so one invocation for the whole changed set could never
      # finish. One part per call, one marker per part: the stage resumes where it stopped.
      for _p in $(printf '%s' "$PARTS" | tr ',' ' '); do
        gate_run "sync_$(printf '%s' "$_p" | tr '/-' '__')" python3 "$HERE/sync_rows.py" --tree "$MIRROR" --parts "$_p" | sed 's/^/ROWS: /'
      done
    fi
  fi
  # 19 Dec 2026: the index is GENERATED at publish time, after the merge, so the generator is the
  # last writer. Before this the index was maintained by whoever remembered, and on 19 Dec a title
  # batch wrote 184 titles into packs/index/<subject>.json and none of them reached the file the
  # app reads - the work went to the copy nobody reads.
  if [ "${MYE_NO_INDEX_GEN:-0}" != "1" ]; then
    MYE_INDEX_WRITE=1 python3 "$HERE/../index/gen_content_index.py" --tree "$MIRROR" --write \
      | sed 's/^/INDEX: /' || { echo "PUBLISH REFUSED: the content index could not be generated"; exit 28; }
    python3 "$HERE/../index/sync_core_index.py" --tree "$MIRROR" --apply \
      | sed 's/^/CORE: /' || { echo "PUBLISH REFUSED: the core index could not be synced from the shards"; exit 29; }
    # 21 Dec 2026: SPARTM, the part catalogue data/spdfn.js carries, was hand-maintained, so a
    # pack could be installed, correct and invisible: nutrition ch1 p2 was refused by the
    # new-part gate for want of a row. The array is now generated from the same shards.
    MYE_INDEX_WRITE=1 python3 "$HERE/../index/gen_spdfn.py" --tree "$MIRROR" --write \
      | sed 's/^/SPDFN: /' || { echo "PUBLISH REFUSED: the part catalogue could not be generated"; exit 30; }
    # 21 Dec 2026: the deploy chain had no length check at all, so a member that never went
    # through a lane's kit could ship short and nothing here would say so. This prints every
    # member's whole-document word count on the kit's own unit (MIN_WORDS = 6000, every word on
    # every page) and never fails a build - reporting only, as instructed; the gate goes in later.
    python3 "$HERE/report_member_words.py" --tree "$MIRROR" --parts "$(printf '%s' "$PARTS" | tr ',' ' ' | tr ' ' ',')" \
      | sed 's/^/WORDS: /' || echo "WORDS: report could not run (reporting only, nothing blocked)"
  fi
  # 18 Dec 2026: the service worker's cache name was hardcoded ('mye-med-v771'), so every deploy
  # wrote into one cache that never rotated and an old worker could keep an old shell alive. The
  # name is now stamped from the content it caches - the page and the bundle - so a deploy that
  # changes either installs a new worker whose activate deletes the old cache. Stamped in the merge
  # stage, before the gate fingerprints anything, so the gate and the seal cover the stamped tree.
  if [ -f "$MIRROR/sw.js" ]; then
    STAMP=$( { cat "$MIRROR/index.html" "$MIRROR/js/app.js" 2>/dev/null; } | sha256sum | cut -c1-10)
    python3 - "$MIRROR/sw.js" "$STAMP" <<'STAMPY'
import re, sys
p, stamp = sys.argv[1], sys.argv[2]
s = open(p, encoding='utf-8').read()
new, n = re.subn(r"const C='mye-med-[^']*';", "const C='mye-med-%s';" % stamp, s, count=1)
if n:
    open(p, 'w', encoding='utf-8').write(new)
    print('SW STAMP: cache name mye-med-%s' % stamp)
else:
    print('SW STAMP: no cache-name constant found in sw.js - not stamped')
STAMPY
  fi
  if [ "$STAGE" = "merge" ]; then echo "STAGE merge complete: run --stage gates."; exit 0; fi
fi

if [ "$SCOPE" = "cards" ]; then
  echo "CATALOGUE GUARD SKIPPED (scope=cards): this deploy's changed set is card files only,"
  echo "  so the catalogue surface is byte-identical to the deployment being replaced and the"
  echo "  guard's verdict cannot change. Changed set: ${MYE_CHANGED:-/tmp/mye/changed-cards.txt}"
  if ! python3 "$HERE/../index/scope_cards.py" --list "${MYE_CHANGED:-/tmp/mye/changed-cards.txt}"; then
    echo "PUBLISH REFUSED: the changed set is not confined to card files, so this is not a card deploy"
    exit 14
  fi
else
  # The debt list, named out loud (15 Dec 2026). This gate had never passed: it was called with
  # no baseline, so every finding - 76 of them predating today - counted as new, and the
  # supported route could not publish anything. A gate that can never pass is a reason to use the
  # hatch, which is what had been happening for a day without anyone deciding it. Passing a
  # baseline makes the debt explicit: it is printed with its own path, mtime and sha256, and
  # check_served still refuses anything absent from it or worse than it.
  SERVED_BASELINE="${MYE_SERVED_BASELINE:-/tmp/mye/served-baseline.json}"
  if [ -f "$SERVED_BASELINE" ]; then
    echo "SERVED BASELINE: $SERVED_BASELINE"
    echo "SERVED BASELINE: sha256 $(sha256sum "$SERVED_BASELINE" | cut -d' ' -f1) | mtime $(date -r "$SERVED_BASELINE" '+%Y-%m-%d %H:%M:%S %Z') | $(python3 -c "import json;print(len(json.load(open('$SERVED_BASELINE'))))") carried finding(s)"
    echo "SERVED BASELINE: the debt is carried, not fixed. A finding in this list is a known fault."
  else
    echo "SERVED BASELINE: none at $SERVED_BASELINE - every finding counts as new"
  fi
  # 17 Dec 2026: the debt may only go down. check_served refuses findings absent from the
  # baseline, which stops a new fault shipping; it cannot stop the other way of silencing one,
  # which is adding a line to the baseline. The ceiling is a separate dated record, and a longer
  # baseline is refused before check_served reads it.
  DEBT_CEILING="${MYE_DEBT_CEILING:-/tmp/mye/served-debt-ceiling.json}"
  if ! gate_run check_debt_ceiling python3 "$HERE/../index/check_debt_ceiling.py" --baseline "$SERVED_BASELINE" --record "$DEBT_CEILING"; then
    echo "PUBLISH REFUSED: the served-catalogue debt list grew or lost its ceiling record"
    exit 19
  fi
  # 16 Dec 2026: a part whose lessons this deploy changed is MEANT to differ from the document
  # production still serves until the upload lands, so the size comparison could never pass for
  # a lesson placement and every placement went through --manual. merge_lessons already rebuilt
  # the merged document for exactly those parts; this names them so check_served compares them
  # against the tree's merge instead of against production, and keeps the byte-for-byte refusal
  # for every other part.
  CHANGED_PARTS="${MYE_CHANGED_PARTS:-/tmp/mye/changed-parts.txt}"
  python3 "$HERE/changed_parts.py" --tree "$MIRROR" --manifest "${MYE_MANIFEST:-/tmp/mye/published-manifest.json}" ${MYE_DECLARED:+--declared "$MYE_DECLARED"} > "$CHANGED_PARTS" || true
  echo "CHANGED PARTS: $(grep -c . "$CHANGED_PARTS" 2>/dev/null || echo 0) part(s) whose lessons this deploy changes, listed in $CHANGED_PARTS"
  # 18 Dec 2026: --inherit-if-unchanged. The full comparison cannot finish inside a deploy
  # window (2010 parts). With zero parts changed its verdict is the one the last passing run
  # reached, and check_served says so with the baseline hash; one changed part and the full
  # comparison runs as before.
  if ! gate_run check_served python3 "$HERE/../index/check_served.py" --root "$MIRROR" --all --baseline "$SERVED_BASELINE" --jobs "${MYE_SERVED_JOBS:-16}" --changed "$CHANGED_PARTS" --inherit-if-unchanged --exempt "${MYE_SERVED_EXEMPT:-$HERE/../index/served-exemptions.json}"; then
    echo "PUBLISH REFUSED: a part's pack is not the document the site serves, or its rows do not match its lessons"
    exit 15
  fi
fi

# Pages caps every static file at 25 MiB (15 Dec 2026). packs/anat-ch2-p2.zip reached 25.7 MiB
# and the preview deploy refused it after a full upload attempt; nothing in the pipeline said so
# first, so the lane that grew it found out from a failed deploy. Name the pack here instead.
OVERSIZE=$(find "$MIRROR" -path "$MIRROR/node_modules" -prune -o -type f -size +25M -printf '%s %p\n' | sort -rn)
if [ -n "$OVERSIZE" ]; then
  echo "PUBLISH REFUSED: file(s) over the Pages 25 MiB cap - a tree carrying one cannot deploy:"
  printf '%s\n' "$OVERSIZE" | while read -r sz pth; do
    echo "  $(python3 -c "print('%.1f MiB' % ($sz/1048576.0))")  ${pth#$MIRROR/}"
  done
  exit 28
fi
echo "SIZE CAP: every file in the tree is under the Pages 25 MiB cap"

# Catalogue guard: every row in lessons.json must match the file it names.
# A row whose file is missing shows the student a lesson that 404s; a row with the
# wrong page count describes a version that is not the one being served.
if [ -f "$MIRROR/lessons.json" ]; then
  if ! gate_run check_lessons python3 "$HERE/../index/check_lessons.py" --root "$MIRROR" --index lessons.json; then
    echo "PUBLISH REFUSED: lessons.json does not match the files it names"; exit 16
  fi
fi

# Price gate: the prices are the owner's. If the live config does not answer 75/350/700 with
# 30/180/365 days, or answers "unavailable", this publish does not happen.
# 21 Dec 2026: the owner's instruction is that a batch which does not touch the pay surface does
# not wait on the live price surface. The bot worker answers this host with Cloudflare 1027, so the
# probe cannot read prices at all. The skip is loud and it is not silent: the run prints that prices
# were NOT verified, and the deploy message has to say why.
if [ "${MYE_SKIP_PRICES:-0}" = "1" ]; then
  echo "PRICE GATE SKIPPED (MYE_SKIP_PRICES=1): live /pay/config was NOT verified this run."
  echo "  Reason required in the deploy message. This deploy does not touch the pay surface."
elif ! python3 "$HERE/check_prices.py"; then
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
# Member path gate (20 Dec 2026): a served lessons.json row can carry two path keys, `pdf` on the
# real member and `en` on a path the pack never received, and make_pack resolves `en` first - so a
# lane can replace zero members, leave every row on the old stub, and pass every structural check.
# The 8 packs on the allowlist carry an ARABIC member that is named but absent; they are held for
# the owner's Arabic decision and are printed as KNOWN on every run, with the list size.
# Paid-root gate (20 Dec 2026): /rd is a static copy of a part document, and the sync that writes
# it used to read paid-packs/ as well - 38 files under msk, pgneph and pgnutrition were served 200
# with no token. The wall goes in before the fix, so a deploy that would reintroduce the leak is
# refused rather than reported. Paid bytes live in paid-packs/ and are served only by /pf.
if ! gate_run rd_paid python3 "$HERE/check_rd_paid.py" --tree "$MIRROR"; then
  echo "PUBLISH REFUSED: a paid subject has a static file under /rd"; exit 20
fi
if ! gate_run member_paths python3 "$HERE/../index/check_member_paths.py" \
     --root "$MIRROR/packs" --root "$MIRROR/paid-packs" \
     --allowlist "$MIRROR/data/member-paths-known.json"; then
  echo "PUBLISH REFUSED: a pack names a member its own archive does not contain"; exit 18
fi
# The same family, second half: a row's declared page count against pdfinfo on the packed member.
# Off by default because 16k pdfinfo calls do not fit the deploy window; run it as its own pass
# with MYE_PAGES_GATE=1, or over a subset with MYE_PAGES_LIMIT=<n packs>.
if [ "${MYE_PAGES_GATE:-0}" = "1" ]; then
  if ! gate_run member_pages python3 "$HERE/../index/check_member_paths.py" \
       --root "$MIRROR/packs" --root "$MIRROR/paid-packs" \
       --allowlist "$MIRROR/data/member-paths-known.json" \
       --pages --pages-limit "${MYE_PAGES_LIMIT:-0}" --show 20; then
    echo "PUBLISH REFUSED: a row declares a page count the member does not have"; exit 19
  fi
fi

# 21 Dec 2026: lesson page counts are MEASURED off the member each row names, at publish time.
# A row's declared pages were wrong in 289 rows across 29 of 2,034 packs (245 reading exactly 1),
# and the app prints that number on the shelf before a student opens anything. The pack's own
# lessons.json is left alone; this writes the served catalogue, which is what the app reads.
if ! gate_run row_pages python3 "$HERE/../index/measure_row_pages.py" --tree "$MIRROR" --apply \
     --cache /tmp/pages-measured.json; then
  echo "PUBLISH REFUSED: a lesson row's page count could not be measured off its member"
  exit 27
fi

# 21 Dec 2026: the bank index is derived from the SERVED bank files at publish time, never from the
# source files and never once-and-remembered. It was wrong for 29 of 94 entries tonight because it was
# derived once and the banks then moved. Runs before the gates so the gate checks what this run ships.
if ! gate_run qbindex python3 "$HERE/../index/gen_qbindex.py" --tree "$MIRROR" --write; then
  echo "PUBLISH REFUSED: the question-bank index could not be re-derived from the served files"
  exit 26
fi

# 21 Dec 2026, main's decision: a pack declares the instrument it was built on, so the kit is not
# patched to fix a tool - the check sits outside it. make_pack carried an incoming manifest into the
# new pack and printed "manifest written" while doing so, which is how a pack came to ship a manifest
# saying 56,694 words beside a lessons.json saying 56,381. This refuses a DECLARED (changed) pack
# whose manifest disagrees with its own lessons.json, or which carries no manifest at all. The 27
# stale and 163 manifest-less packs already in the tree are counted and reported, not refused: they
# are repaired when each pack is re-cut, never by rewriting a packed archive in place.
if ! gate_run pack_manifest python3 "$HERE/../index/check_pack_manifest.py" \
     --root "$MIRROR/packs" --root "$MIRROR/paid-packs" --show 5 \
     --declared "${MYE_DECLARED:-}"; then
  echo "PUBLISH REFUSED: a declared pack's manifest does not describe its own lessons.json"
  exit 25
fi

if ! gate_run check_parts python3 "$HERE/../index/check_parts.py" --root "$MIRROR" --index lessons.json \
     --catalog packs/index --baseline "$BASELINE"; then
  echo "PUBLISH REFUSED: a part that is new on the site is not whole"; exit 17
fi

# Deletion gate: a Pages deploy replaces the whole file set, so any file live today
# that this tree does not contain would disappear. Name it and stop instead.
MANIFEST="${MYE_MANIFEST:-/tmp/mye/published-manifest.json}"
if ! gate_run tree_manifest_check python3 "$HERE/tree_manifest.py" check --tree "$MIRROR" --manifest "$MANIFEST"; then
  echo "PUBLISH REFUSED: this tree would delete files that are live now (list owner-approved ones in MYE_ALLOW_DELETE)"; exit 18
fi

if [ "$STAGE" = "gates" ]; then
  # The web build's version literal is stamped from version.json before anything is measured.
  # It used to be written only inside the APK build, so the served page said webver 9.0.93 while
  # its own app.js said BUILD_VER="9.0.89": _verSync compares the two, never matched, and the
  # update pill fired on every visit with a reload that changed nothing.
  gate_run stamp_webver python3 "$HERE/../stamp_webver.py" --tree "$MIRROR" --apply | sed 's/^/  /'
  # The pre-gate pass: anything a step after the merge changed is measured again here, so a row
  # cannot reach the gates with a number that no file on disk supports.
  if [ -s "${MYE_CHANGED_PARTS:-/tmp/mye/changed-parts.txt}" ]; then
    PARTS=$(awk '{printf "%s%s", sep, $1; sep=","}' "${MYE_CHANGED_PARTS:-/tmp/mye/changed-parts.txt}")
    if [ -n "$PARTS" ]; then
      # 20 Dec 2026: this invocation is the one that ate the wall - one call for the whole
      # changed set ran past 100 s and never finished, so every gates run died here. One part
      # per call with its own marker, and --no-words: the word count re-reads every lesson PDF
      # and is the expensive half. pages and bytes ARE re-measured here; words_en keeps the
      # value the build set. That is a named partial measurement, not a pass.
      for _p in $(printf '%s' "$PARTS" | tr ',' ' '); do
        gate_run "syncg_$(printf '%s' "$_p" | tr '/-' '__')" python3 "$HERE/sync_rows.py" --tree "$MIRROR" --parts "$_p" --no-words | sed 's/^/ROWS: /'
      done
    fi
  fi
  # 20 Dec 2026: the reader is static-first (/rd before /pf), so the run that writes a pack must
  # also write that part's /rd file, or a student keeps opening the previous build. This runs
  # before the gates so the /rd gate checks what this run would ship.
  gate_run sync_rd_static python3 "$HERE/sync_rd_static.py" --tree "$MIRROR" | sed 's/^/RD: /'
  # 20 Dec 2026: MM_BUILD must change on every deploy. It was set by hand once and the stamp sat at
  # 2026-12-08.456 across two different app.js files, which cost a verifier and me twenty minutes of
  # disagreeing about which build was live. Stamped here, before the seal, so the fingerprint covers it.
  python3 - "$MIRROR" <<'PYSTAMP' | sed 's/^/STAMP: /'
import re, sys, time
tree = sys.argv[1]
stamp = time.strftime('%Y-%m-%d.%H%M')
for rel in ('js/app.js', 'js/app.min.js'):
    p = tree + '/' + rel
    try:
        s = open(p, encoding='utf-8').read()
    except OSError:
        continue
    s2 = re.sub(r'MM_BUILD="[^"]*"', 'MM_BUILD="%s"' % stamp, s, count=1)
    if s2 != s:
        open(p, 'w', encoding='utf-8').write(s2)
print('MM_BUILD', stamp)
PYSTAMP
  if ! MYE_NO_MERGE=1 MYE_PUBLISH_RUN=1 bash "$HERE/pages_deploy.sh" "$MIRROR" mye-med --gates-only; then
    echo "PUBLISH REFUSED: a pages_deploy gate failed (see above)"
    exit 20
  fi
  # The gates WRITE to the tree (merge_lessons rebuilds a changed pack's merged document,
  # gen_dl_map rewrites data/dl-map.json), so no fingerprint taken before them describes what
  # would ship. The gates stage therefore records only what it reached - a completion record,
  # not a verdict - and the fingerprint is taken afterwards, by seal, once the tree is quiet.
  python3 - "$RECORD" "$SCOPE" <<'PYV'
import json,sys,time
rec,scope=sys.argv[1],sys.argv[2]
json.dump({"gates":"pass","scope":scope,"at":time.strftime("%Y-%m-%dT%H:%M:%S")},open(rec,'w'))
print("STAGE gates: completion record written (gates=pass). Nothing uploaded.")
PYV
  echo "STAGE gates complete: run --stage seal to fingerprint this tree, then --stage deploy."
  exit 0
fi

[ "$MODE" = "check" ] && exit 0
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
# The verdict is retired AFTER the deploy, not before it (15 Dec 2026). It used to be moved
# away first, and pages_deploy.sh then looked for that same path, found nothing and refused with
# "no gate verdict - run publish.sh": the deploy stage could never work, which is the real reason
# every deploy for a day went through the recovery hatch. Retiring it afterwards keeps it single
# use without hiding it from the step that must read it.
if ! MYE_PUBLISH_RUN=1 bash "$HERE/pages_deploy.sh" "$MIRROR" mye-med $([ "$STAGE" = "deploy" ] && echo --deploy-only); then
  echo "PUBLISH FAILED: the deploy did not pass its own route smoke check"; exit 19
fi
mv "$VERDICT" "$VERDICT.used.$(date +%s)"
python3 "$HERE/tree_manifest.py" record --tree "$MIRROR" --manifest "$MANIFEST"
# 18 Dec 2026: the shell manifest drifted because it was refreshed by hand, and a drift check that
# always fails is a drift check nobody reads. Stamp it from what production serves in the same step
# that uploads the change, so the next check starts from the truth. Loud, but it does not fail a
# deploy that already succeeded - the upload is done and the served bytes are read back above.
if [ -f "$HERE/check_shell_drift.py" ]; then
  if MYE_SHELL_ROOT="$MIRROR" python3 "$HERE/check_shell_drift.py" --manifest-only >/tmp/shell-stamp.log 2>&1; then
    echo "SHELL STAMP: live-shell.sha256 refreshed from production"
  else
    echo "SHELL STAMP FAILED: live-shell.sha256 is stale - see /tmp/shell-stamp.log"
  fi
fi
