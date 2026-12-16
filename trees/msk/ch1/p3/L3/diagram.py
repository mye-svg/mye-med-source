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
soft = '#e8dcc8'

# ---------------------------------------------------------------- 1. the boundaries of the region
c = Canvas('The boundaries of the gluteal region', h=760, min_label=42)
region = [(520,150),(760,150),(900,240),(940,400),(900,560),(800,650),(640,660),(540,580),(500,420),(500,260)]
c.d.polygon(region, fill=soft, outline=edge)
c.line(region + [region[0]], edge, 4, obstacle=True)
c.line([(520,150),(760,150)], teal, 12, obstacle=True)      # the iliac crest
c.d.ellipse([846, 350, 934, 438], fill=bone, outline=edge, width=4)   # greater trochanter
c.d.ellipse([612, 604, 700, 664], fill=bone, outline=edge, width=4)   # ischial tuberosity
c.line([(500,300),(520,470)], red, 8, obstacle=True)        # natal cleft
c.anchor('crest', 640, 150); c.anchor('troch', 934, 394); c.anchor('tuber', 690, 640); c.anchor('cleft', 510, 400)
c.text(180, 88, 'iliac crest', 42, True, teal); c.leader(430, 116, 640, 150, to='crest')
c.text(980, 350, 'greater trochanter', 42, True, grey); c.leader(976, 388, 934, 394, to='troch')
c.text(700, 700, 'ischial tuberosity', 42, True, grey); c.leader(696, 694, 690, 640, to='tuber')
c.text(120, 370, 'natal cleft', 42, True, red); c.leader(370, 392, 510, 400, to='cleft')
c.save('figs/boundaries.png', 'The region is a box of skin and muscle over the back of the pelvis, and everything that crosses from pelvis to thigh passes through it.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the three layers of muscle
c = Canvas('The three layers of muscle', h=700, min_label=42)
c.d.rectangle([380, 150, 1360, 250], fill='#f7f4ee', outline=edge, width=3)
c.d.rectangle([380, 250, 1360, 420], fill=soft, outline=edge, width=3)
c.d.rectangle([380, 420, 1360, 620], fill=bone, outline=edge, width=3)
c.text(80, 176, 'superficial', 42, False, grey)
c.text(80, 316, 'middle', 42, False, grey)
c.text(80, 496, 'deep', 42, False, grey)
c.text(420, 176, 'gluteus maximus', 42, True, teal)
c.text(420, 276, 'gluteus medius and minimus,', 42, True, blue)
c.text(420, 324, 'tensor fasciae latae', 42, True, blue)
c.text(420, 436, 'piriformis, obturator internus,', 42, True, red)
c.text(420, 484, 'gemelli, quadratus femoris', 42, True, red)
c.text(420, 536, 'obturator externus, deeper still', 42, False, grey)
c.save('figs/layers.png', 'The muscles are described in three layers, and the layer a structure lies in decides what an injury there reaches.',
       caption_section='2.1')

# ---------------------------------------------------------------- 3. piriformis divides the foramen
c = Canvas('Piriformis divides the greater sciatic foramen', h=780, min_label=42)
c.d.ellipse([420, 170, 1080, 610], fill=soft, outline=edge, width=5)
c.d.polygon([(430,300),(1080,250),(1080,330),(430,380)], fill=bone, outline=edge)  # piriformis
c.line([(430,300),(1080,250)], edge, 4, obstacle=True)
c.line([(430,380),(1080,330)], edge, 4, obstacle=True)
c.anchor('above', 700, 280); c.anchor('below', 700, 480); c.anchor('musc', 700, 340)
c.text(500, 116, 'superior gluteal nerve and vessels', 42, True, blue)
c.leader(700, 164, 700, 280, to='above')
c.text(400, 646, 'sciatic, inferior gluteal,', 42, True, red)
c.text(400, 694, 'posterior cutaneous, pudendal', 42, True, red)
c.leader(660, 640, 700, 480, to='below')
c.text(1120, 290, 'piriformis', 42, True, teal); c.leader(1116, 306, 700, 340, to='musc')
c.save('figs/foramen.png', 'Piriformis is the key to the region: the foramen above it carries the abductors\u2019 nerve, the part below carries the sciatic nerve.',
       caption_section='3.1')
print('three plates written')
