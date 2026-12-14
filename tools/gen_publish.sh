#!/bin/bash
# Publish one generated part, and then the site.
#
# This used to end with a direct `wrangler pages deploy`, which is how deploys went around every gate
# for two days without anything failing. It now ends with publish.sh, so the gates run and the tree
# gets the stamp the deploy demands.
#
#   gen_publish.sh SID CH P              publish for real
#   gen_publish.sh --dry-run SID CH P    do everything that has no side effect, run the gates, and show
#                                        that the deploy refuses without a stamp. Nothing is uploaded,
#                                        content-index.json is not rewritten, and the deploy tree is not
#                                        touched.
W="${MYE_WORK:-${TMPDIR:-/tmp}/mye}"; export MYE_WORK="$W"
# Absolute, because this script changes directory before it calls anything: a relative tools/deploy
# stops resolving the moment it does.
HERE="$(cd "$(dirname "$0")" && pwd)"
set -e
DRY=""
if [ "${1:-}" = "--dry-run" ]; then DRY=1; shift; fi
SID=$1;CH=$2;P=$3;N=$SID-ch$CH-p$P.zip
cd "$W"

if [ -n "$DRY" ]; then
  echo "DRY RUN: no GitHub upload, no content-index rewrite, no copy into the deploy tree."
  echo "DRY RUN: part would be $N"
else
  EX=$(NAME=$N python3 - <<'PY'
import os
exec(open(os.environ['MYE_WORK']+'/relswap.py').read().split("swaps=")[0])
print('yes' if os.environ['NAME'] in {a['name'] for a in assets()} else 'no')
PY
)
  if [ "$EX" = "yes" ]; then timeout 90 python3 relswap.py $N=$W/$N content-index.json=$W/cvsw12/dist/content-index.json 2>&1|tail -2
  else
   NAME=$N python3 - <<'PY'
import os
exec(open(os.environ['MYE_WORK']+'/relswap.py').read().split("swaps=")[0])
N=os.environ['NAME'];d=open(os.environ['MYE_WORK']+'/'+N,'rb').read()
s,r=req('https://uploads.github.com/repos/mye-svg/mye-med/releases/458770802/assets?name='+N,'POST',d,'application/octet-stream')
print(s,r['size']==len(d),r['state'])
PY
   timeout 60 python3 relswap.py content-index.json=$W/cvsw12/dist/content-index.json 2>&1|tail -1
  fi
  cp $W/$N $W/recon/prod4/packs/; cp $W/cvsw12/dist/content-index.json $W/recon/prod4/packs/content-index.json
fi

TREE="$W/recon/prod4"
cd "$TREE"

if [ -n "$DRY" ]; then
  # The point of the dry run: watch the gates pass, then watch the deploy refuse because it cannot see
  # a stamp. Both statements are real; neither has an effect on the site.
  echo
  echo "DRY RUN: gates on $TREE, stamp written to a scratch path so nothing real is stamped"
  set +e
  # The lessons guard needs to know which paths the rebuild could not fetch, or every paid path reads
  # as a lesson that 404s. Same default the guard uses, stated here so the dry run measures the truth.
  export MYE_FETCH_FAILURES="${MYE_FETCH_FAILURES:-$TREE.fetch-failures.json}"
  MYE_MIRROR="$TREE" MYE_STAMP="$W/dryrun-stamp.json" bash "$HERE/deploy/publish.sh" check
  RC_CHECK=$?
  echo "DRY RUN: gates exit $RC_CHECK"
  echo
  echo "DRY RUN: the same tree, with no stamp visible to the deploy"
  # MYE_PUBLISH_RUN=1 gets past the "run this through publish.sh" guard so the next refusal, the one
  # this dry run is about, is the stamp.
  MYE_PUBLISH_RUN=1 MYE_STAMP="$W/no-stamp-here.json" bash "$HERE/deploy/pages_deploy.sh" "$TREE" mye-med
  RC_DEP=$?
  set -e
  echo "DRY RUN: deploy exit $RC_DEP"
  rm -f "$W/dryrun-stamp.json"
  if [ "$RC_CHECK" = "0" ] && [ "$RC_DEP" = "27" ]; then
    echo "DRY RUN OK: the gates pass and the deploy refuses without a stamp"
    exit 0
  fi
  echo "DRY RUN UNEXPECTED: gates $RC_CHECK (wanted 0), deploy $RC_DEP (wanted 27)"
  exit 1
fi

MYE_MIRROR="$TREE" timeout 900 bash "$HERE/deploy/publish.sh" deploy 2>&1 | tail -3
