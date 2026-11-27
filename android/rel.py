import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import os
import json,urllib.request
tok=open(os.environ['GH_TOKEN_FILE']).read().strip()
def req(url,method='GET',data=None,ct='application/json'):
    r=urllib.request.Request(url,method=method,data=data,headers={'Authorization':'Bearer '+tok,'Accept':'application/vnd.github+json','Content-Type':ct,'User-Agent':'mye'})
    return json.load(urllib.request.urlopen(r,timeout=900))
body={"tag_name":"v8.8.3-beta","name":"MYE MED v8.8.3 BETA (test first)","body":"Beta for device testing: real GPS for prayer times, prayer reminders, update notification. Not yet device-tested. Educational lecture-review drafts, not clinically verified.","draft":False,"prerelease":True,"make_latest":"false"}
r=req('https://api.github.com/repos/mye-svg/mye-med/releases','POST',json.dumps(body).encode())
print(r['id'],r['html_url'])
up=r['upload_url'].split('{')[0]
a=req(up+'?name=mye-med-android-8.8.3-beta.apk','POST',open(f'{W}/apk883/mye-med-android-8.8.3.apk','rb').read(),'application/octet-stream')
print(a['size'],a['state'],a['browser_download_url'])
