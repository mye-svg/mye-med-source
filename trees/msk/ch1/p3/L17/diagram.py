import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.68'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
grey, teal, blue, brown = '#6b6b6b', '#27656a', '#2b5d8a', '#865b33'
INK = '#1e4048'
S = 42

c = Canvas('An angle and a maturity', h=1020, min_label=S)
a = c.box(70, 80, 1450, 320, fill='#eef4f5', outline=blue, r=10)
c.text(100, 110, 'the Cobb angle', S, True, blue, inside=a)
c.text(100, 180, 'the size of the curve on a standing film', S, False, grey, inside=a)
c.text(100, 250, 'which makes two visits comparable', S, False, grey, inside=a)
b = c.box(70, 360, 1450, 600, fill='#f3efe4', outline=brown, r=10)
c.text(100, 390, 'the Risser classification', S, True, brown, inside=b)
c.text(100, 460, 'skeletal maturity, with the age of menarche', S, False, grey, inside=b)
c.text(100, 530, 'which says how much growth is left', S, False, grey, inside=b)
e = c.box(70, 640, 1450, 880, fill='#e6eef0', outline=teal, r=10)
c.text(100, 670, 'the two together', S, True, teal, inside=e)
c.text(100, 740, 'decide whether the curve is watched,', S, False, grey, inside=e)
c.text(100, 800, 'braced or fused', S, False, grey, inside=e)
c.text(750, 950, 'the angle alone does not say what will happen', S, False, INK, anchor='ma')
c.save('figs/curve.png', 'The coronal curve with the Cobb angle and the Risser classification drawn as the two measurements that together decide the treatment band.',
       caption_section='2.1')

c = Canvas('Four of five, and the pattern is the diagnosis', h=1060, min_label=S)
a = c.box(70, 80, 1450, 400, fill='#eef4f5', outline=blue, r=10)
c.text(100, 110, 'inflammatory', S, True, blue, inside=a)
c.text(100, 180, 'onset before 40, gradual,', S, False, grey, inside=a)
c.text(100, 245, 'better with exercise, no better with rest,', S, False, grey, inside=a)
c.text(100, 310, 'and night pain that eases on arising', S, False, grey, inside=a)
b = c.box(70, 450, 1450, 700, fill='#f3efe4', outline=brown, r=10)
c.text(100, 480, 'mechanical', S, True, brown, inside=b)
c.text(100, 550, 'worse with activity, better with rest', S, False, grey, inside=b)
c.text(100, 620, 'and no night pain of that kind', S, False, grey, inside=b)
e = c.box(70, 740, 1450, 930, fill='#e6eef0', outline=teal, r=10)
c.text(100, 770, 'at least four of the five features', S, True, teal, inside=e)
c.text(100, 840, 'are needed before the pain is called inflammatory', S, False, grey, inside=e)
c.text(750, 985, 'the pattern separates the two, not one symptom', S, False, INK, anchor='ma')
c.save('figs/inflammatory.png', 'The five features of inflammatory back pain set against the pattern of mechanical pain, with the rule that four of the five are needed.',
       caption_section='4.1')

c = Canvas('One screen, four diseases', h=1090, min_label=S)
a = c.box(70, 80, 1450, 280, fill='#eef4f5', outline=blue, r=10)
c.text(100, 110, 'cauda equina', S, True, blue, inside=a)
c.text(100, 180, 'retention, saddle numbness, bilateral weakness', S, False, grey, inside=a)
b = c.box(70, 310, 1450, 510, fill='#f3efe4', outline=brown, r=10)
c.text(100, 340, 'fracture', S, True, brown, inside=b)
c.text(100, 410, 'trauma, osteoporosis, steroid use', S, False, grey, inside=b)
e = c.box(70, 540, 1450, 740, fill='#e6eef0', outline=teal, r=10)
c.text(100, 570, 'cancer', S, True, teal, inside=e)
c.text(100, 640, 'age over fifty, previous malignancy, weight loss, night pain', S, False, grey, inside=e)
g = c.box(70, 770, 1450, 970, fill='#eef4f5', outline=blue, r=10)
c.text(100, 800, 'infection', S, True, blue, inside=g)
c.text(100, 870, 'fever, recent bacteraemia, immunosuppression', S, False, grey, inside=g)
c.text(750, 1035, 'any one group changes the plan from conservative to urgent', S, False, INK, anchor='ma')
c.save('figs/redflags.png', 'The four groups of red flags drawn as one screen, each group with the features that identify it, and the decision each one changes.',
       caption_section='11.1')
print('three plates written')
