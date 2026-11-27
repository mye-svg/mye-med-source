import json,os,sys,urllib.request
T=open(os.environ['GH_TOKEN_FILE']).read().strip()
H={'Authorization':'Bearer '+T}
API='https://api.github.com/repos/mye-svg/mye-med/releases'
def req(url,method='GET',data=None,ct=None):
    h=dict(H)
    if ct:h['Content-Type']=ct
    r=urllib.request.Request(url,data=data,method=method,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=100) as f:b=f.read();return f.status,(json.loads(b) if b else None)
    except urllib.error.HTTPError as e:return e.code,e.read()[:200]
def assets():
    out=[]
    for pg in (1,2,3):
        s,a=req(API+'/458770802/assets?per_page=100&page=%d'%pg);out+=a
    return out
swaps=[(n,p) for n,p in (x.split('=') for x in sys.argv[1:])]
cur={a['name']:a for a in assets()}
for n,a in cur.items():
    if n.startswith('new-'):print('STRAY',n,a['id'])
new={}
for name,path in swaps:
    data=open(path,'rb').read()
    if 'new-'+name in cur and cur['new-'+name]['state']=='starter':
        print('drop my incomplete upload',cur['new-'+name]['id'],req(API+'/assets/%d'%cur['new-'+name]['id'],'DELETE')[0]);del cur['new-'+name]
    if 'new-'+name in cur:
        a=cur['new-'+name];assert a['size']==len(data) and a['state']=='uploaded',a
        new[name]=a['id'];print('reuse stray',name,a['id']);continue
    s,r=req('https://uploads.github.com/repos/mye-svg/mye-med/releases/458770802/assets?name=new-'+name,'POST',data,'application/octet-stream')
    assert s==201 and r['size']==len(data),(name,s,r)
    new[name]=r['id'];print('uploaded',name,r['id'],r['size'])
for name,_ in swaps:
    old=cur[name]['id'];s,_r=req(API+'/assets/%d'%old,'DELETE');print('del',name,old,s);assert s==204
    s,r=req(API+'/assets/%d'%new[name],'PATCH',json.dumps({'name':name}).encode(),'application/json');print('rename',name,s,r['name'])
