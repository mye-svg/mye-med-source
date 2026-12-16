from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

LABELS = ["The three lever classes", "Fulcrum", "Effort", "Load",
          "First class", "Second class", "Third class"]

p = Path(__file__).parent / 'figs'
p.mkdir(exist_ok=True)
# 1500 x 720 canvas. Row spacing is 210 px because a row's own labels reach 118 px above the
# beam (Effort, Load) and 98 px below it (Fulcrum): at the old 160 px spacing, row 1's Fulcrum
# label and row 2's Effort label landed on top of each other at the same x, and row 3's Fulcrum
# label was clipped by the bottom edge. Read at print size, not measured.
W, H = 1500, 740
im = Image.new('RGB', (W, H), 'white')
d = ImageDraw.Draw(im)


def f(sz, b=False):
    return ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'
                              + ('Bold' if b else 'Regular') + '.ttf', sz)


def t(x, y, s, sz=40, b=False, c='#1e4048', a=None):
    d.text((x, y), s, font=f(sz, b), fill=c, anchor=a)


t(24, 10, 'The three lever classes', 44, True)

BEAM = 24          # px from a row's label band to the beam
UP = 112           # label height above the beam
DOWN = 66          # fulcrum label offset below the beam


def lever(y, order, title):
    x0, x1 = 120, 1340
    d.line([x0, y, x1, y], fill='#5b6b5a', width=10)
    xs = {0: {'F': 300, 'E': 620, 'L': 940},
          1: {'E': 300, 'L': 620, 'F': 940},
          2: {'F': 300, 'L': 620, 'E': 940}}[order]
    for k, x in xs.items():
        if k == 'F':
            d.polygon([(x, y), (x - 36, y + 60), (x + 36, y + 60)], fill='#925636')
            # Beside the triangle, not under it. Under it, the label of one row landed in the
            # same column as the Effort label of the row below, and the two read as a single
            # two-line label for one point.
            t(x - 48, y + 34, 'Fulcrum', 34, a='rm')
        elif k == 'E':
            d.line([x, y, x, y - 74], fill='#437274', width=8)
            d.polygon([(x, y - 74), (x - 17, y - 46), (x + 17, y - 46)], fill='#437274')
            t(x, y - UP, 'Effort', 34, a='ma')
        else:
            d.rectangle([x - 46, y - 74, x + 46, y - 12], fill='#e8e2d2',
                        outline='#7c7055', width=4)
            t(x, y - UP, 'Load', 34, a='ma')
    t(1180, y - 46, title, 36, True)


lever(210, 0, 'First class')
lever(410, 1, 'Second class')
lever(610, 2, 'Third class')
im.save(p / 'levers.png')
print('drawn', im.size)
