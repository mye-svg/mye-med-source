#!/usr/bin/env python3
"""أعد بناء باك أناتومي (zip) باستبدال ملفات EN في مكانها.

الاستخدام:
  python3 rebuild_anat_pack.py <old_pack.zip> <expanded_dir> <content-index.json> <pack_key> <out.zip> [--apply]

- <expanded_dir> هو فولدر التوسيع اللي جاي من الـwriter: فيه merged_EN.pdf و 1_Explanation_EN.pdf
  و Lessons/*_EN.pdf و manifest.json.
- بيستبدل جوه الزيب: merged_EN.pdf · 1_Explanation_EN.pdf · Lessons/*_EN.pdf · manifest.json
  ويسيب أي ملف تاني (AR · figures · Bank · كويزات · مراجع) زي ما هو — إضافات/استبدال بنفس الأسماء فقط.
- لو --apply: بيحدّث pages في content-index.json للـpack_key/EN من عدد صفحات merged_EN.pdf (pdfinfo).
- بدون --apply: dry-run بيطبع اللي هيتغير.
"""
import json,os,shutil,subprocess,sys,tempfile,zipfile
def pages(p):
    try:
        out=subprocess.run(['pdfinfo',p],capture_output=True,text=True).stdout
        for line in out.splitlines():
            if line.startswith('Pages:'): return int(line.split()[1])
    except Exception: pass
    return None
def main():
    a=[x for x in sys.argv[1:] if x!='--apply']
    apply_='--apply' in sys.argv
    if len(a)<5:
        print(__doc__); return 2
    old,exp,ci,key,out=a[0],a[1],a[2],a[3],a[4]
    repl=['merged_EN.pdf','1_Explanation_EN.pdf','manifest.json']
    repl+= ['Lessons/'+n for n in os.listdir(os.path.join(exp,'Lessons')) if n.endswith('_EN.pdf')] if os.path.isdir(os.path.join(exp,'Lessons')) else []
    missing=[r for r in repl if not os.path.exists(os.path.join(exp,r))]
    if missing: print('missing in expanded dir:',missing); return 1
    tmp=tempfile.mkdtemp()
    with zipfile.ZipFile(old) as z: z.extractall(tmp)
    before=set()
    for root,_,fs in os.walk(tmp):
        for f in fs: before.add(os.path.relpath(os.path.join(root,f),tmp))
    for r in repl: shutil.copyfile(os.path.join(exp,r),os.path.join(tmp,r))
    after=set()
    for root,_,fs in os.walk(tmp):
        for f in fs: after.add(os.path.relpath(os.path.join(root,f),tmp))
    print('files before',len(before),'after',len(after),'| replaced',len(repl))
    if before!=after: print('WARNING file set changed:',sorted(before^after)[:5])
    print('merged pages',pages(os.path.join(exp,'merged_EN.pdf')),'| explanation pages',pages(os.path.join(exp,'1_Explanation_EN.pdf')))
    if not apply_:
        print('DRY RUN (add --apply to write zip + content-index)'); return 0
    if os.path.exists(out): os.remove(out)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for r in sorted(after): z.write(os.path.join(tmp,r),r)
    print('wrote',out,os.path.getsize(out),'bytes')
    c=json.load(open(ci)); k=key+'/EN'
    old_pages=(c.get('partpdfs',{}).get(k) or {}).get('pages')
    np=pages(os.path.join(exp,'merged_EN.pdf'))
    if k in c.get('partpdfs',{}) and np: c['partpdfs'][k]['pages']=np
    json.dump(c,open(ci,'w'),ensure_ascii=False,separators=(',',':'))
    print('content-index',k,'pages',old_pages,'->',np)
    return 0
if __name__=='__main__': sys.exit(main())
