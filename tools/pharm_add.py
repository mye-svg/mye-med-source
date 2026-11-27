import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import json,zipfile,os,shutil,subprocess,sys,re,difflib
sid,ch,p,H=sys.argv[1:5];N=f'{sid}-ch{ch}-p{p}.zip'
pre=f'{W}/bk_pre_bank_{N}'
if not os.path.exists(pre): shutil.copy(f'{W}/recon/prod4/packs/{N}',pre)
w=f'{W}/bm_{sid}{ch}{p}';shutil.rmtree(w,ignore_errors=True);os.makedirs(w+'/live')
z=zipfile.ZipFile(pre);z.extractall(w+'/live')
B=w+'/live/Bank';q=json.load(open(B+'/question_bank.json'))
a=json.load(open(H+'/Bank/question_bank_add.json'));add=a['mcq'];am=json.load(open(H+'/Bank/exam_map_add.json'))
print('types',set(x.get('type') for x in q['items']),len(add))
for x in add: assert 0<=x['answer']<len(x['options_en']) and x['explanation_en'] and x['q_ar'] and x['explanation_ar'];x['type']='mcq'
ids=[x['id'] for x in q['items'] if x.get('id')]+[x['id'] for x in add];assert len(set(ids))==len(ids)
def norm(s):return re.sub(r'\W+',' ',s.lower()).strip()
ex=[(norm(x['q_en']),x['q_en']) for x in q['items'] if x.get('type')=='mcq' and x.get('q_en')]
dups=[]
for k,n in enumerate(add):
    s=norm(n['q_en']);best=max(((difflib.SequenceMatcher(None,s,e[0]).ratio(),e[1]) for e in ex))
    if best[0]>0.8:dups.append((k,round(best[0],2),n['q_en'][:80],best[1][:80]))
print('DUPS',len(dups));[print(d) for d in dups]
n0=len(q['items']);q['items']=q['items']+add
q['total']=len(q['items']);q['mcq_count']=sum(1 for x in q['items'] if x.get('type')=='mcq')
json.dump(q,open(B+'/question_bank.json','w'),ensure_ascii=False,indent=1)
exs=[{'exam':i,'mcq':[add[j] for j in am['exam_indices'][f'exam{i}']['mcq']]} for i in (1,2) if f'exam{i}' in am['exam_indices']]
json.dump({'part':f'{sid}/{ch}/{p}','exams':exs},open(B+'/exams.json','w'),ensure_ascii=False,indent=1)
for i in [1,2]:
  if os.path.exists(f'{H}/{sid}-{ch}-{p}-add_Exam{i}.pdf'): shutil.copy(f'{H}/{sid}-{ch}-{p}-add_Exam{i}.pdf',B+f'/Exam{i}_add_40q.pdf')
subprocess.check_call(['python3',f'{W}/mkhtml.py',H,f'{W}/addq_{sid}{ch}{p}.html','Pharmacology Ch'+ch+' Part '+p])
subprocess.check_call(['node',f'{W}/w/topdf.js',f'{W}/addq_{sid}{ch}{p}.html',f'{W}/addq_{sid}{ch}{p}.pdf'])
for nm in ('9_QuestionBank_EN.pdf','9_QuestionBank_AR.pdf'):
    open(f'{W}/_o.pdf','wb').write(z.read('Bank/'+nm));subprocess.check_call(['pdfunite',f'{W}/_o.pdf',f'{W}/addq_{sid}{ch}{p}.pdf',B+'/'+nm])
out=f'{W}/{N}'
if os.path.exists(out):os.remove(out)
subprocess.check_call(['zip','-qr',out,'.'],cwd=w+'/live')
f=f'{W}/cvsw12/dist/content-index.json';idx=json.load(open(f));shutil.copy(f,f'{W}/idx_backup_pre_bank_{sid}{ch}{p}_v3.json')
pt=idx['subjects'][sid]['chapters'][ch]['parts'][p]
pt['bank']['items']=q['total'];pt['bank']['exams']=len(exs);pt['bank']['exam_nums']=[x['exam'] for x in exs];pt['bank']['files']=sorted(os.listdir(B))
json.dump(idx,open(f,'w'),ensure_ascii=False,separators=(',',':'))
print('ok',n0,q['total'],q['mcq_count'],os.path.getsize(out))
