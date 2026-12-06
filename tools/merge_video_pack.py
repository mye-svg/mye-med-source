import json,glob,os,sys
APPLY='--apply' in sys.argv
SRC=sys.argv[1] if len(sys.argv)>1 and not sys.argv[1].startswith('--') else '/tmp/p39'
TGT='/tmp/prodD/packs/video-links.json'
d=json.load(open(TGT))
pack={}
for f in sorted(glob.glob(os.path.join(SRC,'videos-*.json'))):
    j=json.load(open(f))
    for k,v in j.items(): pack[k]=v
print('pack lessons:',len(pack))
added=[];dupe=[];missing=[]
for key,v in pack.items():
    parts=key.split('/')
    pk='/'.join(parts[:3]); n=int(parts[3][1:])
    pe=d.get(pk)
    if not pe: missing.append((key,'no part')); continue
    les=[L for L in pe.get('lessons') or [] if L.get('n')==n]
    if not les: missing.append((key,'no lesson')); continue
    L=les[0]
    vid=v['video']
    urls={x.get('url') for x in (L.get('videos') or [])}
    if vid['url'] in urls: dupe.append(key); continue
    L.setdefault('videos',[]).insert(0,{'language':'en','channel':vid.get('source',''),'title':vid.get('title',''),'url':vid['url']})
    added.append((key,len(L['videos'])-1,vid.get('source','')[:28]))
print('to add',len(added),'already-had-url',len(dupe),'missing',len(missing))
for a in added: print('  +',a[0],'was_empty' if a[1]==0 else 'had %d'%a[1],'|',a[2])
for m in missing: print('  !',m)
tot=sum(len(x.get('lessons') or []) for x in d.values())
wit=sum(1 for x in d.values() for L in x.get('lessons') or [] if L.get('videos'))
vids=sum(len(L.get('videos') or []) for x in d.values() for L in x.get('lessons') or [])
print('AFTER: lessons',tot,'with videos',wit,'empty',tot-wit,'video entries',vids)
if APPLY:
    json.dump(d,open(TGT,'w'),ensure_ascii=False,separators=(',',':'))
    print('WROTE',os.path.getsize(TGT),'bytes')
else: print('DRY RUN')
