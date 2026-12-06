import json,zipfile,os,re,shutil,sys
ZIP=sys.argv[1]; APPLY='--apply' in sys.argv
BASE='/tmp/prodD/practical'
data=json.load(open(BASE+'/data.json'))
m=re.match(r'([a-z]+)-c(\d+)-p(\d+)',os.path.basename(ZIP))
subj,ch,part=m.group(1),int(m.group(2)),int(m.group(3))
key='%s/%d/%d'%(subj,ch,part)
z=zipfile.ZipFile(ZIP)
items=json.loads(z.read('items.json'))['items']
allids={}
for k,v in data.items():
    for it in v.get('items',[]): allids[it['id']]=k
nums=[int(i.split('-m')[1]) for i in allids if re.match(r'%s-c%d-m\d+$'%(subj,ch),i)]
nxt=max(nums)+1 if nums else 1
target=data.setdefault(key,{'items':[]})
have={it['id'] for it in target['items']}
added=[];renum=[];skipped=[]
for it in items:
    oid=it['id']
    if oid in have: skipped.append(oid); continue
    if oid in allids:
        newid='%s-c%d-m%03d'%(subj,ch,nxt); nxt+=1
        oldimg=os.path.basename(it['img'])
        newimg=oldimg.replace(oid,newid)
        it['id']=newid; it['img']='/practical/img/'+newimg
        renum.append((oid,newid,newimg)); src='img/'+oldimg
    else:
        newimg=os.path.basename(it['img']); src='img/'+newimg
    if it.get('part')!=part:
        print('  .. part normalized',it['id'],repr(it.get('part')),'->',part)
        it['part']=part
    added.append((it,src,newimg)); allids[it['id']]=key
print('zip',os.path.basename(ZIP),'key',key,'items in zip',len(items),'target before',len(target['items']))
print('to add',len(added),'skip(already)',len(skipped),'renumbered',len(renum))
for o,n,i in renum: print('   renumber',o,'->',n,'img',i)
for it,src,newimg in added: print('   +',it['id'],'|',it['q'][:60])
if APPLY:
    for it,src,newimg in added:
        with z.open(src) as f, open(BASE+'/img/'+newimg,'wb') as o: shutil.copyfileobj(f,o)
        target['items'].append(it)
    json.dump(data,open(BASE+'/data.json','w'),ensure_ascii=False,separators=(',',':'))
    tot=sum(len(v.get('items',[])) for v in data.values())
    print('APPLIED. key now',len(target['items']),'| total',tot)
else:
    print('DRY RUN (add --apply to write)')
