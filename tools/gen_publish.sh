#!/bin/bash
set -e
# usage: gen_publish.sh SID CH P  (after gen_ingest.sh)
SID=$1;CH=$2;P=$3;N=$SID-ch$CH-p$P.zip
cd /tmp
EX=$(NAME=$N python3 - <<'PY'
import os
exec(open('/tmp/relswap.py').read().split("swaps=")[0])
print('yes' if os.environ['NAME'] in {a['name'] for a in assets()} else 'no')
PY
)
if [ "$EX" = "yes" ]; then timeout 90 python3 relswap.py $N=/tmp/$N content-index.json=/tmp/cvsw12/dist/content-index.json 2>&1|tail -2
else
 NAME=$N python3 - <<'PY'
import os
exec(open('/tmp/relswap.py').read().split("swaps=")[0])
N=os.environ['NAME'];d=open('/tmp/'+N,'rb').read()
s,r=req('https://uploads.github.com/repos/mye-svg/mye-med/releases/458770802/assets?name='+N,'POST',d,'application/octet-stream')
print(s,r['size']==len(d),r['state'])
PY
 timeout 60 python3 relswap.py content-index.json=/tmp/cvsw12/dist/content-index.json 2>&1|tail -1
fi
cp /tmp/$N /tmp/recon/prod4/packs/; cp /tmp/cvsw12/dist/content-index.json /tmp/recon/prod4/packs/content-index.json
cd /tmp/w; export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password) CLOUDFLARE_ACCOUNT_ID=bb4e7184eb527fd010fdcb596f4d23ff
cd /tmp/recon/prod4; timeout 50 /tmp/w/node_modules/.bin/wrangler pages deploy . --project-name=mye-med --branch=main --commit-dirty=true 2>&1 | tail -1
md5sum /tmp/$N /tmp/cvsw12/dist/content-index.json
