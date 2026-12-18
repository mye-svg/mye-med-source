import os,tempfile
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from index.guard import require_index_write
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import json,zipfile,os,shutil,subprocess,sys,re
sid,ch,p,H,PDF=sys.argv[1:6];N=f'{sid}-ch{ch}-p{p}.zip'
pre=f'{W}/bk_pre_bank_{N}'
if not os.path.exists(pre): shutil.copy(f'{W}/recon/prod4/packs/{N}',pre)
w=f'{W}/bm_{sid}{ch}{p}';shutil.rmtree(w,ignore_errors=True);os.makedirs(w+'/live')
z=zipfile.ZipFile(pre);z.extractall(w+'/live')
B=w+'/live/Bank';q=json.load(open(B+'/question_bank.json'))
assert len(q['items'])==q['total'] and not any('_add_q' in str(x.get('id')) for x in q['items'])
a=json.load(open(H+'/Bank/question_bank_add.json'));add=a['mcq'];am=json.load(open(H+'/Bank/exam_map_add.json'))
for x in add: assert 0<=x['answer']<len(x['options_en']) and x['explanation_en'] and x['q_ar'] and x['explanation_ar'];x['type']='mcq'
ids=[x['id'] for x in q['items'] if x.get('id')]+[x['id'] for x in add];assert len(set(ids))==len(ids)
e2=am['exam_indices']['exam2']['mcq'];assert len(e2)==40
# exam 1 = MCQ section of the original part Exam pdf
def norm(s):return re.sub(r'\W+',' ',s.lower()).strip()
exf=[n for n in z.namelist() if re.search(r'_Exam\.pdf$',n)][0]
open(f'{W}/_ex.pdf','wb').write(z.read(exf));t=subprocess.check_output(['pdftotext',f'{W}/_ex.pdf','-']).decode()
secA=t.split('SECTION A')[1].split('SECTION B')[0];secA=secA.split('\n',1)[1]
e1=[]
for b in re.split(r'\n(?=\d+\. )',secA.strip()):
    stem=re.sub(r'^\d+\.\s*','',re.split(r'\nA\. ',b)[0]).replace('\n',' ')
    for x in q['items']:
        if x.get('type')=='mcq' and norm(x['q'])==norm(stem): e1.append(x);break
assert e1,'no exam1 match'
n0=len(q['items']);q['items']=q['items']+add
q['total']=len(q['items']);q['mcq']=sum(1 for x in q['items'] if x.get('type')=='mcq')
json.dump(q,open(B+'/question_bank.json','w'),ensure_ascii=False,indent=1)
json.dump({'part':f'{sid}/{ch}/{p}','note':'exam 1 = MCQ section of the original part exam; exam 2 = the 40-question additive exam (PDF Exam2_add_40q.pdf)','exams':[{'exam':1,'mcq':e1},{'exam':2,'mcq':[add[i] for i in e2]}]},open(B+'/exams.json','w'),ensure_ascii=False,indent=1)
shutil.copy(PDF,B+'/Exam2_add_40q.pdf')
# Bank.pdf = original + appended
title=f'{q["subject"]} Ch{ch} Part {p}'
subprocess.check_call(['python3',f'{W}/mkhtml.py',H,f'{W}/addq_{sid}{ch}{p}.html',title])
subprocess.check_call(['node',f'{W}/w/topdf.js',f'{W}/addq_{sid}{ch}{p}.html',f'{W}/addq_{sid}{ch}{p}.pdf'])
open(f'{W}/_orig_bank.pdf','wb').write(z.read('Bank/Bank.pdf'))
subprocess.check_call(['pdfunite',f'{W}/_orig_bank.pdf',f'{W}/addq_{sid}{ch}{p}.pdf',B+'/Bank.pdf'])
out=f'{W}/{N}'
if os.path.exists(out):os.remove(out)
subprocess.check_call(['zip','-qr',out,'.'],cwd=w+'/live')
f=f'{W}/cvsw12/dist/content-index.json';idx=json.load(open(f));shutil.copy(f,f'{W}/idx_backup_pre_bank_{sid}{ch}{p}_v3.json')
pt=idx['subjects'][sid]['chapters'][ch]['parts'][p]
pt['bank']['items']=q['total'];pt['bank']['exams']=2;pt['bank']['files']=sorted(os.listdir(B))
require_index_write('hist_add3.py', f);json.dump(idx,open(f,'w'),ensure_ascii=False,separators=(',',':'))
print('ok',n0,q['total'],q['mcq'],len(e1),len(e2),os.path.getsize(out))
