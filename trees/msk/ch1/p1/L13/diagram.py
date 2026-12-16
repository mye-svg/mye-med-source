from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
im=Image.new('RGB',(1500,680),'white'); d=ImageDraw.Draw(im); root='/usr/share/fonts/truetype/liberation2/LiberationSans-'; ink='#183e43'
def t(x,y,s,b=False,n=36,c=ink):d.text((x,y),s,font=ImageFont.truetype(root+('Bold' if b else 'Regular')+'.ttf',n),fill=c)
def line(ps,c=ink,w=5):d.line(ps,fill=c,width=w,joint='curve')
t(43,8,'Superior infant skull: midline fontanelles',True,48)
fl='#badfd5'; pa='#e3eaca'; oc='#e7d8bb'; black='#385d61'; gap='#ddbc70'
# top-down outline, anterior to posterior
d.polygon([(550,100),(420,125),(361,174),(327,252),(318,359),(330,470),(375,557),(454,610),(550,634),(646,610),(725,557),(770,470),(782,359),(773,252),(739,174),(680,125)],fill=pa,outline=black,width=7)
d.polygon([(550,100),(420,125),(361,174),(327,252),(318,308),(404,295),(481,276),(550,245),(619,276),(696,295),(782,308),(773,252),(739,174),(680,125)],fill=fl)
d.polygon([(330,470),(405,487),(478,511),(550,527),(622,511),(695,487),(770,470),(725,557),(646,610),(550,634),(454,610),(375,557)],fill=oc)
line([(550,100),(550,206)],black,6);line([(550,282),(550,497)],black,6)
line([(318,308),(404,295),(481,276),(510,245)],black,6);line([(590,245),(619,276),(696,295),(782,308)],black,6)
line([(330,470),(405,487),(482,510),(523,522)],black,6);line([(577,522),(618,510),(695,487),(770,470)],black,6)
d.polygon([(550,203),(592,245),(550,286),(508,245)],fill=gap,outline='#81581f',width=5)
d.polygon([(550,494),(584,530),(516,530)],fill=gap,outline='#81581f',width=5)
for pos,label,leader,color in [((92,131),'Metopic suture',[(335,154),(438,154),(550,166)],black),((31,244),'Coronal sutures',[(304,266),(338,266),(404,295)],black),((15,520),'Lambdoid suture',[(309,541),(328,541),(405,487)],black),((932,214),'Anterior fontanelle',[(592,245),(725,236),(913,236)],'#85571c'),((930,346),'Sagittal suture',[(550,372),(750,367),(912,367)],black),((931,495),'Posterior fontanelle',[(576,516),(760,516),(912,516)],'#85571c')]:
 line(leader,'#859096',3);t(*pos,label,True,37,c=color)
t(405,115,'Frontal',False,35);t(622,115,'Frontal',False,35);t(362,394,'Parietal',False,35);t(620,394,'Parietal',False,35);t(474,567,'Occipital',False,35)
t(932,100,'Front of head at top',False,36)
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True);im.save(p/'fontanelles.png',dpi=(220,220))
