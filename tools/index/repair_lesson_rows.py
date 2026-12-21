import json,os,re,subprocess,sys,tempfile,zipfile,hashlib
tree='/tmp/d_drama'
sid,ch,pn=sys.argv[1],sys.argv[2],sys.argv[3]
z=os.path.join(tree,'packs','%s-ch%s-p%s.zip'%(sid,ch,pn))
zf=zipfile.ZipFile(z); names=zf.namelist()
ip=os.path.join(tree,'packs','index','%s.json'%sid)
d=json.load(open(ip))
part=d['chapters'][ch]['parts'][pn]
pat=re.compile(r'%s-ch%s-p%s-L(\d+)\.pdf$'%(re.escape(sid),re.escape(ch),re.escape(pn)))
cand={}
for m in names:
    mm=pat.search(m)
    if mm: cand[int(mm.group(1))]=m
def measure(name):
    data=zf.read(name)
    with tempfile.NamedTemporaryFile(suffix='.pdf',delete=False) as f: f.write(data); t=f.name
    try:
        pg=subprocess.run(['pdfinfo',t],capture_output=True,text=True).stdout
        pages=int(re.search(r'^Pages:\s+(\d+)',pg,re.M).group(1))
        words=len(subprocess.run(['pdftotext',t,'-'],capture_output=True,text=True).stdout.split())
    finally: os.unlink(t)
    return pages,words,len(data),hashlib.sha256(data).hexdigest()
out=[]; fixed=0
for row in part.get('lessons') or []:
    en=str(row.get('en') or '')
    m=re.search(r'L0*(\d+)',os.path.basename(en))
    if not m: out.append(('NO-N',en)); continue
    n=int(m.group(1))
    hit=cand.get(n)
    if not hit: out.append(('NO-MEMBER',n,en)); continue
    pages,words,nbytes,sha=measure(hit)
    out.append((n,en.split('/')[-1],'->',hit.split('/')[-1],pages,words))
    row['n']=n; row['en']=hit; row['pages']=pages; row['words_en']=words
    row['bytes']=nbytes; row['sha256']=sha
    fixed+=1
part['pages']=sum(r.get('pages') or 0 for r in part['lessons'])
json.dump(d,open(ip,'w'),indent=1,ensure_ascii=False)
print('repaired',fixed,'rows; row page sum',part['pages'])
for o in out[:20]: print(' ',o)
