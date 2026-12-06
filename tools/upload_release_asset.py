#!/usr/bin/env python3
"""ارفع ملف على ريلز GitHub (repo خاص mye-svg/mye-med).

الاستخدام:
  python3 upload_release_asset.py <file> <asset_name> --tag <tag> [--repo OWNER/REPO]
  python3 upload_release_asset.py <file> <asset_name> --rid <release_id>

- التوكن: من $GITHUB_TOKEN_FILE (افتراضيًا مسار الـvault بتاع الـrelease uploader).
- لو الأصل موجود بنفس الاسم على الريل، بيطبع EXISTS وبيسيب كل حاجة زي ما هي (إضافات فقط).
- بيطبع id/size/state/الوقت. مابيطبعش التوكن أبدًا.
"""
import json,os,sys,time,urllib.request,urllib.error
DEF_TOK='/home/sandbox/.vault/github-mye-med-release-uploader-v2-0808c5/password'
def main():
    a=sys.argv[1:]
    if len(a)<2 or a[0] in ('-h','--help'):
        print(__doc__); return 0 if a and a[0] in ('-h','--help') else 2
    f,name=a[0],a[1]
    tag=rid=None; repo='mye-svg/mye-med'
    i=2
    while i<len(a):
        if a[i]=='--tag': tag=a[i+1]; i+=2
        elif a[i]=='--rid': rid=int(a[i+1]); i+=2
        elif a[i]=='--repo': repo=a[i+1]; i+=2
        else: print('unknown arg',a[i]); return 2
    tok=open(os.environ.get('GITHUB_TOKEN_FILE',DEF_TOK)).read().strip()
    h={'Authorization':'Bearer '+tok,'Accept':'application/vnd.github+json','User-Agent':'mye-med-uploader'}
    def api(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=120).read())
    if rid is None:
        if not tag: print('need --tag or --rid'); return 2
        rel=api('https://api.github.com/repos/%s/releases/tags/%s'%(repo,tag))
        rid=rel['id']
    assets={}; page=1
    while True:
        d=api('https://api.github.com/repos/%s/releases/%d/assets?per_page=100&page=%d'%(repo,rid,page))
        if not d: break
        for x in d: assets[x['name']]=x
        page+=1
    if name in assets:
        print('EXISTS',name,assets[name]['id'],assets[name]['size']); return 0
    size=os.path.getsize(f); t0=time.time()
    with open(f,'rb') as fh:
        req=urllib.request.Request('https://uploads.github.com/repos/%s/releases/%d/assets?name=%s'%(repo,rid,name),
            data=fh,method='POST',headers={'Authorization':'Bearer '+tok,'Content-Type':'application/octet-stream',
            'Content-Length':str(size),'User-Agent':'mye-med-uploader'})
        d=json.loads(urllib.request.urlopen(req,timeout=1800).read())
    print('UPLOADED',name,d.get('id'),d.get('size'),d.get('state'),'%.1fs'%(time.time()-t0))
    return 0
if __name__=='__main__': sys.exit(main())
