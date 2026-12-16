from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
im=Image.new('RGB',(1440,480),'white');d=ImageDraw.Draw(im);f='/usr/share/fonts/truetype/liberation2/LiberationSans-'
def t(x,y,v,b=False,s=36):d.text((x,y),v,font=ImageFont.truetype(f+('Bold' if b else 'Regular')+'.ttf',s),fill='#1e4048')
t(40,9,'Greater and lesser sciatic passageways',True,45)
d.polygon([(155,98),(207,80),(230,150),(209,280),(172,331),(133,288),(130,152)],fill='#e7eacb',outline='#56735f',width=4)
d.polygon([(780,78),(874,116),(860,223),(842,397),(772,427),(715,385),(729,321),(650,259),(724,229),(737,171)],fill='#c4d3a0',outline='#56735f',width=4)
d.polygon([(212,147),(737,168),(719,226),(650,259),(225,257)],fill='#daf0f0')
d.polygon([(219,267),(650,259),(729,321),(714,377),(207,288)],fill='#faeed5')
d.line((205,253,653,257),fill='#56735f',width=10);d.line((171,279,741,398),fill='#7d875b',width=10)
t(277,121,'Greater sciatic foramen',True);t(233,396,'Lesser sciatic foramen',True);d.line((350,388,396,304),fill='#677a7f',width=3)
d.line([(450,177),(534,193),(612,228),(607,278),(543,300),(473,293)],fill='#8f4828',width=8,joint='curve')
d.polygon([(469,292),(499,281),(495,305)],fill='#8f4828');d.polygon([(604,225),(581,220),(594,245)],fill='#8f4828')
for line in [((209,118),(78,111)),((658,257),(917,217)),((744,392),(898,407)),((235,255),(240,68)),((670,390),(698,418))]:d.line(line,fill='#677a7f',width=3)
t(32,78,'Sacrum',False,32);t(928,194,'Ischial spine',False,34);t(908,389,'Ischial tuberosity',False,34);t(250,53,'Sacrospinous ligament',False,34);t(695,426,'Sacrotuberous ligament',False,34)
d.line((910,297,955,297),fill='#8f4828',width=8);t(973,277,'Pudendal route',False,34)
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True);im.save(p/'sciatic.png',dpi=(200,200))
