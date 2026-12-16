from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
im=Image.new('RGB',(1220,395),'white'); d=ImageDraw.Draw(im); root='/usr/share/fonts/truetype/liberation2/LiberationSans-'
def t(x,y,v,b=False,size=33): d.text((x,y),v,font=ImageFont.truetype(root+('Bold' if b else 'Regular')+'.ttf',size),fill='#1e4048')
body='#e4e9bf'; art='#30616b'; fluid='#dbeef4'; cap='#172f36'; sm='#6b9144'
t(30,8,'A cavity between separate articular surfaces',True,38)
d.rounded_rectangle((105,100,665,328),72,fill=fluid,outline=cap,width=9)
left=[(35,111),(202,111),(241,122),(294,149),(316,180),(316,248),(294,279),(241,306),(202,317),(35,317)]
right=[(770-x,y) for x,y in left]
for poly in (left,right): d.polygon(poly,fill=body,outline='#8d9d68',width=2)
curve=[(248,129),(296,151),(317,181),(317,247),(296,277),(248,299)]
for c in (curve,[(770-x,y) for x,y in curve]): d.line(c,fill=art,width=16,joint='curve')
d.line([(252,129),(290,113),(480,113),(518,129)],fill=sm,width=8,joint='curve'); d.line([(252,299),(290,315),(480,315),(518,299)],fill=sm,width=8,joint='curve')
for idx,(y,c,l) in enumerate([(79,body,'Bone'),(140,art,'Articular cartilage'),(201,fluid,'Cavity and fluid'),(262,sm,'Synovial lining'),(323,cap,'Fibrous capsule')]):
 d.rectangle((760,y,795,y+29),fill=c,outline=cap,width=2); t(817,y-4,l)
p=Path(__file__).parent/'figs'; p.mkdir(exist_ok=True);im.save(p/'cavity.png')
