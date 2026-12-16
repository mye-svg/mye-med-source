import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.63'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
soft = '#efe6d6'

# ---------------------------------------------------------------- 1. the thigh in section
c = Canvas('The thigh in section', h=700, min_label=42)
c.d.ellipse([280, 160, 1240, 600], fill=soft, outline=edge, width=6)
c.d.ellipse([688, 308, 832, 452], fill=bone, outline=edge, width=5)
c.line([(1050, 555), (818, 430)], edge, 7, obstacle=True)   # lateral septum
c.line([(470, 555), (702, 430)], edge, 7, obstacle=True)    # medial septum
c.text(760, 60, 'anterior compartment', 42, True, teal, anchor='ma')
c.leader(760, 108, 760, 190)
c.text(760, 640, 'posterior compartment', 42, True, blue, anchor='ma')
c.leader(760, 632, 760, 530)
c.text(30, 290, 'medial', 42, True, red)
c.text(30, 338, 'compartment', 42, True, red)
c.leader(280, 300, 400, 372)
c.text(760, 356, 'femur', 42, True, grey, anchor='ma')
c.save('figs/section.png', 'A transverse section of the thigh: the fascia lata, the two septa and the three compartments they make.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the adductor canal
c = Canvas('The adductor canal', h=730, min_label=42)
c.d.polygon([(500, 200), (1040, 200), (900, 570), (640, 570)], fill=soft, outline=edge)
c.line([(500, 200), (1040, 200), (900, 570), (640, 570), (500, 200)], edge, 5, obstacle=True)
c.d.ellipse([695, 540, 845, 600], fill=bone, outline=edge, width=4)
c.text(770, 246, 'femoral artery', 42, True, red, anchor='ma')
c.text(770, 302, 'femoral vein', 42, True, teal, anchor='ma')
c.text(770, 358, 'saphenous nerve', 42, True, blue, anchor='ma')
c.text(770, 122, 'apex of the femoral triangle', 42, True, grey, anchor='ma')
c.leader(770, 172, 770, 198)
c.text(770, 668, 'adductor hiatus', 42, True, teal, anchor='ma')
c.leader(770, 648, 776, 594)
c.anchor('roof', 1000, 330)
c.text(1090, 300, 'roof: sartorius', 42, True, grey)
c.leader(1082, 318, 1000, 330, to='roof')
c.save('figs/canal.png', 'The adductor canal from the apex of the femoral triangle to the adductor hiatus, with its three contents.',
       caption_section='7.3')

# ---------------------------------------------------------------- 3. the cruciate anastomosis
c = Canvas('The cruciate anastomosis', h=700, min_label=42)
cx, cy = 760, 380
c.d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=bone, outline=edge, width=5)
c.line([(cx, cy - 40), (cx, 180)], red, 9, obstacle=True)
c.line([(cx + 40, cy), (1150, cy)], teal, 9, obstacle=True)
c.line([(cx - 40, cy), (370, cy)], blue, 9, obstacle=True)
c.line([(cx, cy + 40), (cx, 600)], grey, 9, obstacle=True)
c.text(cx, 118, 'inferior gluteal', 42, True, red, anchor='ma')
c.text(1170, cy - 46, 'lateral', 42, True, teal)
c.text(1170, cy + 4, 'circumflex', 42, True, teal)
c.text(60, cy - 46, 'medial', 42, True, blue)
c.text(60, cy + 4, 'circumflex', 42, True, blue)
c.text(cx, 640, 'first perforating', 42, True, grey, anchor='ma')
c.anchor('meet', cx, cy - 40)
c.save('figs/cruciate.png', 'The cruciate anastomosis at the level of the trochanters, where the inferior gluteal, the two circumflex femoral and the first perforating arteries meet.',
       caption_section='10.3')
print('three plates written')
