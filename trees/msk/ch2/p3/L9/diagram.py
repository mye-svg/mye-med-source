from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

LABELS = ["Load and capacity against time", "Time", "Load", "Capacity",
          "Load above capacity: damage accumulates", "Earlier", "Later",
          "training rises in steps", "tissue adapts with a lag"]

p = Path(__file__).parent / 'figs'
p.mkdir(exist_ok=True)
W, H = 1500, 780
im = Image.new('RGB', (W, H), 'white')
d = ImageDraw.Draw(im)


def f(sz, b=False):
    return ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'
                              + ('Bold' if b else 'Regular') + '.ttf', sz)


def t(x, y, s, sz=34, b=False, c='#1e4048', a=None):
    d.text((x, y), s, font=f(sz, b), fill=c, anchor=a)


INK, LOAD, CAP, BAND, AX = '#1e4048', '#925636', '#437274', '#eef1e6', '#5b6b5a'
X0, Y0, X1, Y1 = 180, 600, 1400, 600
d.line([X0, 120, X0, Y0], fill=AX, width=6)
d.line([X0, Y0, X1, Y0], fill=AX, width=6)
t(X0 - 26, 130, 'Load', 36, True, a='rm')
t(X1 - 10, Y0 + 16, 'Time', 36, True, a='ra')

# stepped load line: four steps rising
steps = [(X0, 520), (430, 520), (430, 470), (700, 470), (700, 400), (980, 400), (980, 300), (1240, 300)]
# capacity curve: follows with a lag, always below the load
cap = [(X0, 560), (430, 545), (700, 500), (980, 445), (1240, 375)]

# shaded band between capacity and load
poly = steps + [(1240, 375), (980, 445), (700, 500), (430, 545), (X0, 560)]
d.polygon(poly, fill=BAND)
d.line(steps, fill=LOAD, width=8, joint='curve')
d.line(cap, fill=CAP, width=8, joint='curve')

t(300, 200, 'Load above capacity:', 34, True, a='lm')
t(300, 246, 'damage accumulates', 34, True, a='lm')

t(1180, 560, 'Capacity', 36, True, CAP, a='ra')
t(1180, 214, 'Load', 36, True, LOAD, a='ra')

t(X0, 700, 'Load rises in steps as training increases; capacity follows with a lag of weeks to months.', 32)
t(X0, 24, 'Load and capacity against time', 42, True)

im.save(p / 'load-vs-capacity.png')
print('drawn', im.size)
