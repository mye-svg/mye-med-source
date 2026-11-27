import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import zipfile,json,sys,os
c,p=sys.argv[1:3];src=f'{W}/recon/prod4/packs/pharm-ch{c}-p{p}.zip';dst=f'{W}/bk_pre_bank_pharm-ch{c}-p{p}.zip'
if os.path.exists(dst):sys.exit()
zi=zipfile.ZipFile(src);q=json.load(zi.open('Bank/question_bank.json'))
if 'items' not in q:
    items=[]
    for x in q['mcq']:
        y=dict(x);y.pop('_oshuf',None);y['type']='mcq';items.append(y)
    for x in q['short']:
        y=dict(x);y['type']='short';items.append(y)
    q={'part':f'ph{c}{p}','subject':'Pharmacology','chapter':int(c),'part_no':int(p),'mcq_count':len(q['mcq']),'short_count':len(q['short']),'total':len(items),'items':items}
zo=zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED)
for n in zi.namelist():
    if n.endswith('/'):continue
    zo.writestr(n,json.dumps(q,ensure_ascii=False,indent=1) if n=='Bank/question_bank.json' else zi.read(n))
zo.close()
