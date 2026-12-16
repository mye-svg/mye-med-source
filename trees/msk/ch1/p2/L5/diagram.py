from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
p=Path(__file__).parent/'figs';p.mkdir(exist_ok=True)
im=Image.new('RGB',(1500,550),'white');d=ImageDraw.Draw(im)
def t(x,y,s,n=36,b=False,c='#1e4048'):
 f=ImageFont.truetype('/usr/share/fonts/truetype/liberation2/LiberationSans-'+('Bold' if b else 'Regular')+'.ttf',n);d.text((x,y),s,font=f,fill=c)
t(31,16,'Elbow collaterals: match routes above and below',45,True)
for x,side,ii,jj,c in [(30,'Lateral','Radial collateral','Radial recurrent','#326774'),(778,'Posteromedial','Superior ulnar collateral','Posterior ulnar recurrent','#8a5a32')]:
 t(x,95,side,38,True,c)
 d.rounded_rectangle((x,154,x+685,255),radius=15,fill='#eaf2ec',outline=c,width=3);t(x+21,170,ii,36,True,c);t(x+21,212,'Descending from above',33)
 d.line((x+337,256,x+337,328),fill=c,width=5);d.ellipse((x+330,285,x+344,299),fill=c)
 d.rounded_rectangle((x,329,x+685,429),radius=15,fill='#eaf2ec',outline=c,width=3);t(x+21,344,jj,36,True,c);t(x+21,387,'Recurrent from below',33)
t(31,484,'Lines mark connections, not flow direction, rate or adequacy.',34)
im.save(p/'collateral.png')
