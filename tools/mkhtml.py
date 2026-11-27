import json,sys,html
H,out,title=sys.argv[1:4]
a=json.load(open(H+'/Bank/question_bank_add.json'))['mcq']
e=html.escape
L="ABCD"
h=['<html dir="ltr"><meta charset="utf-8"><style>body{font-family:"Noto Naskh Arabic","Noto Sans Arabic",DejaVu Sans,sans-serif;font-size:11px;line-height:1.5;margin:0}h1{font-size:15px}h2{font-size:13px;margin-top:14px}.q{margin:8px 0;page-break-inside:avoid}.ar{direction:rtl;text-align:right;color:#124}.o{margin-left:14px}.oa{direction:rtl;text-align:right;margin-right:14px;color:#124}.x{font-size:10px;color:#333}</style><body>']
h.append(f'<h1>MedMaster · {e(title)} · Additional questions (appended)</h1><p>{len(a)} additional MCQ, English and Arabic. Answers and explanations follow the questions. Educational lecture-review drafts, not prescribing protocols; not clinically verified.</p><h2>I. ADDITIONAL MCQ</h2>')
for i,x in enumerate(a,1):
    h.append(f'<div class="q"><b>{i}. {e(x["q_en"])}</b><div class="ar"><b>{i}. {e(x["q_ar"])}</b></div>')
    for k,(o,oa) in enumerate(zip(x['options_en'],x['options_ar'])): h.append(f'<div class="o">{L[k]}. {e(o)}</div><div class="oa">{L[k]}. {e(oa)}</div>')
    h.append('</div>')
h.append('<h2 style="page-break-before:always">II. ANSWERS AND EXPLANATIONS</h2>')
for i,x in enumerate(a,1):
    h.append(f'<div class="q"><b>{i}. {L[x["answer"]]}</b> {e(x["options_en"][x["answer"]])}<div class="x">{e(x["explanation_en"])}</div><div class="x ar">{e(x["explanation_ar"])}</div></div>')
open(out,'w').write(''.join(h))
