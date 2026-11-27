import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import os,json,re,zipfile,struct,glob
P=f'{W}/recon/prev883';O=f'{W}/apk883'
s=open(P+'/index.html',encoding='utf-8').read()
def rep(a,b,cnt=1):
    global s
    c=s.count(a);assert c==cnt,(a[:70],c);s=s.replace(a,b)
rep('const PACKBASE="packs/";','const PACKBASE=(location.protocol==="file:"?"https://mye-med.pages.dev/packs/":"packs/");')
# chunk loader -> inline
old='function __loadChunk(u){return __CHP[u]||(__CHP[u]=new Promise((res,rej)=>{const s=document.createElement("script");s.src=u;s.onload=res;s.onerror=()=>rej(new Error("chunk load failed: "+u));document.head.appendChild(s)}))}'
new='function __loadChunk(u){return __CHP[u]||(__CHP[u]=new Promise((res,rej)=>{const src=document.querySelector(\'script[data-ck="\'+u+\'"]\');if(!src)return rej(new Error("chunk missing: "+u));const s=document.createElement("script");s.textContent=src.textContent;document.head.appendChild(s);res()}))}'
rep(old,new)
# fetch shim (file: only)
INL={}
for f in ['dis/dis-1.json','ospe/anat-1.json','ospe/anat-2.json','ospe/hist-1.json','data/cases.json','data/ospeimg.json','packs/specialties.json','packs/specialties_global.json']:
    INL[f]=open(P+'/'+f,encoding='utf-8').read()
shim='<script>if(location.protocol==="file:"){(function(){const _f=window.fetch.bind(window);const INL='+json.dumps(INL,ensure_ascii=False).replace('</','<\\/')+';window.fetch=function(u,o){const k=typeof u==="string"?u:(u&&u.url);if(typeof k==="string"){const b=k.split("?")[0];if(INL[b]!==undefined){const fb=()=>new Response(INL[b],{status:200,headers:{"Content-Type":"application/json"}});const ac=new AbortController();const tm=setTimeout(()=>ac.abort(),4000);return _f("https://mye-med.pages.dev/"+b+"?v="+Date.now(),{signal:ac.signal,cache:"no-store"}).then(r=>{clearTimeout(tm);if(!r.ok)return fb();return r.clone().json().then(()=>r,()=>fb())}).catch(()=>fb())}if(/^(dis|rad|ospe|data|packs)\\//.test(k))return _f("https://mye-med.pages.dev/"+k,o)}return _f(u,o)}})()}</script>'
i=s.index('<script');s=s[:i]+shim+s[i:]
# labels
n=s.count('8.8.0');s=s.replace('8.8.0','8.8.0');print('label 8.6.8 ->8.7.0',n)
# chunk texts at end
parts=[]
for f in sorted(glob.glob(P+'/data/*.js')):
    t=open(f,encoding='utf-8').read();assert '</script' not in t.lower()
    parts.append('<script type="text/plain" data-ck="data/%s">%s</script>'%(os.path.basename(f),t))
j=s.rindex('</body>');s=s[:j]+''.join(parts)+s[j:]
open(O+'/index-android8.html','w',encoding='utf-8').write(s);print(len(s))
