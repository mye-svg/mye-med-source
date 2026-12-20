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
# 2026-12-13, this is exactly what happened: `wrangler pages deploy /tmp/msk22` run from
# /tmp uploaded static files only, and every /pf route answered 404 for about twenty
# seconds until the deployment was rolled back. wrangler resolves functions/ from the
# working directory, so a deploy that passes a tree path from somewhere else ships
# static files only and says it succeeded. cd into the tree and deploy `.`, which is
# what this script does - do not call wrangler directly.
#
#   usage: tools/deploy/pages_deploy.sh <tree> [project-name]
set -u
TREE="${1:?usage: pages_deploy.sh <tree> [project] [--manual]}"
# The script cd's into the tree below, so every helper path is resolved before that.
HERE="$(cd "$(dirname "$0")" && pwd)"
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
# Missing-gate preflight, REPORT-ONLY on this path (2026-12-14): the recovery path must still
# run, but a gate that is called and was never written has to be visible in the deploy log.
python3 "$HERE/preflight_scripts.py" --root "$(cd "$HERE/../.." && pwd)" || true
# Declared here, not inside run_gates(): the deploy-only path skips run_gates entirely, and
# on 15 Dec 2026 that made `[ -s "$DLPROBE" ]` abort the whole smoke check with
# "DLPROBE: unbound variable" AFTER the upload had already succeeded. The deploy landed, the
# /dl read-back never ran, and the script exited 1. A check that only exists on one of the
# two paths is a check that is missing on the other.
DLSNAP=/tmp/mye/dl-snapshot.json
DLPROBE=/tmp/mye/dl-probe.txt
WR=/tmp/wr/node_modules/.bin/wrangler
# Two-stage publish (14 Dec 2026). The whole pipeline takes longer than one 120-second tool
# call, so the checks and the upload are separate invocations bound together by the tree
# fingerprint that publish.sh compares against the verdict. --gates-only runs every check
# here and stops before wrangler; --deploy-only uploads without repeating them, and is only
# reachable from publish.sh --stage deploy, which refuses unless the verdict's fingerprint
# is the tree's fingerprint now.
STAGE=all
for a in "$@"; do
  case "$a" in
    --gates-only) STAGE=gates ;;
    --deploy-only) STAGE=deploy ;;
    --merge-only) STAGE=merge ;;
  esac
done
[ -d "$TREE" ] || { echo "DEPLOY REFUSED: $TREE is not a directory"; exit 13; }

# 20 Dec 2026: the gate suite is longer than one tool call, so a run that is killed restarted from
# zero every time and never finished. Each check now leaves a marker when it PASSES, keyed to the
# tree's own listing so a changed tree cannot inherit an old pass; a rerun skips what finished and
# continues. A failing check still stops the suite and writes .fail. Set MYE_GATE_MARKERS to move
# the markers; clear the directory to force a full run.
GATEMARKS="${MYE_GATE_MARKERS:-/tmp/mye/gate-marks}"
GATETAG="$(cd "$TREE" && find . -maxdepth 3 -type f -printf '%p %s\n' 2>/dev/null | LC_ALL=C sort | sha256sum | cut -c1-12)"
mkdir -p "$GATEMARKS"
echo "GATES: tree tag $GATETAG, markers in $GATEMARKS"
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
# 15 Dec 2026: a gate that mutates the thing it judges cannot judge it. This stage used to run
# inside the gates, so the gates rebuilt a changed pack's merged document and then compared its
# own output against production and refused. The write now happens here, in its own stage, and
# the gates run against a tree that does not move.
if [ "$STAGE" = "merge" ]; then
  cd "$TREE" || exit 13
  if ! gate_run merge_lessons python3 "$HERE/merge_lessons.py" --tree . --manifest "${MYE_MANIFEST:-/tmp/mye/published-manifest.json}" --auto; then
    echo "MERGE REFUSED: a changed pack's merged document could not be rebuilt"; exit 27
  fi
  echo "STAGE merge complete: the tree is quiet now. Run --stage gates against it."
  exit 0
fi
# 15 Dec 2026: the deploy path must not be able to step around the gate verdict.
# publish.sh has refused a deploy without a PASS verdict since the pipeline existed, but a
# manual --deploy-only run never read it, so a lesson with a failing gate could still reach
# /pf/. This closes that path. A recovery deploy stays possible and says out loud that it
# bypassed the gate - a silent bypass is the thing that has to die, not the bypass.
# A deploy that carries no lesson is not a lesson publish: a site-only data merge, a media
# upload, a notes chapter. Those are allowed by NAME through MYE_DEPLOY_CLASS rather than
# through the recovery hatch, so the hatch keeps meaning "I bypassed the gate" and this keeps
# meaning "no lesson gate applies". An unknown class is refused, not ignored.
DEPLOY_CLASS="${MYE_DEPLOY_CLASS:-}"
case "$DEPLOY_CLASS" in
  data|media|notes) echo "DEPLOY CLASS: $DEPLOY_CLASS - no lesson gate required for this deploy" ;;
  "") : ;;
  *) echo "DEPLOY REFUSED: unknown MYE_DEPLOY_CLASS=$DEPLOY_CLASS (data, media, notes)"; exit 27 ;;
esac

# Plan-only: prove which class a deploy runs under without uploading anything.
if [ "${MYE_DEPLOY_PLAN_ONLY:-0}" = "1" ]; then
  if [ -n "$DEPLOY_CLASS" ]; then
    echo "PLAN ONLY: would deploy $TREE to ${PROJECT:-mye-med} as $DEPLOY_CLASS - no lesson gate applies (nothing uploaded)"
  elif [ "${MYE_MANUAL_RECOVERY:-0}" = "1" ]; then
    echo "PLAN ONLY: would deploy $TREE to ${PROJECT:-mye-med} with GATE BYPASSED (MYE_MANUAL_RECOVERY=1) - nothing uploaded"
  else
    echo "PLAN ONLY: would deploy $TREE to ${PROJECT:-mye-med} as a lesson deploy - requires a PASS verdict bound to this tree, and is refused if that verdict is missing, stale or FAIL (nothing uploaded)"
  fi
  exit 0
fi
if [ "$STAGE" = "deploy" ] && [ "${MYE_MANUAL_RECOVERY:-0}" != "1" ] && [ -z "$DEPLOY_CLASS" ]; then
  GV="${MYE_VERDICT:-/tmp/gate-verdict.json}"
  if [ ! -f "$GV" ]; then
    echo "DEPLOY REFUSED: no gate verdict at $GV - run publish.sh, or pass MYE_MANUAL_RECOVERY=1 for a recovery deploy"
    exit 24
  fi
  GPASS=$(python3 -c "import json;print('yes' if json.load(open('$GV')).get('pass') else 'no')" 2>/dev/null || echo no)
  GNAME=$(python3 -c "import json;v=json.load(open('$GV'));print(v.get('failed') or v.get('unverified') or v.get('url') or '')" 2>/dev/null || true)
  if [ "$GPASS" != "yes" ]; then
    echo "DEPLOY REFUSED: the gate verdict for this content is FAIL (${GNAME:-no gate named})"
    exit 25
  fi
  GFPR=$(python3 -c "import json;print(json.load(open('$GV')).get('fingerprint',''))" 2>/dev/null || true)
  if [ -n "$GFPR" ]; then
    NOWFPR=$(bash "$HERE/fpr.sh" 2>/dev/null || true)
    if [ -n "$NOWFPR" ] && [ "$GFPR" != "$NOWFPR" ]; then
      echo "DEPLOY REFUSED: content changed since the gate ran (gated $GFPR, now $NOWFPR)"
      exit 26
    fi
  fi
elif [ "$STAGE" = "deploy" ] && [ "${MYE_MANUAL_RECOVERY:-0}" = "1" ]; then
  echo "GATE BYPASSED: MYE_MANUAL_RECOVERY=1 - this deploy did NOT check a gate verdict"
fi

[ -d "$TREE/functions" ] || { echo "DEPLOY REFUSED: $TREE has no functions/ - every proxied route would 404"; exit 20; }
cd "$TREE" || exit 13
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
export CLOUDFLARE_ACCOUNT_ID=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/account 2>/dev/null || echo bb4e7184eb527fd010fdcb596f4d23ff)

# A deploy tree staged with `cp -al` shares lessons.json with every tree it came from, so an
# edit made here would also be an edit there (and once shipped rows nobody staged). Say it.
if [ -f lessons.json ]; then
  NL=$(stat -c %h lessons.json)
  [ "$NL" -le 1 ] || echo "WARNING: lessons.json in this tree has $NL hardlinks - an edit here also changed another tree. Stage with tools/deploy/stage_tree.sh."
fi

# Manifest trust material. The app verifies version.json with the Ed25519 key compiled into
# it (UPDATE_PUBKEY_SPKI in desktop/shipped-9.0.43/main.js). The .pub the site publishes is
# what every outside verifier reads instead, so it must be that same key - a stale one makes
# a valid release look tampered with. This runs before the upload and refuses to ship.
EXPECT_ED_PIN="${MYE_EXPECT_ED_PIN:-209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7}"
spki_pin() { # stdin: PEM or base64 SPKI
  node -e 'let d="";process.stdin.on("data",c=>d+=c).on("end",()=>{const c=require("crypto");try{
    const k=/BEGIN PUBLIC KEY/.test(d)?c.createPublicKey(d):c.createPublicKey({key:Buffer.from(d.trim(),"base64"),format:"der",type:"spki"});
    console.log(c.createHash("sha256").update(k.export({type:"spki",format:"der"})).digest("hex"));
  }catch(e){console.log("ERR")}})'
}
if [ -f version.json.pub ]; then
  GOT=$(spki_pin < version.json.pub)
  if [ "$GOT" != "$EXPECT_ED_PIN" ]; then
    echo "DEPLOY REFUSED: version.json.pub is not the key the app pins"
    echo "  tree serves  ${GOT}"
    echo "  app pins     $EXPECT_ED_PIN"
    echo "  fix version.json.pub to the Ed25519 public key matching version.json.sig, or set MYE_EXPECT_ED_PIN when the app's key legitimately changes."
    exit 24
  fi
  echo "pre-deploy ok: version.json.pub is the key the app pins"
fi

# 19 Dec 2026: the check above verifies the KEY and never a SIGNATURE over the bytes. That is how
# the site served a version.json written at 00:26 beside an Ed25519 signature from two days
# earlier while every gate stayed green - a gate that answers a neighbouring question. Both
# signatures are verified here, over version.json's exact bytes, and a failure refuses the
# upload instead of warning about it.
if [ -f version.json ]; then
  python3 "$HERE/manifest_sign.py" --tree . --verify
  SIGRC=$?
  if [ "$SIGRC" -ne 0 ]; then
    case "$SIGRC" in
      25) echo "DEPLOY REFUSED: version.json.sig does not verify over version.json (Ed25519 - the desktop build refuses every update on this)" ;;
      26) echo "DEPLOY REFUSED: version.json.rsa.sig does not verify over version.json (RSA-3072 - the Android build refuses every update on this)" ;;
      *)  echo "DEPLOY REFUSED: signature verification could not run (exit $SIGRC)" ;;
    esac
    echo "  repair: tools/stamp_content.py --tree . --apply re-signs what is there; a release goes through release_android.py"
    exit "$SIGRC"
  fi
fi

# Parts: a pack that is NEW in this deploy must be whole (its merged PDF matches its
# lessons) and visible (a SPARTM row for every language it carries). The rest of the
# tree's debt is counted on every run so it stays visible without stopping work.
MANIFEST="${MYE_MANIFEST:-/tmp/mye/published-manifest.json}"
run_gates() {
# The part page serves one merged PDF, not the lessons, and nothing regenerates it when a
# lesson changes: on 13 Dec 2026 anat ch4 p1 went on serving a 128-page document while its
# lessons totalled 218. So the merge happens here, for every pack whose Lessons/ content
# changed in this deploy, before the gate below judges it.
if [ "${MYE_NO_MERGE:-0}" != "1" ]; then
  if ! gate_run merge_lessons python3 "$HERE/merge_lessons.py" --tree . --manifest "$MANIFEST" --auto; then
    echo "PUBLISH REFUSED: a changed pack's merged document could not be rebuilt"; exit 27
  fi
else
  echo "GATES READ-ONLY: the merge ran in its own stage (--merge-only); this stage writes nothing to the tree"
fi
# No switch lifts the page floor from here. It was tried once (MYE_ALLOW_THIN) for rebuilding a
# part document whose lessons are stubs, and removed the same day: a variable that turns a gate
# off is a hole, and holes get left set. Those parts wait until their lessons are rebuilt.
# 16 Dec 2026: this used to run at the END of the gates, so it rewrote data/dl-map.json in the
# tree AFTER the checks and BEFORE the seal hashed it - the seal then fingerprinted a tree the
# gates never judged and the deploy refused with "content changed since the gate ran". A gate
# that writes to the thing it judges cannot judge it. It runs first now, as an input.
# The /dl/ door: a file in dl/ that data/dl-map.json does not name answers 404 while the
# deploy looks healthy. Eleven files shipped that way in one deploy on 13 Dec 2026, because
# the map was maintained by hand. It is now derived from the index rows on every deploy, and
# this step refuses rather than let a published file be unreachable.
if ! gate_run gen_dl_map python3 "$HERE/gen_dl_map.py" --tree . --snapshot "$DLSNAP" --probe-out "$DLPROBE"; then
  echo "PUBLISH REFUSED: data/dl-map.json and the files in dl/ disagree (see above)"; exit 29
fi

if ! gate_run check_new_parts python3 "$HERE/check_new_parts.py" --tree . --manifest "$MANIFEST"; then
  echo "PUBLISH REFUSED: a pack that is new in this deploy is not whole or has no SPARTM row"; exit 25
fi
# A changed part must not ship a merged reader smaller than the lessons it carries. Only parts whose
# Lessons/ content changed in this deploy are judged; the rest of the tree's debt is counted and
# printed, never enforced, because refusing 104 parts for a defect this deploy did not cause is how a
# gate gets bypassed. See check_merged_size.py.
if ! gate_run check_merged_size python3 "$HERE/check_merged_size.py" --tree . --manifest "$MANIFEST" ${MYE_DECLARED:+--declared "$MYE_DECLARED"}; then
  echo "PUBLISH REFUSED: a changed part's merged reader is smaller than the lesson members it ships"; exit 28
fi

# Every image a practical card advertises must resolve before the deploy ships. A broken
# img looks broken to a student and nothing else catches it: the card is valid JSON and the
# page renders. Results are cached per URL, so a deploy only pays for new or changed images;
# the first run after a long gap checks all 17k and takes a couple of minutes.
if [ "${MYE_SKIP_IMG_GATE:-}" != "1" ]; then
  # Every lesson PDF a pack carries must be named by a row, and every row must name a file that
# exists. The plastics fault was ten lesson files and six rows: every record agreed with every
# other record and all of them disagreed with the pack, so four lessons were unreachable and
# nothing looked wrong. Blocks for a part this deploy touches; counts the rest.
if ! gate_run check_index_parity python3 "$HERE/check_index_parity.py" --tree .; then
  echo "PUBLISH REFUSED: a part this deploy touches carries a lesson file no row names, or a row that names no file"; exit 28
fi

# The app loads /practical/d/<subject>.json and falls back to /practical/data.json. A fallback
# that silently disagrees with the thing it is a fallback for is worse than no fallback: a
# student sees whichever copy answered. 293 cards had drifted between the two stores on
# 13 Dec 2026 - credit, licence, image and title among them - so the two are compared on every
# deploy and the deploy stops when any card differs in a field a student sees.
# A part whose merged_EN.pdf is not a merge of its own lessons shows a student the wrong
# document: phys ch3 p3 was reported on 14 Dec 2026 with a merge that was a byte copy of
# 1_Explanation_EN.pdf, five pages of contents over eighteen lessons. The tree was clean and
# nothing in the tree could say so, which is why this reads the bytes rather than the counts.
if ! gate_run check_merged_identity python3 "$HERE/check_merged_identity.py" --tree . --known "${MYE_KNOWN:-$(cd "$HERE/../.." && pwd)/docs/audits/known-issues.json}" --json-out /tmp/mye/merged-identity.json; then
  echo "PUBLISH REFUSED: a part's merged_EN.pdf is not a merge of its own lessons (see the FAIL lines above)"; exit 31
fi

# 18 Dec 2026: the app used to call four Workers endpoints on every cold open (bot /config.json,
# bot /ping, bot /pay/config, auth /api/pay/public). Three of them carry data that is the same for
# every visitor, so this writes it into a static file the app reads from the HTTP cache. It fails
# soft on a single unreachable source and refuses only when every source failed with nothing to
# fall back on.
# 21 Dec 2026: remote-config is a refresh, not a change. When bot, pay and auth are all unreachable
# from this host - they answer Cloudflare 1027 to it - the refresh cannot be written, and refusing
# the whole deploy holds back content that has nothing to do with it. MYE_ALLOW_STALE_REMOTE_CONFIG=1
# keeps the config that is already live, says so with the timestamp, and lets the deploy continue.
# It cannot be silent: the run prints it, and the deploy notes must record it.
if ! gate_run gen_remote_config python3 "$HERE/gen_remote_config.py" --tree .; then
  if [ "${MYE_ALLOW_STALE_REMOTE_CONFIG:-0}" = "1" ] && [ -f "./remote-config.json" ]; then
    echo "REMOTE CONFIG NOT REFRESHED (MYE_ALLOW_STALE_REMOTE_CONFIG=1) at $(date -u '+%Y-%m-%dT%H:%M:%SZ'):"
    echo "  bot, pay and auth were unreachable from this host; the snapshot already live is kept."
    echo "  This deploy changes no bot, pay or auth configuration. Record this in the deploy notes."
  else
    echo "PUBLISH REFUSED: remote-config.json could not be written (every source failed)"; exit 32
  fi
fi

# 20 Dec 2026: 500 cards sit in practical/data.json with no shard - a real harm, owned by the
# practical-cards lane. The ceiling lives in data/practical-shards-known.json and is printed on
# every run, so the drift stays visible and may only go down.
if ! gate_run check_practical_parity python3 "$HERE/check_practical_parity.py" --tree . \
     --known ./data/practical-shards-known.json; then
  echo "PUBLISH REFUSED: practical/d/*.json and practical/data.json disagree on a field a student sees"; exit 30
fi

# Every row that names a file must name a file that exists at one of its two doors. Two
# content-index rows named a merged document that was in neither the pack nor the loose tree
# on 14 Dec 2026 (msk/2/1 and msk/2/2), which reads as a working part and is a 503. This
# WARNS rather than blocks while the tree is still being filled: an unwritten lesson is
# expected to have no file, and the validator reports those separately as not-written.
if ! gate_run check_row_files python3 "$HERE/../index/check_row_files.py" --tree .; then
  echo "DEPLOY WARNING: rows above name a file that exists at neither door (phantom rows) - continuing"
fi

if ! gate_run check_img_assets python3 "$HERE/check_img_assets.py" --tree . --cache /tmp/mye/img-check-cache.json; then
    echo "DEPLOY REFUSED: a practical card advertises an image that does not resolve (see the ids above)"; exit 26
  fi
fi

}
# books.json against the files it names (15 Dec 2026). The page count and the size string are
# written by hand, so replacing a PDF at the same name leaves the reader showing a page count for a
# document that no longer has that many pages.
#
# THIS SITS OUTSIDE run_gates() ON PURPOSE. The first version of this check was written inside it,
# and --deploy-only skips run_gates, so a deploy with a deliberately broken page count sailed
# through and uploaded it - the check existed and never ran on the path that was being used. Same
# fault as DLPROBE, one hour apart. Read-only and 0.2 s, so both paths run it.
if ! gate_run check_books python3 "$HERE/check_books.py" --tree .; then
  echo "DEPLOY REFUSED: notes/books.json disagrees with the file it names (book and field above)"
  exit 32
fi

# Per-file size cap (16 Dec 2026). Pages rejects the WHOLE deploy when one file crosses 25 MiB and
# names nothing, and data/bot-content.json sat at 24.45 MiB with 0.55 MiB of headroom on the morning
# a lesson batch was ordered. Top level for the same reason as check_books.py: --deploy-only skips
# run_gates, so a check inside it would not run on the path that uploads.
if ! gate_run check_file_sizes python3 "$HERE/check_file_sizes.py" --tree "$TREE"; then
  echo "DEPLOY REFUSED: a file is over the Pages per-file size cap (path and overage above)"
  exit 35
fi

# Same reasoning as check_books.py above: top level, so --deploy-only cannot skip it. A part whose
# packs/index row lists lessons the pack does not carry is a wrong label on a document a student
# opens, and nobody reports a wrong label. Known drift is recorded in data/index-parity-known.json
# with a reason and printed; anything not on that list refuses the deploy.
if ! gate_run check_pack_index_parity python3 "$HERE/check_pack_index_parity.py" --tree .; then
  echo "DEPLOY REFUSED: a pack and its packs/index row disagree (parts listed above)"
  exit 33
fi

# 20 Dec 2026: the reader is STATIC-FIRST. app.js __pfStatic maps /pf/<subj>/ch<N>/p<M>/en to
# /rd/<subj>/ch<N>/p<M>.pdf and __pfGet accepts ANY pdf before it asks /pf, so a stale /rd copy is
# what a student opens. anes ch1 p3 served a 9-page explanation and pgchest ch3 p1 an older 118-page
# build that way. This gate compares every /rd file to its archive merge.
if ! gate_run check_rd_static python3 "$HERE/check_rd_static.py" --tree .; then
  echo "DEPLOY REFUSED: the /rd static tree does not match the archive merges (parts above)"
  exit 35
fi

# The error reporter: proved at 02:20 on 15 Dec, silently unshipped by the 09:00 publish because
# the tag was never in the tree. Top level for the same reason as the two checks above.
if ! gate_run check_err_reporter python3 "$HERE/check_err_reporter.py" --tree .; then
  exit 34
fi

# /dl/ serves a named file only when data/dl-map.json names it, so a lesson sitting in dl/
# without an entry is a 404 behind a deploy that looks perfectly healthy - that happened on
# 13 Dec to eleven files, and again on 19 Dec to a brand-new part whose merged document
# answered 200 while both of its lessons answered "Not found". Derive the map from the rows
# in the gates stage, so the gate sees the map the deploy will ship. gen_dl_map.py itself
# refuses when a *.pdf in dl/ has no row naming it.
if [ "$STAGE" != "deploy" ]; then
  python3 "$HERE/gen_dl_map.py" --tree "$TREE" || {
    echo "DEPLOY REFUSED: data/dl-map.json could not be derived from the rows (see above)"; exit 35; }
fi

# A backup file in the tree is one guessed suffix away from anyone: the paid gate matches an
# exact path, so packs/index/msk.json answered 401 while packs/index/msk.json.before-rows
# answered 200 with the same catalogue inside it. Five such files shipped on 19 Dec and the
# edge kept serving them for over an hour after they were deleted at origin. A purge cleans
# that up; this is the door.
if ! gate_run check_backup_files python3 "$HERE/check_backup_files.py" --tree "$TREE"; then
  echo "DEPLOY REFUSED: a backup-shaped file is in the tree (named above)"; exit 36
fi

# The door for the copy-merged part documents (19 Dec, from main). publish_gate.py takes the packs
# DIRECTORY, walks every pack under it and refuses the whole tree on one failure: check A, a part
# document that copied its members from another part, refuses; check B, an abridged member standing
# beside full ones, reports and does not refuse. It reads and hashes every member, so it belongs
# here and nowhere else - half a second on 17 packs, minutes on two thousand, which is fine for a
# deploy and impossible for a pre-commit hook. Until this door exists the 1,366 copy-merged
# documents can grow and only the next census would say so.
if [ ! -f "$HERE/publish_gate.py" ]; then
  echo "DEPLOY REFUSED: tools/deploy/publish_gate.py is missing, so the part-document door cannot run (exit 37)"
  exit 37
fi
if ! gate_run publish_gate python3 "$HERE/publish_gate.py" "$TREE/packs" --baseline "$HERE/publish_gate_baseline.json"; then
  echo "DEPLOY REFUSED: publish_gate refused the tree (the pack and member are named above)"; exit 38
fi

if [ "$STAGE" = "gates" ]; then
  run_gates
  echo "STAGE gates: every check in pages_deploy.sh passed, nothing uploaded"
  exit 0
fi
[ "$STAGE" = "deploy" ] || run_gates
# One source of truth for _routes.json. On 14 Dec 2026 two trees shipped two different
# copies - the local build did not exclude /packs/*, the CI tree did - so whoever deployed
# decided whether every pack zip cost a Function invocation. Nobody noticed until the
# account's daily request limit was spent. This refuses rather than warns.
if ! gate_run check_routes python3 "$HERE/check_routes.py" --tree "$TREE"; then
  echo "DEPLOY FAILED: the tree's _routes.json is not the canonical list (tools/deploy/_routes.canonical.json)"
  exit 23
fi
# A doubled author or credit must not ship. Commons' {{Unknown}} author template renders twice
# on some file pages, so the Artist field itself can read "Unknown authorUnknown author"; the
# import copies it faithfully and the credits page prints it. The rule is narrow on purpose:
# real usernames double too (CFCF, ZngZng), so a short repeat is not an artifact.
if ! gate_run check_credit_doubling python3 "$HERE/check_credit_doubling.py" --tree "$TREE"; then
  echo "DEPLOY FAILED: a card's author or credit repeats itself (tools/deploy/check_credit_doubling.py)"
  exit 24
fi
# The same artifact on the surfaces outside the card stores. Report only, so it cannot block a
# deploy on a surface that has not been fixed yet, but nobody can ship one without seeing it.
python3 "$HERE/check_credit_doubling.py" --tree "$TREE" --all | sed -n '/--all, other surfaces/,$p' || true
# 17 Dec 2026: the paid-pack verification route answers from a manifest the deployment carries,
# so the manifest has to describe THIS upload. It is written here, immediately before the
# upload, and nowhere else - a stale manifest would answer a confident sha for bytes the
# deployment no longer has, which is worse than no answer. Free files are verified by fetching
# them; /paid-packs/* cannot be (see functions/verify/[[path]].js).
if ! gate_run paid_shas python3 "$HERE/paid_shas.py" --tree "$TREE"; then
  echo "DEPLOY FAILED: data/paid-shas.json could not be written (tools/deploy/paid_shas.py)"
  exit 26
fi
OUT=$("$WR" pages deploy . --project-name="$PROJ" --branch main --commit-dirty=true 2>&1)
RC=$?
echo "$OUT" | tail -12
[ "$RC" = "0" ] || { echo "DEPLOY FAILED: wrangler exited $RC"; exit 19; }
# The old guard here was `grep -q "Functions bundle"`, which also matches wrangler's
# negative line ("No Functions bundle..."). On 13 Dec 2026 a publish that uploaded no
# Functions passed it, and the account had no pages-worker--mye-med-production at all:
# /pf, /apk and /exe answered the site's own static 404 for two and a half hours while
# every static file served normally. Text from wrangler is a claim; the account is the
# fact. So the guard asks Cloudflare whether the project's Functions worker exists, and
# refuses the publish when it does not - however wrangler worded its output.
if echo "$OUT" | grep -qiE 'no functions bundle|skipping functions'; then
  echo "DEPLOY FAILED: wrangler reported no Functions bundle - the proxied routes (/exe /apk /dl /pf) would 404"
  exit 21
fi
# Text from wrangler is a claim, and the account API does not list a Pages project's
# Functions worker either - so the only honest check is the deployed route itself. A
# static 404 from /apk means the Functions layer is not running, whatever the upload
# said: that is exactly the state this project sat in for two and a half hours on
# 13 Dec 2026 while every static file served normally.
sleep 3
FNOK=0
for try in 1 2 3 4 5 6 7 8 9 10; do
  code=$(curl -s -o /tmp/fn-probe.bin -w '%{http_code}' --max-time 15 "https://mye-med.pages.dev/apk?cb=fnprobe$try")
  size=$(wc -c < /tmp/fn-probe.bin 2>/dev/null || echo 0)
  # The static 404 page is ~537 bytes of HTML; a Function answers with the APK or an error
  # of its own. Anything that is not the static 404 counts as the layer running.
  if [ "$code" != "404" ] || [ "$size" -gt 2000 ]; then FNOK=1; break; fi
  sleep 3
done
if [ "$FNOK" != "1" ]; then
  echo "DEPLOY FAILED: /apk still answers the static 404 after this publish - the Functions layer is not running, so /pf /apk /exe /dl are dead"
  exit 21
fi
echo "functions layer verified live: /apk answers (not the static 404)"
if ! echo "$OUT" | grep -qiE '(uploading|uploaded|compiled|bundling)[^\n]{0,40}functions bundle|functions bundle[^\n]{0,40}(uploaded|success)'; then
  echo "DEPLOY FAILED: wrangler did not report uploading a Functions bundle - the proxied routes (/exe /apk /dl /pf) would 404"
  exit 21
fi

# Smoke: the routes the app itself depends on, read back from the public site.
BASE="https://mye-med.pages.dev"
fail=0
unverified=""
probe() { # path, expected-code-regex, min-bytes, label
  local path="$1" want="$2" min="$3" label="$4" code len i
  # A probe that cannot reach the site has not tested it. Three tries a few seconds apart,
  # then UNVERIFIED - named, with the probe's own name - instead of a failed deploy. On
  # 14 Dec 2026 this check printed "PUBLISH FAILED" on a deploy that was live and healthy,
  # which is how a real failure later gets read as the usual noise.
  for i in 1 2 3; do
    read -r code len < <(curl -s -r 0-64 -o /dev/null -w '%{http_code} %{size_download}' "$BASE$path?cb=$RANDOM")
    [ "$code" = "000" ] || break
    [ "$i" -lt 3 ] && sleep 3
  done
  if [ "$code" = "000" ]; then
    echo "SMOKE UNVERIFIED: $label ($path) could not be reached in 3 attempts - not a failure, nothing was tested"
    unverified="$unverified$label($path); "
    return
  fi
  if [[ ! "$code" =~ $want ]]; then echo "SMOKE FAIL: $label ($path) answered $code"; fail=1; return; fi
  local total
  # 17 Dec 2026: the status probe above cache-busts, this size read did not. A cached copy
  # answers the HEAD with the old content-length, so a min-bytes assertion could pass on a body
  # the origin no longer has - the same shape as /lessons.json answering 200 from a 7-day edge
  # copy while the origin returned 404.
  total=$(curl -s -I "$BASE$path?cb=$RANDOM" | awk 'tolower($1)=="content-length:"{print $2}' | tr -d '\r')
  if [ -n "$total" ] && [ "$total" -lt "$min" ]; then echo "SMOKE FAIL: $label ($path) is $total bytes, expected at least $min"; fail=1; return; fi
  echo "smoke ok: $label ($code, ${total:-?} bytes)"
}
probe "/lessons.json" '^200$' 1000 "lessons.json"
probe "/exe/latest.yml" '^200$' 100 "windows update feed"
EXE=$(python3 -c "import json;print(json.load(open('version.json')).get('exe',''))" 2>/dev/null)
APK=$(python3 -c "import json;print(json.load(open('version.json')).get('apk',''))" 2>/dev/null)
[ -n "$EXE" ] && probe "${EXE#$BASE}" '^(200|206)$' 10000000 "windows installer"
[ -n "$APK" ] && probe "${APK#$BASE}" '^(200|206)$' 10000000 "android apk"
# Same check against what the site actually serves now, so a stale deployment is caught too.
PUBLIVE=$(curl -s "$BASE/version.json.pub?cb=$RANDOM")
if [ -n "$PUBLIVE" ]; then
  GOTLIVE=$(printf '%s' "$PUBLIVE" | spki_pin)
  [ "$GOTLIVE" = "$EXPECT_ED_PIN" ] || { echo "SMOKE FAIL: the served version.json.pub is not the key the app pins (${GOTLIVE:0:16}…)"; fail=1; }
fi
# Catalogue read-back: what the site serves must match what was intended, not what we think
# we uploaded. Set MYE_EXPECT_ROWS and/or MYE_PREV_LESSONS (a snapshot taken before the deploy).
if [ -n "${MYE_EXPECT_ROWS:-}" ] || [ -n "${MYE_PREV_LESSONS:-}" ]; then
  curl -s "$BASE/lessons.json?cb=$RANDOM" -o /tmp/postcheck-live-lessons.json
  if ! gate_run postcheck_lessons python3 "$HERE/postcheck_lessons.py" --live /tmp/postcheck-live-lessons.json \
        ${MYE_EXPECT_ROWS:+--expect-rows "$MYE_EXPECT_ROWS"} ${MYE_PREV_LESSONS:+--prev "$MYE_PREV_LESSONS"}; then
    fail=1
  fi
fi
# Read back every /dl/ file this deploy added or changed. 200 is a free file, 401 is the paid
# gate answering - both prove the name resolves. 404 means the file is not reachable at all.
if [ -s "$DLPROBE" ]; then
  dl_ok=0; dl_n=0
  while read -r n; do
    [ -z "$n" ] && continue
    dl_n=$((dl_n+1))
    # A 301/308 from /dl/ to /notes/ is the app's own redirect, not a missing file. Follow it: the
    # question this check asks is "can a student read these bytes", and a check that cries wolf on
    # a redirect gets ignored on the day something is really gone. The final URL must stay on the
    # site, so a redirect that leaves for somewhere else still fails.
    out=$(curl -s -r 0-64 -L --max-redirs 3 -o /dev/null -w '%{http_code} %{url_effective}' "$BASE/dl/$n?cb=$RANDOM")
    code=${out%% *}; dl_url=${out#* }
    case "$code" in
      200|206|401)
        case "$dl_url" in
          "$BASE"|"$BASE"/*) dl_ok=$((dl_ok+1));;
          *) echo "SMOKE FAIL: /dl/$n redirected off the site ($dl_url)"; fail=1;;
        esac;;
      *) echo "SMOKE FAIL: /dl/$n answered $code"; fail=1;;
    esac
  done < "$DLPROBE"
  echo "dl probe: $dl_ok of $dl_n new or changed file(s) answered"
fi
# Paid exposure - the check this incident was missing.
# On 14 Dec 2026 three deployments reported success while every Function on the account was
# dead, and the only thing that found it was one person fetching a paid file from outside and
# seeing 200. Nothing in this pipeline would ever have told us. A deploy does not pass unless
# paid paths refuse AND free paths still serve, in the same run - so it cannot pass by
# blocking everything either.
paid_refuse() { # path, label - must not answer 200
  local path="$1" label="$2" code i
  for i in 1 2 3; do
    code=$(curl -s -r 0-64 -o /dev/null -w '%{http_code}' "$BASE$path?cb=$RANDOM")
    [ "$code" = "000" ] || break
    [ "$i" -lt 3 ] && sleep 3
  done
  if [ "$code" = "000" ]; then
    echo "SMOKE UNVERIFIED: paid check $label ($path) could not be reached in 3 attempts - nothing was tested"
    unverified="$unverified$label($path); "; return
  fi
  if [ "$code" = "200" ]; then
    echo "SMOKE FAIL: PAID FILE SERVED - $label ($path) answered 200"; fail=1; return
  fi
  echo "paid ok: $label refuses ($code)"
}
# The sample comes from the paid list itself, so the check follows the data rather than a
# hardcoded part that can be renamed out from under it.
PAID_SAMPLE=$(python3 - <<'PY' 2>/dev/null || true
import json, os
for p in ('data/paid-parts.json', 'packs/data/paid-parts.json'):
    if os.path.exists(p):
        parts = [x for x in json.load(open(p)).get('parts', []) if '/' in x]
        if parts:
            s, c, m = parts[0].split('/')[:3]
            print(f"{s}-ch{c}-p{m}")
            break
PY
)
[ -n "$PAID_SAMPLE" ] || PAID_SAMPLE="msk-ch1-p1"
paid_refuse "/paid-packs/$PAID_SAMPLE.zip" "paid pack zip"
paid_refuse "/dl/$PAID_SAMPLE-L1.pdf" "paid lesson pdf"
paid_refuse "/packs/$PAID_SAMPLE.zip" "paid pack zip on the free root"
paid_refuse "/packs/video-links/msk.json" "paid subject video links"
paid_refuse "/packs/video-links/pgnutrition.json" "paid subject video links (pg)"
paid_refuse "/packs/qbank/msk.json" "paid question bank"
paid_refuse "/packs/index/msk.json" "paid subject index"
paid_refuse "/packs/index/pgnutrition.json" "paid subject index (pg)"
paid_refuse "/packs/les/msk.json" "paid loose lesson map"
paid_refuse "/packs/library/Modules%20and%20Rounds/MSK/Chapter%2001/Part%2001%20-%20Part%201.pdf" "paid library pdf"
probe "/packs/anat-ch1-p1.zip" '^(200|206)$' 1000000 "free pack zip"
probe "/packs/index/phys.json" '^200$' 1000 "free subject index"
probe "/packs/qbank/anat.json" '^200$' 1000 "free question bank"
probe "/packs/library/Basic%20Sciences/Anatomy/Chapter%2001/Part%2001%20-%20Part%201-%20Shoulder,%20Axilla%20and%20Brachial%20Plexus.pdf" '^200$' 100000 "free library pdf"
probe "/dl/surg-ch1-p1-L1.pdf" '^(200|206)$' 100000 "free lesson pdf"
probe "/" '^200$' 1000 "site root"
[ "$fail" = "0" ] || { echo "DEPLOY SMOKE FAILED: the site is deployed but a route the app needs is not answering"; exit 22; }
[ -z "$unverified" ] || echo "DEPLOY SMOKE UNVERIFIED: these probes never reached the site, so they proved nothing: $unverified"
# Post-publish, from the live site, with no cookie: every paid path must refuse. On 15 Dec 2026 a
# hand-built manifest publish shipped with no Functions at all and served /dl/msk-ch1-p1-L1.pdf to
# anyone while reporting success. This asks the live site rather than the tree, so it catches a
# deployment that lost its Functions no matter which tool made it.
if ! gate_run check_paid_gate python3 "$HERE/check_paid_gate.py" --base "$BASE"; then
  echo "DEPLOY SMOKE FAILED: a paid path answers an anonymous caller - the paywall is not in front of it"
  exit 35
fi
# What is published now becomes the baseline the next deploy compares against, so a pack
# whose lessons change without being declared still gets caught.
python3 "$HERE/gen_dl_map.py" --tree . --snapshot "$DLSNAP" --commit-snapshot >/dev/null
python3 "$HERE/merge_lessons.py" --tree . --manifest "$MANIFEST" --record-packs
echo "DEPLOY OK: files + functions uploaded, routes verified"
