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
bone, edge, grey, teal, blue, brown = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#865b33'
INK = '#1e4048'
S = 42

# ---------- plate 1: 29 muscles, two groups ----------
c = Canvas('Twenty nine muscles, two groups', h=900, min_label=S)
a = c.box(90, 120, 1410, 330, fill='#eef4f5', outline=blue, r=10)
c.text(120, 140, '10 extrinsic', S, True, blue, inside=a)
c.text(120, 200, 'belly in the leg, tendon crossing the ankle', S, False, grey, inside=a)
c.text(120, 250, 'supplied by leg nerves, and failure shows as a whole foot movement', S, False, grey, inside=a)
b = c.box(90, 360, 740, 650, fill='#f3efe4', outline=teal, r=10)
d = c.box(760, 360, 1410, 650, fill='#f3efe4', outline=brown, r=10)
c.text(120, 380, '19 intrinsic', S, True, teal, inside=b)
c.text(120, 440, 'both ends inside the foot', S, False, grey, inside=b)
c.text(120, 490, 'dorsal group on the top', S, False, grey, inside=b)
c.text(120, 540, 'plantar group in the sole', S, False, grey, inside=b)
c.text(790, 380, 'the plantar group', S, True, brown, inside=d)
c.text(790, 440, 'arranged in four layers', S, False, grey, inside=d)
c.text(790, 490, 'each layer a depth', S, False, grey, inside=d)
c.text(790, 540, 'and a step in the dissection', S, False, grey, inside=d)
c.text(760, 730, 'the nerve of an intrinsic muscle is a foot nerve', S, False, INK, anchor='ma')
c.text(760, 800, 'so its failure shows in the toes and the arch', S, False, INK, anchor='ma')
c.save('figs/groups.png', 'The twenty nine muscles of the foot divided into ten extrinsic and nineteen intrinsic, with the intrinsic group divided into a dorsal group and four plantar layers.',
       caption_section='1.1')

# ---------- plate 2: the four plantar layers ----------
c = Canvas('The four layers of the sole', h=1080, min_label=S)
rows = [('1','abductor hallucis, flexor digitorum brevis, abductor digiti minimi', teal),
        ('2','quadratus plantae, four lumbricals', blue),
        ('3','flexor hallucis brevis, adductor hallucis, flexor digiti minimi brevis', brown),
        ('4','three plantar interossei', edge)]
y = 120
for n, name, col in rows:
    bx = c.box(110, y, 1400, y + 190, fill='#f3efe4', outline=col, r=10)
    c.text(140, y + 20, 'layer ' + n, S, True, col, inside=bx)
    c.text(140, y + 80, name, S, False, INK, inside=bx)
    y += 210
c.text(760, 1020, 'the first layer lies directly under the plantar aponeurosis', S, False, INK, anchor='ma')
c.save('figs/layers.png', 'The four layers of plantar intrinsic muscles, each with the muscles it contains, from the first layer under the plantar aponeurosis to the interossei.',
       caption_section='4.1')

# ---------- plate 3: the two nerves of the sole ----------
c = Canvas('Which nerve owns which part of the sole', h=900, min_label=S)
m = c.box(90, 130, 740, 620, fill='#eef4f5', outline=teal, r=10)
l = c.box(760, 130, 1410, 620, fill='#f3efe4', outline=brown, r=10)
c.text(120, 150, 'medial plantar', S, True, teal, inside=m)
c.text(120, 210, 'skin of the medial sole', S, False, grey, inside=m)
c.text(120, 260, 'and the first three toes', S, False, grey, inside=m)
c.text(120, 330, 'abductor hallucis', S, False, grey, inside=m)
c.text(120, 380, 'flexor digitorum brevis', S, False, grey, inside=m)
c.text(120, 430, 'flexor hallucis brevis', S, False, grey, inside=m)
c.text(120, 480, 'first lumbrical', S, False, grey, inside=m)
c.text(790, 150, 'lateral plantar', S, True, brown, inside=l)
c.text(790, 210, 'skin of the lateral sole', S, False, grey, inside=l)
c.text(790, 260, 'and the lateral toes', S, False, grey, inside=l)
c.text(790, 330, 'quadratus plantae', S, False, grey, inside=l)
c.text(790, 380, 'lumbricals 2 to 4', S, False, grey, inside=l)
c.text(790, 430, 'adductor and flexor digiti minimi', S, False, grey, inside=l)
c.text(790, 480, 'all the interossei', S, False, grey, inside=l)
c.text(760, 700, 'the line between them runs down the middle of the sole', S, False, INK, anchor='ma')
c.text(760, 770, 'and between the third and fourth toes', S, False, INK, anchor='ma')
c.save('figs/sole-nerves.png', 'The medial and lateral plantar nerves drawn as the half of the sole each one supplies, with the muscles each takes.',
       caption_section='8.1')

# ---------- plate 4: what the intrinsics do at the toe ----------
c = Canvas('What the intrinsic muscles hold at the toe', h=880, min_label=S)
a = c.box(90, 120, 700, 420, fill='#eef4f5', outline=teal, r=10)
b = c.box(760, 120, 1410, 420, fill='#eef4f5', outline=teal, r=10)
c.text(120, 140, 'at the MTP joint', S, True, teal, inside=a)
c.text(120, 200, 'the intrinsics flex it', S, False, grey, inside=a)
c.text(120, 250, 'so the toe stays flat', S, False, grey, inside=a)
c.text(790, 140, 'at the IP joints', S, True, teal, inside=b)
c.text(790, 200, 'the intrinsics extend them', S, False, grey, inside=b)
c.text(790, 250, 'so the toe does not curl', S, False, grey, inside=b)
c.text(760, 500, 'with the intrinsics gone the long tendons act unopposed', S, False, INK, anchor='ma')
c.text(760, 570, 'and the toe takes up a fixed clawed posture', S, False, INK, anchor='ma')
c.text(760, 660, 'the posture names the muscles, not the cause', S, False, INK, anchor='ma')
c.save('figs/toe-action.png', 'The two parts of the intrinsic action at the toe, flexion at the metatarsophalangeal joint and extension at the interphalangeal joints, and what follows when both are lost.',
       caption_section='10.1')
print('four plates written')
