from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=Path(__file__).resolve().parent/'figs';p.mkdir(exist_ok=True)
im=Image.new('RGB',(1500,550),'white');d=ImageDraw.Draw(im)
def t(pos,msg,size=36,bold=False,color='#1e4048'):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if bold else 'Regular')+'.ttf',size);d.text(pos,msg,font=f,fill=color)
def arrow(start,end,col='#27656a'):
 import math
 d.line((start,end),fill=col,width=7)
 a=math.atan2(end[1]-start[1],end[0]-start[0]);o=(end[0]-24*math.cos(a),end[1]-24*math.sin(a));d.polygon([end,(o[0]-11*math.sin(a),o[1]+11*math.cos(a)),(o[0]+11*math.sin(a),o[1]-11*math.cos(a))],fill=col)
def box(bounds,color,lines):
 d.rounded_rectangle(bounds,radius=14,fill=color,outline='#668185',width=3); x,y,_,_=bounds
 for j,line in enumerate(lines):t((x+17,y+10+41*j),line,32,j==0)
t((30,12),'Suprascapular nerve: order of motor branches',45,True)
box((30,197,351,304),'#eaf3e8',['Suprascapular','nerve enters']);box((407,197,766,304),'#e4f0f0',['Suprascapular notch','Superior border']);box((831,197,1168,304),'#e4f0f0',['Spinoglenoid notch','Lateral scapular spine']);box((1207,197,1470,304),'#eaf3e8',['Infraspinatus','Motor branch']);box((520,378,1135,483),'#eaf3e8',['Supraspinatus','Motor branch before second notch']);
arrow((352,250),(400,250));arrow((768,250),(824,250));arrow((1169,250),(1201,250));d.line(((797,251),(797,324)),fill='#27656a',width=7);arrow((797,324),(797,371));d.ellipse((791,244,804,257),fill='#27656a');
t((30,513),'Schematic branch map. Not a surgical landmark.',34)
im.save(p/'notches.png')
