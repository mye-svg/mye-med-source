const REPO="mye-svg/mye-med";
const cache=new Map();
async function relByTag(tag,tok){
  const k="tag:"+tag, c=cache.get(k);
  if(c&&Date.now()-c.at<300000) return c.v;
  const r=await fetch("https://api.github.com/repos/"+REPO+"/releases/tags/"+tag,{headers:{authorization:"Bearer "+tok,accept:"application/vnd.github+json","user-agent":"mye-med"}});
  if(!r.ok) return null;
  const j=await r.json(); const m=new Map((j.assets||[]).map(a=>[a.name,a.id]));
  cache.set(k,{at:Date.now(),v:m}); return m;
}
async function latestWith(name,tok){
  const k="latest:"+name, c=cache.get(k);
  if(c&&Date.now()-c.at<300000) return c.v;
  const r=await fetch("https://api.github.com/repos/"+REPO+"/releases?per_page=100",{headers:{authorization:"Bearer "+tok,accept:"application/vnd.github+json","user-agent":"mye-med"}});
  if(!r.ok) return null;
  const list=await r.json();
  for(const rel of list){ const a=(rel.assets||[]).find(x=>x.name===name); if(a){ cache.set(k,{at:Date.now(),v:a.id}); return a.id; } }
  cache.set(k,{at:Date.now(),v:null}); return null;
}
export async function onRequest({request,env}){
  const u=new URL(request.url);
  let f=u.searchParams.get("f")||"";
  if(!f){ const p=u.pathname.replace(/^\/exe\/?/,""); if(p) f=decodeURIComponent(p.split("/").pop()); }
  /* 18 Dec 2026: a bare /exe answered 400 "bad" because an empty name failed the check below.
     It now means "the current installer", resolved from version.json just like an unversioned name. */
  const bare = !f;
  if(bare) f="mye-med-windows-setup.exe";
  if(!/^[A-Za-z0-9._-]+$/.test(f)) return new Response("not found",{status:404});
  /* 17 Dec 2026: the unversioned path served whatever asset named it happened to exist on the
     newest release that carried one - /exe/mye-med-windows-setup.exe answered 200 with the
     9.0.85 build at 159,232,345 bytes while version.json pointed at 9.0.86, so a bookmark or
     an old message installed the older build. An unversioned name now follows version.json's
     exe field, the same way /dl/ follows books.json, so there is one answer to "the current
     installer" and it is the pointer. A versioned name is served exactly as asked. */
  let serve=f;
  if(!/\d+\.\d+\.\d+/.test(f)){
    try{
      const vr=await env.ASSETS.fetch(new URL('/version.json',u.origin).toString());
      if(vr.ok){ const vj=await vr.json(); const cur=String((vj&&vj.exe)||"").split("/").pop();
        if(cur && /^[A-Za-z0-9._-]+$/.test(cur)) serve=cur; }
    }catch(e){}
  }
  const rng=request.headers.get("range");
  const toks=[env&&env.GH_MEDIA_TOKEN,env&&env.GH_MED_TOKEN].filter(Boolean);
  let up=null;
  for(const tk of toks){
    const vm=/(\d+\.\d+\.\d+)/.exec(serve);
    let id=null;
    if(vm){ const m=await relByTag("v"+vm[1],tk); if(m) id=m.get(serve)||null; }
    if(!id) id=await latestWith(serve,tk);
    if(!id) continue;
    const h=new Headers({authorization:"Bearer "+tk,accept:"application/octet-stream","user-agent":"mye-med"});
    if(rng) h.set("range",rng);
    const first=await fetch("https://api.github.com/repos/"+REPO+"/releases/assets/"+id,{headers:h,redirect:"manual"});
    const loc=first.headers.get("location");
    if(!loc){ if([401,403,404].includes(first.status)) continue; up=first; }
    else { const h2=new Headers(); if(rng) h2.set("range",rng); up=await fetch(loc,{headers:h2,redirect:"follow"}); }
    break;
  }
  if(!up||[401,404].includes(up.status)) return new Response("Not found",{status:404});
  const o=new Headers();
  for(const k of ["content-length","content-range","etag","last-modified"]){const v=up.headers.get(k);if(v)o.set(k,v)}
  o.set("content-type","application/octet-stream");
  o.set("content-disposition",'attachment; filename="'+serve+'"');
  o.set("accept-ranges","bytes");
  o.set("cache-control","public, max-age=3600");
  o.set("x-robots-tag","noindex, noarchive");
  return new Response(request.method==="HEAD"?null:up.body,{status:up.status,headers:o});
}
