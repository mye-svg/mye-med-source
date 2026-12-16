import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.67'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
soft = '#efe6d6'

# ---------------------------------------------------------------- 1. the triangle and its boundaries
c = Canvas('The femoral triangle', h=720, min_label=42)
c.d.polygon([(420,200),(1080,200),(700,640)], fill=soft, outline=edge)
c.line([(420,200),(1080,200),(700,640),(420,200)], edge, 5, obstacle=True)
c.line([(420,200),(1080,200)], teal, 12, obstacle=True)   # inguinal ligament
c.anchor('base', 750, 200); c.anchor('lat', 560, 420); c.anchor('med', 890, 420)
c.text(640, 120, 'inguinal ligament', 42, True, teal); c.leader(750, 168, 750, 200, to='base')
c.text(150, 420, 'sartorius', 42, True, blue); c.leader(360, 436, 560, 420, to='lat')
c.text(1120, 420, 'adductor longus', 42, True, red); c.leader(1110, 436, 890, 420, to='med')
c.save('figs/triangle.png', 'Three sides, one base at the ligament, and everything inside it runs from the pelvis to the thigh.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the order of the contents
c = Canvas('The contents, lateral to medial', h=660, min_label=42)
names = [('femoral nerve', blue), ('femoral artery', red), ('femoral vein', teal),
         ('empty space', grey), ('lymphatics', grey)]
c.d.rectangle([200, 250, 1300, 470], fill=soft, outline=edge, width=4)
for i, (n, col) in enumerate(names):
    cx = 290 + i * 220
    c.d.ellipse([cx - 46, 314, cx + 46, 406], fill=bone, outline=edge, width=4)
    # adjacent labels are staggered in height so that none of them touches its neighbour
    c.text(cx, 138 if i % 2 == 0 else 194, n, 42, True, col, anchor='ma')
c.text(160, 552, 'lateral', 42, True, grey)
c.text(1180, 552, 'medial', 42, True, grey)
c.anchor('nerve', 290, 314); c.anchor('vein', 730, 314)
c.save('figs/contents.png', 'The order from lateral to medial is the order a needle works through, and the nerve is outside the sheath.',
       caption_section='2.1')

# ---------------------------------------------------------------- 3. the sheath in section
c = Canvas('The femoral sheath in section', h=560, min_label=42)
c.d.ellipse([300, 180, 900, 520], fill=soft, outline=edge, width=5)
c.line([(480,194),(480,506)], edge, 5, obstacle=True)
c.line([(740,200),(740,500)], edge, 5, obstacle=True)
c.text(390, 320, 'artery', 42, True, red, anchor='ma')
c.text(610, 320, 'vein', 42, True, teal, anchor='ma')
c.text(812, 320, 'canal', 42, True, blue, anchor='ma')
c.text(600, 110, 'three compartments, side by side', 42, True, grey, anchor='ma')
c.save('figs/sheath.png', 'The sheath has three compartments, and the medial one is the canal a hernia uses.',
       caption_section='3.1')
print('three plates written')
