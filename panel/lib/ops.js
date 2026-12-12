// Admin-only ops: Cloudflare daily usage, content backup, lesson change requests (queued, never executed here).
// Every route requires authOk (admin cookie verified against the bot worker by the caller). No auth -> 401, nothing else runs.
const ACC='bb4e7184eb527fd010fdcb596f4d23ff';
const REPO='mye-svg/mye-med-media';
const J=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store'}});
const LIMIT=100000;
const b64=s=>{const u=new TextEncoder().encode(s);let x='';for(const c of u)x+=String.fromCharCode(c);return btoa(x)};
const gh=(env,path,init={})=>fetch('https://api.github.com/repos/'+REPO+'/contents/'+path,{...init,headers:{authorization:'Bearer '+env.GH_MEDIA_TOKEN,'user-agent':'mye-med-ops','accept':'application/vnd.github+json','content-type':'application/json'}});
async function putFile(env,path,text,msg){
  let sha;const ex=await gh(env,path);if(ex.ok){const j=await ex.json();sha=j.sha}
  const r=await gh(env,path,{method:'PUT',body:JSON.stringify({message:msg,content:b64(text),...(sha?{sha}:{})})});
  if(!r.ok)throw new Error('github '+r.status);return true;
}
async function usage(env){
  const now=new Date();const d0=new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()));
  const q='query($a:String!,$s:Time!,$e:Time!){viewer{accounts(filter:{accountTag:$a}){pagesFunctionsInvocationsAdaptiveGroups(limit:1000,filter:{datetime_geq:$s,datetime_leq:$e}){sum{requests}dimensions{status}}}}}';
  let err='';
  for(const t of [env.CF_LOGS_TOKEN,env.CF_PAGES_TOKEN]){
    if(!t)continue;
    try{
      const r=await fetch('https://api.cloudflare.com/client/v4/graphql',{method:'POST',headers:{authorization:'Bearer '+t,'content-type':'application/json'},body:JSON.stringify({query:q,variables:{a:ACC,s:d0.toISOString(),e:now.toISOString()}})});
      const j=await r.json();
      if(j.errors&&j.errors.length){err=String(j.errors[0].message||'graphql');continue}
      const rows=(((j.data||{}).viewer||{}).accounts||[{}])[0].pagesFunctionsInvocationsAdaptiveGroups||[];
      const by={};let total=0;for(const x of rows){const n=(x.sum&&x.sum.requests)||0;by[x.dimensions.status]=(by[x.dimensions.status]||0)+n;total+=n}
      const reset=new Date(d0.getTime()+864e5);
      return {ok:true,total,limit:LIMIT,pct:Math.round(total/LIMIT*1000)/10,by,since:d0.toISOString(),reset_utc:reset.toISOString(),reset_cairo:'02:00 ص'};
    }catch(e){err=String(e.message||e)}
  }
  return {ok:false,error:err||'no analytics token (needs Account Analytics: Read)'};
}
export async function ops(c,p,authOk){
  if(!authOk)return J({ok:false},401);
  const env=c.env,m=c.request.method;
  try{
    if(p==='ops/usage'&&m==='GET'){const u=await usage(env);return J(u,u.ok?200:502)}
    if(!env.GH_MEDIA_TOKEN)return J({ok:false,error:'no storage token'},503);
    const og=c.request.headers.get('origin'),self=new URL(c.request.url).origin;
    if(m==='POST'&&og&&og!==self)return J({ok:false,error:'origin'},403);
    if(p==='ops/backup'&&m==='POST'){
      const files=['content-index.json','version.json','whatsnew.json','data/prophets.json'];const snap={at:new Date().toISOString(),files:{}};
      for(const f of files){const r=await fetch('https://mye-med.pages.dev/'+f,{headers:{origin:'https://localhost'}});snap.files[f]=r.ok?await r.text():{error:r.status}}
      const id=snap.at.replace(/[:.]/g,'-');
      await putFile(env,'config/backups/'+id+'.json',JSON.stringify(snap),'backup '+id);
      return J({ok:true,id,bytes:JSON.stringify(snap).length});
    }
    if(p==='ops/backups'&&m==='GET'){
      const r=await gh(env,'config/backups');if(r.status===404)return J({ok:true,items:[]});
      const j=await r.json();return J({ok:true,items:j.map(x=>({name:x.name,size:x.size})).sort((a,b)=>a.name<b.name?1:-1).slice(0,30)});
    }
    if(p==='ops/lesson-request'&&m==='POST'){
      let b={};try{b=await c.request.json()}catch(e){return J({ok:false,error:'json'},400)}
      const kind=String(b.kind||''),phase=String(b.phase||'preview');
      if(!['add','delete'].includes(kind)||!['preview','execute'].includes(phase))return J({ok:false,error:'bad request'},400);
      const part=String(b.part||'').replace(/[^A-Za-z0-9._-]/g,'').slice(0,80),lesson=String(b.lesson||'').replace(/[^A-Za-z0-9._ -]/g,'').slice(0,80);
      if(!part)return J({ok:false,error:'part required'},400);
      if(kind==='delete'&&!lesson)return J({ok:false,error:'lesson required'},400);
      const id=Date.now().toString(36)+'-'+crypto.randomUUID().slice(0,6);
      const rec={id,kind,phase,part,lesson,note:String(b.note||'').slice(0,200),status:'pending',needs_backup:true,ts:new Date().toISOString()};
      await putFile(env,'config/ops/requests/'+id+'.json',JSON.stringify(rec),'lesson request '+id);
      return J({ok:true,id,note:'queued only; nothing is changed until the operator runs it after a backup and preview'});
    }
    if(p==='ops/lesson-requests'&&m==='GET'){
      const r=await gh(env,'config/ops/requests');if(r.status===404)return J({ok:true,items:[]});
      const j=await r.json();return J({ok:true,items:j.map(x=>x.name).sort().reverse().slice(0,30)});
    }
    return J({ok:false,error:'unknown'},404);
  }catch(e){return J({ok:false,error:String(e.message||e)},500)}
}
