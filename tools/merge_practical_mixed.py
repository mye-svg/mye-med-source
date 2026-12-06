import json,zipfile,os,re,shutil,sys
ZIP=sys.argv[1]; APPLY='--apply' in sys.argv
BASE='/tmp/prodD/practical'
data=json.load(open(BASE+'/data.json'))
z=zipfile.ZipFile(ZIP)
items=json.loads(z.read('items.json'))['items']
allids={}
for k,v in data.items():
    for it in v.get('items',[]): allids[it['id']]=k
def nextnum(subj,ch):
    nums=[int(i.split('-m')[1]) for i in allids if re.match(r'%s-c%d-m\d+$'%(subj,ch),i)]
    return (max(nums)+1) if nums else 1
added=[];renum=[];skipped=[]
for it in items:
    m=re.match(r'([a-z]+)-c(\d+)-m(\d+)$',it['id'])
    subj,ch=m.group(1),int(m.group(2))
    pp=str(it.get('part') or '').strip()
    mm=re.search(r'(\d+)\s*/\s*(\d+)\s*$',pp)
    if mm: c2,p2=int(mm.group(1)),int(mm.group(2))
    elif pp.isdigit(): c2,p2=ch,int(pp)
    else: c2,p2=ch,1
    key='%s/%d/%d'%(subj,c2,p2)
    target=data.setdefault(key,{'items':[]})
    have={x['id'] for x in target['items']}
    oid=it['id']
    if oid in have: skipped.append(oid); continue
    if oid in allids:
        newid='%s-c%d-m%03d'%(subj,ch,nextnum(subj,ch))
        oldimg=os.path.basename(it['img']); newimg=oldimg.replace(oid,newid)
        it['id']=newid; it['img']='/practical/img/'+newimg
        renum.append((oid,newid,newimg)); src='img/'+oldimg
    else:
        newimg=os.path.basename(it['img']); src='img/'+newimg
    if it.get('part')!=p2:
        print('  .. part normalized',it['id'],repr(it.get('part')),'->',p2); it['part']=p2
    added.append((it,src,newimg,key)); allids[it['id']]=key
print('zip',os.path.basename(ZIP),'items',len(items),'add',len(added),'skip',len(skipped),'renum',len(renum))
for it,src,newimg,key in added: print('   +',it['id'],'->',key,'|',it['q'][:55])
if APPLY:
    for it,src,newimg,key in added:
        with z.open(src) as f, open(BASE+'/img/'+newimg,'wb') as o: shutil.copyfileobj(f,o)
        data[key]['items'].append(it)
    json.dump(data,open(BASE+'/data.json','w'),ensure_ascii=False,separators=(',',':'))
    print('APPLIED total',sum(len(v.get('items',[])) for v in data.values()))
else: print('DRY RUN')
