from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
p=Path(__file__).parent/'figs'; p.mkdir(exist_ok=True)
im=Image.new('RGB',(1500,600),'white');d=ImageDraw.Draw(im)
def t(x,y,s,n=34,b=False,color='#1e4048'):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if b else 'Regular')+'.ttf',n);d.text((x,y),s,font=f,fill=color)
t(27,12,'Three humeral landmarks and their nearby nerves',45,True)
d.polygon([(178,205),(132,157),(143,113),(174,94),(221,99),(247,127),(250,177),(235,220),(230,337),(241,429),(270,483),(270,520),(239,535),(215,525),(193,538),(155,524),(147,497),(170,432),(175,332)],fill='#efe3c4',outline='#806e4e',width=5)
for y,xy,level,detail,color in [(109,(242,204),'Surgical neck','Axillary nerve: posterolateral proximal region','#27656a'),(256,(212,337),'Radial groove','Radial nerve: posterior shaft region','#7b5826'),(403,(243,510),'Medial epicondyle','Ulnar nerve: passes behind this prominence','#315d84')]:
 d.line([xy,(300,xy[1]),(417,y+52),(455,y+52)],fill=color,width=4); x,yy=xy;d.ellipse((x-7,yy-7,x+7,yy+7),fill=color)
 d.rounded_rectangle((455,y,1468,y+104),radius=12,fill='#ecf3f0',outline=color,width=3);t(479,y+11,level,36,True,color);t(479,y+55,detail,34,False,color)
t(28,556,'Markers show approximate levels, not a traced route or a test point.',32)
im.save(p/'levels.png')
