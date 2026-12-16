from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True)
ink='#1e4048'; muscle='#c47866'; light='#f4e8cb'; edge='#8e7e62'; nerve='#216c63'; blue='#416c88'
def t(x,y,s,n=35,b=False,c=ink):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if b else 'Regular')+'.ttf',n); d.text((x,y),s,font=f,fill=c)
def l(pts,c=ink,w=4):d.line(pts,fill=c,width=w,joint='curve')
def shape(pts,c=light,e=edge):d.polygon(pts,fill=c,outline=e,width=4)
def ell(box,c=muscle,e='#8a443b'):d.ellipse(box,fill=c,outline=e,width=4)
def bg(title):
 global im,d
 im=Image.new('RGB',(1500,650),'white');d=ImageDraw.Draw(im);t(34,15,title,47,True)
def outline(x,y):
 pts=[(121,451),(82,372),(33,308),(10,257),(21,231),(47,224),(87,248),(116,290),(118,130),(124,89),(145,78),(163,93),(167,220),(179,218),(182,69),(192,34),(214,33),(229,62),(229,208),(244,209),(249,102),(264,77),(284,80),(295,106),(288,218),(307,223),(320,157),(339,139),(357,144),(368,167),(353,282),(339,359),(330,405),(307,453),(303,491),(123,491)]
 shape([(i+x,j+y) for i,j in pts], '#fcf6e9')
def call(points,x,y,label,c=ink):l(points,c);t(x,y,label,34,True,c)
def save(name,foot):t(35,601,foot,34);im.save(p/(name+'.png'))
def phal(a,b,c=light,w=24):
 l([a,b],edge,w+5);l([a,b],c,w)
def hinge(a):
 x,y=a;ell((x-9,y-9,x+9,y+9),'#fffdf6',edge)
bg('Claw posture: check each of the three joints')
for section,desc,y,pts in [(0,'Neutral finger',208,[(310,236),(505,236),(698,236),(895,236),(1050,236)]),(1,'Claw pattern',460,[(310,465),(505,465),(650,353),(794,420),(887,520)])]:
 t(32,y,desc,36,True)
 for a,b in zip(pts,pts[1:]):phal(a,b)
 for a in pts[1:-1]:hinge(a)
 if not section:
  t(474,154,'MCP',34,True);t(668,154,'PIP',34,True);t(864,154,'DIP',34,True)
 else:
  call([(505,463),(522,542),(541,552)],553,550,'MCP hyperextension',blue)
  call([(650,351),(679,312),(715,312)],727,293,'PIP flexion',nerve)
  call([(794,416),(853,390),(905,390)],916,370,'DIP flexion',nerve)
save('claw','Dorsal is up. MCP = knuckle; PIP and DIP = proximal and distal finger joints.')
bg('Dorsal extensor expansion: two distinct insertion levels')
for a,b in [((225,337),(430,337)),((467,337),(696,337)),((733,337),(956,337)),((993,337),(1198,337))]:phal(a,b,w=52)
for x in [448,715,974]:hinge((x,337))
l([(208,336),(451,336),(561,336),(673,336),(742,336)],blue,13)
for y in [289,388]:l([(463,334),(537,y),(682,y),(797,y),(893,y),(968,325 if y==289 else 347),(1006,336)],nerve,10)
call([(499,337),(535,230),(574,230)],585,207,'Central slip',blue);call([(741,335),(792,202),(871,202)],884,181,'Middle phalanx insertion',blue)
call([(773,388),(809,465),(860,465)],871,444,'Paired lateral bands',nerve);call([(1005,335),(1055,264),(1126,264)],1137,243,'Terminal insertion',nerve)
t(390,438,'Knuckle',34,True);t(647,507,'PIP joint',34,True);t(986,531,'DIP joint',34,True)
save('expansion','Dorsal view. Terminal tendon ends at the dorsal base of the distal phalanx.')
bg('Mallet finger: the tip no longer extends actively')
for j,(y,name) in enumerate([(214,'Neutral distal joint'),(446,'Distal extension lag')]):
 t(45,y-24,name,37,True)
 pts=[(480,y),(649,y),(851,y),(1042,y if j==0 else y+79)]
 for a,b in zip(pts,pts[1:]):phal(a,b,w=32)
 for a in pts[1:-1]:hinge(a)
 l([(654,y-22),(744,y-32),(820,y-29),(874,y-20)],nerve,9) if not j else l([(654,y-22),(744,y-32),(817,y-26)],nerve,9)
 if j:l([(865,y+2),(899,y+15)],nerve,9);call([(830,y-17),(871,y-92),(924,y-92)],937,y-113,'Terminal tendon gap','#8a443b')
 if not j:call([(865,y-21),(929,y-57),(1032,y-57)],1046,y-80,'Terminal insertion',nerve)
 t(778,y+35,'DIP joint',34,True)
save('mallet','Dorsal is up. The gap marks the injured region, not the type of tissue failure.')
bg('Palmar fascial cord and its effect at one joint');outline(475,82)
l([(747,542),(747,480),(749,394),(751,313)],'#8a443b',15)
for a in [(750,396),(749,413)]:ell((a[0]-8,a[1]-8,a[0]+8,a[1]+8),'#fffdf6','#8a443b')
call([(743,498),(521,486),(455,453)],54,415,'Superficial fascial cord','#8a443b');call([(750,395),(501,354),(427,354)],55,332,'Skin pitting','#8a443b')
t(937,120,'Side inset',39,True);t(937,182,'Example: flexed knuckle',34)
for a,b in [((947,358),(1106,358)),((1106,358),(1201,432)),((1201,432),(1300,497))]:phal(a,b,w=27)
hinge((1106,358));call([(1106,353),(1150,299),(1181,299)],1192,278,'Knuckle',blue)
save('fascia','A surface relationship, not a comparison of palpable cords and tendon strength.')
bg('Two long finger flexors, two phalangeal attachments')
for a,b in [((126,343),(406,343)),((442,343),(655,343)),((691,343),(902,343)),((937,343),(1182,343))]:phal(a,b,w=53)
for x in [424,673,919]:hinge((x,343))
l([(144,455),(389,456),(569,454),(710,450),(870,444),(944,420),(963,365)],blue,12)
l([(142,418),(405,418),(548,411),(618,418),(695,372)],nerve,10);l([(548,411),(637,391),(713,374)],nerve,8)
d.arc((379,344,472,510),0,180,fill='#8a443b',width=8)
call([(432,505),(448,531),(478,531)],487,510,'A1 pulley region','#8a443b')
call([(694,379),(739,254),(796,254)],807,232,'Superficial flexor insertion',nerve)
call([(957,387),(1037,444),(1091,444)],1104,423,'Deep flexor insertion',blue)
t(747,147,'Middle phalanx',34,True);t(1051,148,'Distal phalanx',34,True)
save('flexors','Cutaway, not to scale. The two tendons share the sheath before they separate.')
