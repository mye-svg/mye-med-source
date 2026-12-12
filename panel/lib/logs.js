const ACC='bb4e7184eb527fd010fdcb596f4d23ff';
const J=(o,s)=>new Response(JSON.stringify(o),{status:s||200,headers:{'content-type':'application/json','cache-control':'no-store'}});
export async function logs(c,p,authOk){
  if(!authOk)return J({ok:false,error:'unauthorized'},401);
  const tok=c.env.CF_LOGS_TOKEN;
  if(!tok)return J({ok:false,error:'مفتاح اللوجات مش متخزن في اللوحة'});
  let b={};try{b=await c.request.json()}catch(e){}
  const mins=Math.min(1440,Math.max(5,+b.minutes||60)),limit=Math.min(100,Math.max(1,+b.limit||30));
  const now=Date.now();
  const filters=[{key:'$metadata.service',operation:'eq',type:'string',value:'medmaster-bot'}];
  if(b.level&&['error','warn','info','log'].includes(b.level))filters.push({key:'$metadata.level',operation:'eq',type:'string',value:b.level});
  const q=String(b.q||'').trim().slice(0,100);
  if(q)filters.push({key:'$metadata.message',operation:'includes',type:'string',value:q});
  const body={queryId:'mye-panel',timeframe:{from:now-mins*60000,to:now},view:'events',limit:limit,parameters:{filters:filters,calculations:[],orderBy:{value:'timestamp',order:'desc'}}};
  let r,j;
  try{r=await fetch('https://api.cloudflare.com/client/v4/accounts/'+ACC+'/workers/observability/telemetry/query',{method:'POST',headers:{authorization:'Bearer '+tok,'content-type':'application/json'},body:JSON.stringify(body)});j=await r.json()}catch(e){return J({ok:false,error:'تعذّر الاتصال بـ Cloudflare'})}
  if(!r.ok||!j.success)return J({ok:false,error:'Cloudflare: '+((j.errors&&j.errors[0]&&j.errors[0].message)||('HTTP '+r.status))});
  const ev=((j.result||{}).events||{}).events||[];
  const rows=ev.map(e=>{const m=e['$metadata']||{};let src=e.source;let msg=m.message||'';if(src&&typeof src==='object'){msg=src.message||msg}else if(typeof src==='string'&&src)msg=msg||src;
    return {t:e.timestamp,level:m.level||'',origin:m.origin||'',trigger:m.trigger||'',msg:String(msg).slice(0,400),req:(m.requestId||'').slice(0,8)}});
  return J({ok:true,count:rows.length,minutes:mins,rows:rows});
}
