import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.79'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
grey, teal, blue, brown = '#6b6b6b', '#27656a', '#2b5d8a', '#865b33'
INK = '#1e4048'
S = 42

c = Canvas('Two phases, one supporting, one advancing', h=1040, min_label=S)
a = c.box(70, 80, 1450, 340, fill='#eef4f5', outline=blue, r=10)
c.text(100, 110, 'stance', S, True, blue, inside=a)
c.text(100, 180, 'the body is carried over the foot', S, False, grey, inside=a)
c.text(100, 250, 'and the other limb is in swing', S, False, grey, inside=a)
b = c.box(70, 380, 1450, 640, fill='#f3efe4', outline=brown, r=10)
c.text(100, 410, 'swing', S, True, brown, inside=b)
c.text(100, 480, 'the limb advances to the next contact', S, False, grey, inside=b)
c.text(100, 550, 'and the foot must clear the ground', S, False, grey, inside=b)
e = c.box(70, 680, 1450, 920, fill='#e6eef0', outline=teal, r=10)
c.text(100, 710, 'the cycle repeats', S, True, teal, inside=e)
c.text(100, 780, 'one heel strike to the next on the same side,', S, False, grey, inside=e)
c.text(100, 840, 'with the phases timed by the speed of walking', S, False, grey, inside=e)
c.text(750, 985, 'most abnormal gaits alter the duration or the quality of one phase', S, False, INK, anchor='ma')
c.save('figs/cycle.png', 'The gait cycle drawn as stance and swing, with the body carried over one foot while the other advances, and the phases timed by walking speed.',
       caption_section='3.1')

c = Canvas('The pelvis drops on the unsupported side', h=1090, min_label=S)
a = c.box(70, 70, 1450, 390, fill='#eef4f5', outline=blue, r=10)
c.text(100, 110, 'standing on one leg', S, True, blue, inside=a)
c.text(100, 180, 'the centre of gravity passes through', S, False, grey, inside=a)
c.text(100, 245, 'the pubic symphysis', S, False, grey, inside=a)
c.text(100, 300, 'so the pelvis tends to drop on the free side', S, False, grey, inside=a)
b = c.box(70, 410, 1450, 670, fill='#f3efe4', outline=brown, r=10)
c.text(100, 440, 'the abductors hold it level', S, True, brown, inside=b)
c.text(100, 510, 'gluteus medius and minimus,', S, False, grey, inside=b)
c.text(100, 575, 'on the side being stood on', S, False, grey, inside=b)
e = c.box(70, 710, 1450, 960, fill='#e6eef0', outline=teal, r=10)
c.text(100, 740, 'when they are weak the trunk lurches', S, True, teal, inside=e)
c.text(100, 810, 'over that side to keep the weight over the foot,', S, False, grey, inside=e)
c.text(100, 875, 'and both sides weak gives the waddling gait', S, False, grey, inside=e)
c.text(750, 1030, 'the drop is on the unsupported side, the lesion is on the standing side', S, False, INK, anchor='ma')
c.save('figs/trendelenburg.png', 'The pelvis in single leg stance, held level by the abductors on the standing side, dropping on the free side when they are weak, with the trunk lurch that compensates.',
       caption_section='6.1')

c = Canvas('The knee lifts because the foot cannot', h=1130, min_label=S)
a = c.box(70, 70, 1450, 400, fill='#eef4f5', outline=blue, r=10)
c.text(100, 100, 'foot drop', S, True, blue, inside=a)
c.text(100, 180, 'the dorsiflexors are weak, so the foot', S, False, grey, inside=a)
c.text(100, 245, 'cannot be lifted at heel strike', S, False, grey, inside=a)
c.text(100, 320, 'and it lands flat, then drags', S, False, grey, inside=a)
b = c.box(70, 440, 1450, 720, fill='#f3efe4', outline=brown, r=10)
c.text(100, 470, 'the compensation', S, True, brown, inside=b)
c.text(100, 540, 'the knee is lifted higher than it needs', S, False, grey, inside=b)
c.text(100, 610, 'to clear toes that cannot be raised', S, False, grey, inside=b)
e = c.box(70, 760, 1450, 1010, fill='#e6eef0', outline=teal, r=10)
c.text(100, 790, 'where the lesion can be', S, True, teal, inside=e)
c.text(100, 860, 'the L5 root, the plexus, the common peroneal', S, False, grey, inside=e)
c.text(100, 925, 'nerve or the deep peroneal nerve', S, False, grey, inside=e)
c.text(750, 1075, 'the sensory loss and the electrical study name the site', S, False, INK, anchor='ma')
c.save('figs/footdrop.png', 'The foot in swing with and without dorsiflexion, showing the flat contact and toe drag of foot drop and the high step used to clear it.',
       caption_section='8.1')
print('three plates written')
