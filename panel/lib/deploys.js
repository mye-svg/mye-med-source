// Deployment list + rollback for the two Pages projects. Token = env.CF_PAGES_TOKEN (Pages edit only).
const ACC='bb4e7184eb527fd010fdcb596f4d23ff';
const PROJ={site:'mye-med',panel:'mye-ctl-02372ecdc6cf'};
const J=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'content-type':'application/json','cache-control':'no-store'}});
const cf=(env,path,init={})=>fetch('https://api.cloudflare.com/client/v4/accounts/'+ACC+'/pages/projects/'+path,{...init,headers:{authorization:'Bearer '+env.CF_PAGES_TOKEN,'content-type':'application/json'}});
export async function deploys(c,p,authOk){
  if(!authOk)return J({ok:false},401);
  const env=c.env;if(!env.CF_PAGES_TOKEN)return J({ok:false,error:'CF_PAGES_TOKEN not set'},503);
  const u=new URL(c.request.url);
  try{
    if(p==='deploy/list'){
      const pr=PROJ[u.searchParams.get('project')];if(!pr)return J({ok:false,error:'project'},400);
      const r=await cf(env,pr+'/deployments?per_page=25');const j=await r.json();
      if(!j.success)return J({ok:false,error:(j.errors&&j.errors[0]&&j.errors[0].message)||('HTTP '+r.status)},502);
      const prod=j.result.find(x=>x.environment==='production');
      return J({ok:true,items:j.result.map(x=>({id:x.id,short:x.id.slice(0,8),env:x.environment,at:x.created_on,branch:(x.deployment_trigger&&x.deployment_trigger.metadata&&x.deployment_trigger.metadata.branch)||'',ok:!!(x.latest_stage&&x.latest_stage.status==='success'),url:x.url,current:!!(prod&&prod.id===x.id&&x.environment==='production')}))});
    }
    if(p==='deploy/rollback'&&c.request.method==='POST'){
      const b=await c.request.json();const pr=PROJ[b.project];if(!pr||!/^[0-9a-f-]{36}$/.test(b.id||''))return J({ok:false,error:'bad request'},400);
      const g=await (await cf(env,pr+'/deployments/'+b.id)).json();
      if(!g.success||g.result.environment!=='production')return J({ok:false,error:'only production deployments can be rolled back to'},400);
      const r=await cf(env,pr+'/deployments/'+b.id+'/rollback',{method:'POST'});const j=await r.json();
      if(!j.success)return J({ok:false,error:(j.errors&&j.errors[0]&&j.errors[0].message)||('HTTP '+r.status)},502);
      return J({ok:true,id:j.result.id,short:j.result.id.slice(0,8)});
    }
    return J({ok:false,error:'unknown'},404);
  }catch(e){return J({ok:false,error:String(e.message||e)},500)}
}
