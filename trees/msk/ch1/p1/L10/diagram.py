from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from random import Random
im=Image.new('RGB',(1500,680),'white'); d=ImageDraw.Draw(im); root='/usr/share/fonts/truetype/liberation2/LiberationSans-'; r=Random(31)
def t(x,y,s,b=False,n=36): d.text((x,y),s,font=ImageFont.truetype(root+('Bold' if b else 'Regular')+'.ttf',n),fill='#1a3d43')
t(46,13,'Articular cartilage: from joint cavity to bone',True,49)
x0=55;x1=840
bounds=[96,192,282,422,513,635]
for i,c in enumerate(['#cde4df','#d7e7db','#e7edd0','#d3db95','#e6dbc7']):d.rectangle((x0,bounds[i],x1,bounds[i+1]),fill=c)
for y in (113,173):
 for x in range(89,813,108):d.ellipse((x,y,x+40,y+13),fill='#44716c')
for i in range(11):
 x=r.randrange(94,807);y=r.randrange(206,261);d.ellipse((x,y,x+22,y+17),fill='#4d756a')
for x in range(106,810,115):
 for y in range(305,393,28):d.ellipse((x,y,x+17,y+26),fill='#63774e')
for x in range(112,808,129):
 d.ellipse((x,464,x+17,486),fill='#65764c')
for x in range(90,820,150):d.line([(x-9,620),(x+47,554),(x+90,534)],fill='#b29973',width=14)
d.line((x0,96,x1,96),fill='#416c69',width=5)
d.line((x0,422,x1,422),fill='#8d542a',width=8)
d.line((x0,513,x1,513),fill='#7c715d',width=4)
for y,lab in [(134,'Superficial zone'),(236,'Middle zone'),(345,'Deep uncalcified zone'),(423,'Tidemark'),(477,'Calcified cartilage'),(575,'Subchondral bone')]:
 d.line(((840,y),(923,y)),fill='#8d542a' if y==423 else '#66828a',width=4);t(956,y-20,lab,y==423)
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True);im.save(p/'layers.png',dpi=(220,220))
