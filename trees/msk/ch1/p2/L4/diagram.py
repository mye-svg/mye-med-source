from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True)
im=Image.new('RGB',(1500,590),'white');d=ImageDraw.Draw(im)
def t(x,y,s,n=36,b=False,c='#1e4048'):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if b else 'Regular')+'.ttf',n);d.text((x,y),s,font=f,fill=c)
t(28,12,'Anterior elbow: superficial and deep relationships',46,True)
t(29,78,'Lateral',33,True);t(1359,78,'Medial',33,True)
d.rounded_rectangle((28,128,1472,246),radius=16,fill='#e9f4ef',outline='#52787a',width=3)
t(51,149,'Superficial tissue',38,True);t(1024,150,'Superficial veins',37,True);t(1024,196,'Pattern varies',33)
d.rounded_rectangle((28,267,1472,328),radius=10,fill='#e8e7cf',outline='#7a7755',width=3);t(52,277,'Bicipital aponeurosis: a deeper fascial sheet',36,True)
for x,w,word,desc,color in [(28,332,'Radial nerve','Lateral margin','#426a8d'),(389,332,'Biceps tendon','More lateral','#586544'),(750,332,'Brachial artery','Middle','#895934'),(1111,361,'Median nerve','More medial','#426a8d')]:
 d.rounded_rectangle((x,355,x+w,486),radius=15,fill='#eef3f0',outline=color,width=3);t(x+19,375,word,36,True,color);t(x+19,429,desc,33,False,color)
t(29,529,'Schematic: usual deep order, not a map for vascular access or needle placement.',34)
im.save(p/'layers.png')
