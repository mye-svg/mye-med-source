from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
im=Image.new('RGB',(1500,725),'white'); d=ImageDraw.Draw(im); root='/usr/share/fonts/truetype/liberation2/LiberationSans-'; ink='#1c4147'; bone='#e8dfc6'; bd='#8d7a53'
def t(x,y,s,b=False,n=36,c=ink):d.text((x,y),s,font=ImageFont.truetype(root+('Bold' if b else 'Regular')+'.ttf',n),fill=c)
def line(ps,c=ink,w=4):d.line(ps,fill=c,width=w,joint='curve')
def sac(box,c,out):d.ellipse(box,fill=c,outline=out,width=4)
t(36,8,'Anterior knee: four different fluid spaces',True,47)
t(36,66,'Lateral view; front of knee is to the left',False,36)
# Femur, tibia, patella.
d.polygon([(658,116),(765,116),(756,228),(790,303),(790,361),(742,395),(653,386),(626,349),(633,287),(652,225)],fill=bone,outline=bd,width=5)
d.polygon([(625,423),(757,419),(792,448),(782,514),(752,564),(745,628),(686,682),(621,668),(628,546),(614,514),(598,470)],fill=bone,outline=bd,width=5)
d.ellipse((503,323,590,433),fill=bone,outline=bd,width=5)
# Tendons and skin side.
line([(544,123),(543,195),(544,272),(545,329)],'#64797d',27);line([(547,422),(558,479),(577,529),(612,550)],'#64797d',27)
line([(439,121),(423,237),(424,344),(432,449),(480,554),(526,641)],'#a5a5ab',5)
# Schematic colored cavities have exaggerated width for legibility.
sac((565,165,628,300),'#b2dfd5','#26796c');sac((451,335,491,419),'#e4bda3','#995838');sac((505,485,558,553),'#ebd78e','#806820');sac((579,457,617,520),'#b9cadd','#385e83')
# Labels and leaders.
for x,y,s,pts,col in [
(918,144,'Suprapatellar recess',[(627,214),(767,164),(899,164)],'#26796c'),
(25,346,'Prepatellar bursa',[(451,381),(370,368),(382,368)],'#995838'),
(25,486,'Superficial infrapatellar',[(505,522),(462,511),(428,511)],'#806820'),
(907,676,'Deep infrapatellar bursa',[(598,520),(616,545),(615,580),(600,660),(625,696),(893,696)],'#385e83'),
(894,290,'Femur',[(775,321),(861,310),(883,310)],ink),
(899,635,'Tibia',[(748,645),(851,654),(882,654)],ink)]:
 line(pts,col,4);t(x,y,s,True,36,c=col)
t(26,530,'bursa',False,36,c='#806820')
t(80,183,'Quadriceps tendon',False,36);line([(401,205),(483,205),(530,201)],'#71888c',4)
t(99,266,'Patella',False,36);line([(250,290),(474,290),(516,340)],'#71888c',4)
t(27,616,'Patellar tendon',False,36);line([(290,641),(426,641),(582,537)],'#71888c',4)
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True);im.save(p/'anterior.png',dpi=(220,220))
