from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True)
im=Image.new('RGB',(1500,523),'white');d=ImageDraw.Draw(im)
def t(x,y,s,n=35,b=False,c='#1e4048'):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if b else 'Regular')+'.ttf',n);d.text((x,y),s,font=f,fill=c)
t(29,13,'Typical head impaction sites after dislocation',45,True)
for x,col,a,b,c,e in [(29,'#266b70','Anterior dislocation','Posterolateral','humeral head','Classic Hill-Sachs'),(771,'#865b33','Posterior dislocation','Anteromedial','humeral head','Reverse Hill-Sachs')]:
 d.rounded_rectangle((x,92,x+701,422),radius=18,fill='#f5f8f5',outline=col,width=3)
 t(x+24,113,a,39,True,col);d.line((x+24,207,x+675,207),fill='#c7d6d1',width=3)
 t(x+27,172,'Expected impaction site, if present',32,False,col)
 t(x+27,237,b,42,True,col);t(x+27,286,c,37,False,col);t(x+27,359,e,34,True,col)
 cx=x+560;rad=68; cy0=300
 # the socket is drawn, and the head is drawn off it: anterior panel up (anterior), posterior down
 dy = -44 if x==29 else 44
 d.arc((cx-150,cy0-78,cx-96,cy0+78),90,270,fill='#4a5f5c',width=7)
 # the socket is the arc itself; the caption names it, so no label sits on the panel text
 cy=cy0+dy
 d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),fill='#f2e8d4',outline=col,width=4)
 sx=cx+47 if x==29 else cx-47; sy=cy+47 if x==29 else cy-47;d.ellipse((sx-10,sy-10,sx+10,sy+10),fill=col)
 t(cx-8,214,'A',32,True);t(cx-8,380,'P',32,True);t(cx-108,262,'M',32,True);t(cx+82,262,'L',32,True)
t(29,471,'A anterior • P posterior • M medial • L lateral. Head off its socket, schematic, not to scale.',34)
im.save(p/'imprint.png')
