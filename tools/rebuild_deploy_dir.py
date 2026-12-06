#!/usr/bin/env python3
"""إعادة بناء مجلد النشر الكامل من اللايف (لازم قبل أي نشر).

ليه: Cloudflare Pages بيعمل snapshot كامل مع كل نشر. لو نشرت من مجلد ناقص،
كل ملف مش موجود فيه بيتمسح من الموقع. السكربت ده بيجيب قائمة كل ملفات آخر
نشر من Cloudflare API وينزّلها، فيطلع مجلد مطابق 100% للايف.

الاستخدام:
  CLOUDFLARE_API_TOKEN=... python3 tools/rebuild_deploy_dir.py /tmp/prodD

مصادر:
  - CF API: GET /accounts/<acc>/pages/projects/<proj>/deployments/<id>/files
    (بيرجع result.files = {"/path": hash} لكل ملف في النشر — قائمة كاملة موثوقة)
  - functions/ و_headers و_routes.json من ريبو الموقع (site/) لأنها مش جزء من ملفات النشر.

بعد ما يخلص: انسخ الباك/التعديل، بعدين
  cd <outdir> && npx wrangler@4 pages deploy . --project-name mye-med --branch main --commit-dirty=true
وتأكد بعد النشر إن عدد الملفات الجديد >= القديم ومفيش حذف:
  قارن deployments/<new>/files بالقديم.
"""
import json, os, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

ACC = os.environ.get('CF_ACC', 'bb4e7184eb527fd010fdcb596f4d23ff')
PROJ = os.environ.get('CF_PROJ', 'mye-med')
BASE = 'https://mye-med.pages.dev'
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/prodD'
TOK = os.environ.get('CLOUDFLARE_API_TOKEN') or open(
    os.path.expanduser('~/.vault/cloudflare-api-token-677521/password')).read().strip()
H = {'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'}


def api(path):
    req = urllib.request.Request(f'https://api.cloudflare.com/client/v4/accounts/{ACC}/pages/projects/{PROJ}{path}', headers=H)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())['result']


def latest_files():
    deps = api('/deployments?per_page=1')
    dep = deps[0]
    files = api(f"/deployments/{dep['id']}/files")['files']
    print(f"deployment {dep['short_id']} files {len(files)}", flush=True)
    return files


def fetch(p):
    dst = OUT + p
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return 'skip'
    url = BASE + urllib.parse.quote(p, safe='/')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'mye-med-rebuild'}), timeout=45) as r:
                open(dst, 'wb').write(r.read())
            return 'ok'
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    print('FAIL', p, flush=True)
    return 'err'


def main():
    files = latest_files()
    paths = [p for p in files if p not in ('/', '')]
    stats = {}
    with ThreadPoolExecutor(max_workers=32) as ex:
        for st in ex.map(fetch, paths):
            stats[st] = stats.get(st, 0) + 1
    print('download', stats, flush=True)
    left = [p for p in paths if not (os.path.exists(OUT + p) and os.path.getsize(OUT + p) > 0)]
    print('remaining', len(left), left[:5], flush=True)
    # functions + configs come from the site repo, not from the deployment files
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = os.path.join(repo, 'site')
    for name in ('_headers', '_routes.json', '_redirects'):
        s = os.path.join(src, name)
        if os.path.exists(s):
            open(os.path.join(OUT, name), 'wb').write(open(s, 'rb').read())
    fsrc, fdst = os.path.join(src, 'functions'), os.path.join(OUT, 'functions')
    if os.path.isdir(fsrc):
        import shutil
        shutil.copytree(fsrc, fdst, dirs_exist_ok=True)
        print('functions copied', sum(len(f) for _, _, f in os.walk(fdst)), flush=True)
    print('DONE ->', OUT, flush=True)


if __name__ == '__main__':
    main()
