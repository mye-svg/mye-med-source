import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import json,sys,html
H,sid,ch,p,n=sys.argv[1:6];e=html.escape;L="ABCD"
a=json.load(open(H+'/Bank/question_bank_add.json'))['mcq'];am=json.load(open(H+'/Bank/exam_map_add.json'))['exam_indices'][f'exam{n}']['mcq']
items=[a[i] for i in am]
h=['<html><meta charset="utf-8"><style>body{font-family:"Noto Naskh Arabic","Noto Sans Arabic",DejaVu Sans,sans-serif;font-size:11px;line-height:1.5}h1{font-size:15px}.q{margin:8px 0;page-break-inside:avoid}.ar{direction:rtl;text-align:right;color:#124}.o{margin-left:14px}.oa{direction:rtl;text-align:right;margin-right:14px;color:#124}.x{font-size:10px;color:#333}</style><body>']
h.append(f'<h1>MedMaster · Pharmacology Ch{ch} Part {p} · Exam {n} (additive) / امتحان {n}</h1><p>{len(items)} questions. Educational lecture-review drafts, not prescribing protocols; not clinically verified.</p>')
for i,x in enumerate(items,1):
    h.append(f'<div class="q"><b>{i}. {e(x["q_en"])}</b><div class="ar"><b>{i}. {e(x["q_ar"])}</b></div>')
    for k,(o,oa) in enumerate(zip(x['options_en'],x['options_ar'])):h.append(f'<div class="o">{L[k]}. {e(o)}</div><div class="oa">{L[k]}. {e(oa)}</div>')
    h.append('</div>')
h.append('<h1 style="page-break-before:always">Answers / الإجابات</h1>')
for i,x in enumerate(items,1):h.append(f'<div class="q"><b>{i}. {L[x["answer"]]}</b> {e(x["options_en"][x["answer"]])}<div class="x">{e(x["explanation_en"])}</div><div class="x ar">{e(x["explanation_ar"])}</div></div>')
open(f'{W}/_exam_{sid}{ch}{p}{n}.html','w').write(''.join(h))
