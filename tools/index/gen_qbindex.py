import json,glob,os,sys
import argparse
_ap=argparse.ArgumentParser()
_ap.add_argument('--tree',default='/tmp/d_drama')
_ap.add_argument('--write',action='store_true')
_a=_ap.parse_args()
tree=_a.tree.rstrip('/')+'/packs/qbank'
idx=json.load(open(tree+'/index.json',encoding='utf-8'))
old={e['s']:(e.get('n'),e.get('b')) for e in idx['subjects']}
subs=[]; changed=[]
for p in sorted(glob.glob(tree+'/*.json')):
    s=os.path.basename(p)[:-5]
    if s in ('index','chapters'): continue
    d=json.load(open(p,encoding='utf-8'))
    n=len(d.get('mcq') or []); b=os.path.getsize(p)
    subs.append({'s':s,'n':n,'b':b})
    if old.get(s)!=(n,b): changed.append((s,old.get(s),(n,b)))
known={e['s'] for e in subs}
missing=[s for s in old if s not in known]
print('subjects',len(subs),'changed',len(changed),'entries without a file',len(missing))
for s,o,nw in changed[:20]: print('  %-16s n %s -> %s  b %s -> %s'%(s,o[0],nw[0],o[1],nw[1]))
if _a.write:
    idx['subjects']=subs
    tmp=tree+'/index.json.tmp'
    json.dump(idx,open(tmp,'w',encoding='utf-8'),ensure_ascii=False)
    os.replace(tmp,tree+'/index.json')
    print('WROTE index.json')
