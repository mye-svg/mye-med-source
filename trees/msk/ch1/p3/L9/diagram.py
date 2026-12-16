import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.62'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
soft = '#efe6d6'

# ---------------------------------------------------------------- 1. the fossa as a diamond
c = Canvas('The popliteal fossa', h=750)
c.d.polygon([(760, 140), (1120, 380), (760, 620), (400, 380)], fill=soft, outline=edge)
c.line([(760, 140), (1120, 380), (760, 620), (400, 380), (760, 140)], edge, 5, obstacle=True)
c.text(760, 58, 'semitendinosus and semimembranosus', 42, True, blue, anchor='ma')
c.leader(700, 112, 700, 250)
c.text(760, 700, 'the two heads of gastrocnemius', 42, True, teal, anchor='ma')
c.leader(800, 682, 800, 560)
c.text(1180, 330, 'biceps', 42, True, red)
c.text(1180, 386, 'femoris', 42, True, red)
c.leader(1176, 350, 1050, 350)
c.text(95, 350, 'roof: deep', 42, True, grey)
c.text(95, 402, 'fascia', 42, True, grey)
c.leader(330, 370, 470, 370)
c.text(760, 372, 'a passage, not a space', 42, True, grey, anchor='ma')
c.save('figs/fossa.png', 'The popliteal fossa drawn as a diamond, with its four corners named and the deep fascia as its roof.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the contents in order
c = Canvas('The contents, from behind forwards', h=620)
c.d.rectangle([300, 240, 1200, 460], fill=soft, outline=edge, width=4)
names = [('tibial', 'nerve', blue), ('popliteal', 'vein', teal), ('popliteal', 'artery', red)]
for i, (n1, n2, col) in enumerate(names):
    cx = 450 + i * 300
    c.d.ellipse([cx - 46, 306, cx + 46, 394], fill=bone, outline=edge, width=4)
    c.text(cx, 140, n1, 42, True, col, anchor='ma')
    c.text(cx, 186, n2, 42, True, col, anchor='ma')
c.text(270, 350, 'behind', 42, True, grey, anchor='rm')
c.text(1230, 350, 'in front', 42, True, grey, anchor='lm')
c.anchor('nerve', 450, 306)
c.text(750, 520, 'a needle from behind meets the nerve first', 42, True, grey, anchor='ma')
c.save('figs/contents.png', 'The contents of the popliteal fossa from behind forwards: the tibial nerve, the popliteal vein and the popliteal artery.',
       caption_section='3.1')

# ---------------------------------------------------------------- 3. the fibular neck
c = Canvas('The nerve at the fibular neck', h=730)
c.d.line([(560, 200), (560, 560)], edge, 26)          # fibula
c.d.ellipse([520, 520, 600, 580], fill=bone, outline=edge, width=4)
c.line([(560, 240), (860, 300), (960, 420)], blue, 12, obstacle=True)   # the nerve winding round
c.anchor('turn', 860, 300)
c.text(620, 116, 'common peroneal nerve', 42, True, blue)
c.leader(700, 164, 860, 300, to='turn')
c.text(160, 380, 'fibula', 42, True, grey)
c.leader(320, 380, 540, 380)
c.text(1000, 420, 'peroneus longus', 42, True, teal)
c.text(1000, 472, 'over the nerve', 42, True, teal)
c.text(760, 660, 'the nerve lies on bone with only skin and fascia over it', 42, True, grey, anchor='ma')
c.save('figs/fibular-neck.png', 'The common peroneal nerve winding round the neck of the fibula under peroneus longus, lying on bone with only skin and fascia over it.',
       caption_section='6.1')
print('three plates written')
