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

# Parts: a pack that is NEW in this deploy must be whole (its merged PDF matches its
# lessons) and visible (a SPARTM row for every language it carries). The rest of the
# tree's debt is counted on every run so it stays visible without stopping work.
MANIFEST="${MYE_MANIFEST:-/tmp/mye/published-manifest.json}"
# The part page serves one merged PDF, not the lessons, and nothing regenerates it when a
# lesson changes: on 13 Dec 2026 anat ch4 p1 went on serving a 128-page document while its
# lessons totalled 218. So the merge happens here, for every pack whose Lessons/ content
# changed in this deploy, before the gate below judges it.
if ! python3 "$(dirname "$0")/merge_lessons.py" --tree . --manifest "$MANIFEST" --auto; then
  echo "PUBLISH REFUSED: a changed pack's merged document could not be rebuilt"; exit 27
fi
# MYE_ALLOW_THIN=1 lets a deliberately thin pack through the page floor. It exists for one
# case: rebuilding a part DOCUMENT for a part whose lessons are already stubs, where the floor
# would refuse a pack whose lessons nobody touched. The reason must be in the report.
if ! python3 "$(dirname "$0")/check_new_parts.py" --tree . --manifest "$MANIFEST" ${MYE_ALLOW_THIN:+--allow-thin}; then
  echo "PUBLISH REFUSED: a pack that is new in this deploy is not whole or has no SPARTM row"; exit 25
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
if ! python3 "$(dirname "$0")/check_index_parity.py" --tree .; then
  echo "PUBLISH REFUSED: a part this deploy touches carries a lesson file no row names, or a row that names no file"; exit 28
fi

if ! python3 "$(dirname "$0")/check_img_assets.py" --tree . --cache /tmp/mye/img-check-cache.json; then
    echo "DEPLOY REFUSED: a practical card advertises an image that does not resolve (see the ids above)"; exit 26
  fi
fi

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
  if ! python3 "$(dirname "$0")/postcheck_lessons.py" --live /tmp/postcheck-live-lessons.json \
        ${MYE_EXPECT_ROWS:+--expect-rows "$MYE_EXPECT_ROWS"} ${MYE_PREV_LESSONS:+--prev "$MYE_PREV_LESSONS"}; then
    fail=1
  fi
fi
[ "$fail" = "0" ] || { echo "DEPLOY SMOKE FAILED: the site is deployed but a route the app needs is not answering"; exit 22; }
# What is published now becomes the baseline the next deploy compares against, so a pack
# whose lessons change without being declared still gets caught.
python3 "$(dirname "$0")/merge_lessons.py" --tree . --manifest "$MANIFEST" --record-packs
echo "DEPLOY OK: files + functions uploaded, routes verified"
