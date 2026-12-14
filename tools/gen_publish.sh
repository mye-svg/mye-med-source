#!/bin/bash
W="${MYE_WORK:-${TMPDIR:-/tmp}/mye}"; export MYE_WORK="$W"
set -e
# usage: gen_publish.sh SID CH P  (after gen_ingest.sh)
SID=$1;CH=$2;P=$3;N=$SID-ch$CH-p$P.zip
cd "$W"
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
cd "$W"/w; export CLOUDFLARE_API_TOKEN=$CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
cd "$W"/recon/prod4
# This used to call wrangler directly, which is how two days of deploys went around every gate. It now
# goes through publish.sh, so the gates run and the deploy gets its stamp; publish.sh refuses without
# a verdict for this content, which is the point.
MYE_MIRROR="$W/recon/prod4" timeout 900 bash "$(dirname "$0")/deploy/publish.sh" deploy 2>&1 | tail -3
md5sum $W/$N $W/cvsw12/dist/content-index.json
