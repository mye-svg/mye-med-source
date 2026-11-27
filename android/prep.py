import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import zipfile,struct,glob,os
src=f'{W}/apk/final869.apk';out=f'{W}/apk870/app-unsigned.apk';html=f'{W}/apk870/index-android8.html';P=f'{W}/recon/prod4'
zin=zipfile.ZipFile(src)
m=bytearray(zin.read('AndroidManifest.xml'))
i=m.find(struct.pack('<I',0x0101021b));rm=m.find(struct.pack('<HH',0x0180,8));mapstart=rm+8;idx=(i-mapstart)//4
n=0
for p in range(len(m)-20):
    if struct.unpack_from('<I',m,p+4)[0]==idx and struct.unpack_from('<H',m,p+12)[0]==8 and m[p+15]==0x10 and struct.unpack_from('<I',m,p+16)[0]==16:
        struct.pack_into("<I",m,p+16,20);n+=1
print('versionCode patched',n)
for enc in ('utf-16-le','utf-8'):
    o='8.6.9'.encode(enc);k=m.find(o);print('versionName',enc,k)
    if k>=0:m[k:k+len(o)]='8.8.2'.encode(enc)
zout=zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    if it.filename.startswith('META-INF/') and it.filename.endswith(('.SF','.RSA','.MF')):continue
    data=zin.read(it.filename)
    if it.filename=='AndroidManifest.xml':data=bytes(m)
    elif it.filename=='assets/www/index.html':data=open(html,'rb').read()
    ct=zipfile.ZIP_STORED if it.filename=='resources.arsc' or it.filename.endswith(('.png','.mp3')) else zipfile.ZIP_DEFLATED
    zout.writestr(it.filename,data,compress_type=ct)
c=0
for d in ('dis','rad','ospe'):
    for f in sorted(os.listdir(P+'/'+d)):
        if f.endswith('.webp'):zout.write(P+'/'+d+'/'+f,'assets/www/%s/%s'%(d,f),compress_type=zipfile.ZIP_STORED);c+=1
print('images',c)
zout.write(P+'/vendor/adhan.umd.min.js','assets/www/vendor/adhan.umd.min.js',compress_type=zipfile.ZIP_DEFLATED)
zout.close()
