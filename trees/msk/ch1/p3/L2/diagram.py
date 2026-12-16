import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.66'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
cart = '#e6d3f0'

# ---------------------------------------------------------------- 1. coronal section of the joint
c = Canvas('The hip joint in coronal section', h=700, min_label=42)
# the socket as a cup open to the right: a thick arc, its cartilage lining, and the head in the mouth
c.d.arc([260, 190, 640, 570], 60, 300, fill=bone, width=76)
c.d.arc([318, 248, 582, 512], 60, 300, fill=cart, width=26)
c.d.ellipse([380, 240, 660, 520], fill=cart, outline=cart)          # head cartilage
c.d.ellipse([400, 260, 640, 500], fill=bone, outline=edge, width=4) # femoral head
c.d.polygon([(548,222),(582,206),(576,244)], fill=cart, outline=edge)  # the labrum at the rim
c.line([(545,216),(700,196)], edge, 8, obstacle=True)               # capsule above
c.line([(545,544),(700,566)], edge, 8, obstacle=True)               # capsule below
c.line([(700,196),(920,250)], edge, 8, obstacle=True)               # neck above
c.line([(700,566),(920,512)], edge, 8, obstacle=True)               # neck below
c.anchor('socket', 300, 250); c.anchor('head', 520, 470); c.anchor('cart', 360, 300)
c.anchor('labrum', 566, 222); c.anchor('caps', 700, 200)
c.text(100, 136, 'acetabulum', 42, True, teal); c.leader(346, 160, 300, 250, to='socket')
c.text(150, 636, 'femoral head', 42, True, blue); c.leader(420, 630, 520, 470, to='head')
c.text(100, 316, 'cartilage', 42, False, grey); c.leader(306, 330, 360, 300, to='cart')
c.text(600, 100, 'labrum', 42, True, grey); c.leader(616, 146, 566, 222, to='labrum')
c.text(770, 110, 'capsule', 42, True, red); c.leader(780, 158, 700, 200, to='caps')
c.save('figs/coronalsection.png', 'The socket covers more than half the head, and the capsule is a sleeve from the rim to the neck.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. where the three ligaments lie round the neck
c = Canvas('Where the three ligaments lie round the neck', h=700, min_label=42)
c.d.ellipse([520, 200, 880, 560], fill=bone, outline=edge, width=5)      # the neck in section
c.d.ellipse([560, 240, 840, 520], fill='#ffffff', outline=edge, width=3)
c.d.arc([520, 200, 880, 560], 150, 210, fill=red, width=30)              # iliofemoral, anterior
c.d.arc([520, 200, 880, 560], 100, 150, fill=teal, width=30)             # pubofemoral, anteroinferior
c.d.arc([520, 200, 880, 560], 300, 60, fill=blue, width=30)              # ischiofemoral, posterior
c.anchor('ilio', 546, 380); c.anchor('pubo', 597, 527); c.anchor('ischio', 850, 350)
c.text(60, 316, 'iliofemoral, in front', 42, True, red); c.leader(528, 336, 546, 380, to='ilio')
c.text(60, 600, 'pubofemoral, below', 42, True, teal); c.leader(462, 598, 597, 527, to='pubo')
c.text(880, 456, 'ischiofemoral, behind', 42, True, blue); c.leader(876, 476, 850, 350, to='ischio')
c.save('figs/ligaments.png', 'Each ligament has its own sector round the neck, which is why each resists a different movement.',
       caption_section='3.1')

# ---------------------------------------------------------------- 3. ranges of movement
c = Canvas('The ranges of movement at the hip', h=680, min_label=42)
c.line([(300,380),(1100,380)], grey, 6, obstacle=True)      # the horizontal
c.d.arc([300, 80, 1100, 680], 270, 340, fill=blue, width=18)      # flexion arc, above
c.d.arc([300, 80, 1100, 680], 200, 270, fill=red, width=18)       # extension arc, above-left
c.d.arc([300, 80, 1100, 680], 20, 70, fill=teal, width=18)        # abduction, below right
c.anchor('flex', 1010, 190); c.anchor('ext', 380, 190); c.anchor('abd', 1010, 570)
c.text(1080, 130, 'flexion 120', 42, True, blue); c.leader(1076, 176, 1010, 190, to='flex')
c.text(150, 130, 'extension 20', 42, True, red); c.leader(300, 176, 380, 190, to='ext')
c.text(1080, 584, 'abduction 45', 42, True, teal); c.leader(1076, 590, 1010, 570, to='abd')
c.save('figs/ranges.png', 'The ranges are quoted as arcs, and the number that matters is the difference from the other side.',
       caption_section='6.1')
print('three plates written')
