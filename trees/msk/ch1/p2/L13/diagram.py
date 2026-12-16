from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

p = Path(__file__).parent / 'figs'
p.mkdir(exist_ok=True)
ink = '#1e4048'; bone = '#f4e8cb'; edge = '#8e7e62'
teal = '#216c63'; blue = '#416c88'; red = '#8a443b'; grey = '#6b6b6b'
MIN = 34          # smallest label, prints at 10.9 pt in a 480 pt column

im = None; d = None


def font(n=MIN, b=False):
    return ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'
                              + ('Bold' if b else 'Regular') + '.ttf', n)


def t(x, y, s, n=MIN, b=False, c=ink, anchor='la'):
    d.text((x, y), s, font=font(n, b), fill=c, anchor=anchor)


def l(pts, c=ink, wd=4):
    d.line(pts, fill=c, width=wd, joint='curve')


def bx(x1, y1, x2, y2, c=bone, r=14, outline=edge, wd=4):
    d.rounded_rectangle((x1, y1, x2, y2), radius=r, fill=c, outline=outline, width=wd)


def fits(s, n, width, b=False, where=''):
    w = font(n, b).getlength(s)
    if w > width:
        raise SystemExit('LABEL OVERFLOW at %s: %r is %.0f px in %.0f px' % (where, s, w, width))


def bez(p0, p1, p2, n=48):
    out = []
    for i in range(n + 1):
        u = i / n
        out.append(((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
                    (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]))
    return out


def bg(title, h=680):
    global im, d
    im = Image.new('RGB', (1500, h), 'white')
    d = ImageDraw.Draw(im)
    t(34, 14, title, 44, True)


def save(name, foot, foot_y=620):
    t(34, foot_y, foot, MIN, c=grey)
    im.save(p / (name + '.png'))


# ---------------------------------------------------------------- 1. the ladder
bg('The five stages')
stages = [
    ('5 roots', 'C5 to T1', 'gives the dorsal scapular and long thoracic nerves'),
    ('3 trunks', 'upper, middle, lower', 'gives the suprascapular nerve'),
    ('6 divisions', 'anterior and posterior', 'gives no branch'),
    ('3 cords', 'lateral, posterior, medial', 'gives the pectoral and subscapular nerves'),
    ('5 nerves', 'five named nerves', 'supplies the muscles and skin'),
]
y = 92
for i, (name, detail, note) in enumerate(stages):
    bx(40, y, 420, y + 88, c=bone if i % 2 == 0 else '#eef4e6')
    t(60, y + 8, name, 40, True)
    fits(detail, 32, 420 - 40 - 30, where='stage detail')
    t(60, y + 50, detail, 32, c=grey)
    l([(420, y + 44), (480, y + 44)], ink, 5)
    d.polygon([(480, y + 44), (466, y + 36), (466, y + 52)], fill=ink)
    fits(note, MIN, 1500 - 40 - 500, where='stage note')
    t(498, y + 14, note, MIN, c=ink)
    if i < 4:
        l([(230, y + 88), (230, y + 108)], ink, 4)
    y += 108
save('scheme', 'Five counts to keep: 5, 3, 6, 3, 5. Only the divisions give nothing out.', foot_y=648)

# ------------------------------------------------------------ 2. the triangle
bg('The interscalene triangle', h=760)
l([(340, 530), (830, 530)], ink, 9)          # first rib
t(585, 552, 'First rib', MIN, True, anchor='ma')

for nm, yc in [('Upper trunk', 220), ('Middle trunk', 310), ('Lower trunk', 400)]:
    d.ellipse((610, yc - 30, 670, yc + 30), fill='#eef4e6', outline=teal, width=4)
    t(600, yc - 17, nm, MIN, c=teal, anchor='ra')
    l([(604, yc), (610, yc)], teal, 3)

# the artery over the trunks, because a front view sees it first
d.rounded_rectangle((380, 435, 810, 477), radius=21, fill='#f6dcd8', outline=red, width=4)
# the two muscles last: both the artery and the trunks pass behind them
l([(300, 110), (390, 520)], ink, 7)          # scalenus anterior
l([(860, 110), (760, 520)], ink, 7)          # scalenus medius
t(300, 58, 'Scalenus anterior', MIN, True)
t(860, 58, 'Scalenus medius', MIN, True)
t(824, 424, 'Subclavian artery', MIN, c=red)
l([(820, 440), (814, 452)], red, 3)
f1 = 'Front view: the artery at the base, the upper and middle trunks above it,'
f2 = 'the lower trunk behind it on the rib, which is why it is pressed first.'
fits(f1, MIN, 1432, where='footer 1')
fits(f2, MIN, 1432, where='footer 2')
t(34, 664, f1, MIN, c=grey)
t(34, 706, f2, MIN, c=grey)
im.save(p / 'triangle.png')
print('figures written, min label %d px = %.1f pt at 480 pt column' % (MIN, MIN * 480.24 / 1500))
