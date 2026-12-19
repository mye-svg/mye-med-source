const REPO="mye-svg/mye-med";
const cache=new Map();
async function findAsset(match,tok){
  const want=typeof match==="string"?(x=>x.name===match):(x=>match.test(x.name));
  for(let page=1;page<=10;page++){
    const r=await fetch("https://api.github.com/repos/"+REPO+"/releases?per_page=100&page="+page,{headers:{authorization:"Bearer "+tok,accept:"application/vnd.github+json","user-agent":"mye-med"}});
    if(!r.ok) return null;
    const list=await r.json();
    if(!list.length) return null;
    for(const rel of list){ const a=(rel.assets||[]).find(want); if(a) return a; }
    if(list.length<100) return null;
  }
  return null;
}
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
  const id=await findAsset(name,tok);
  cache.set(k,{at:Date.now(),v:id}); return id;
}
async function latestApk(tok){
  const k="latestApk", c=cache.get(k);
  if(c&&Date.now()-c.at<300000) return c.v;
  const a=await findAsset(/^.*\.apk$/i,tok);
  const v=a?{id:a.id,name:a.name}:null;
  cache.set(k,{at:Date.now(),v}); return v;
}
export async function onRequest({request,env}){
  const u=new URL(request.url);
  let f=u.searchParams.get("f")||"";
  if(!f){ const p=u.pathname.replace(/^\/apk\/?/,""); if(p) f=decodeURIComponent(p.split("/").pop()); }
  /* 18 Dec 2026: a bare /apk or /apk/ answered 400 "bad", because an empty file name failed the
     name check below. The bare path now means "the current build", the same rule /exe follows:
     version.json's apk field is the one answer, and the newest release asset is the fallback. */
  const bare = !f;
  if(bare) f="mye-med-android.apk";
  if(!/^[A-Za-z0-9._-]+$/.test(f)) return new Response("not found",{status:404});
  const alias=f==="mye-med-android.apk";
  let pointed=null;
  if(bare){
    try{
      const vr=await env.ASSETS.fetch(new URL('/version.json',u.origin).toString());
      if(vr.ok){ const vj=await vr.json(); const cur=String((vj&&vj.apk)||"").split("/").pop();
        if(cur && /^[A-Za-z0-9._-]+$/.test(cur)) pointed=cur; }
    }catch(e){}
  }
  const rng=request.headers.get("range");
  const toks=[env&&env.GH_MEDIA_TOKEN,env&&env.GH_MED_TOKEN].filter(Boolean);
  let up=null;
  const diag=[];
  diag.push("toks:"+toks.length);
  for(let ti=0;ti<toks.length;ti++){
    const tk=toks[ti];
    const vm=/(\d+\.\d+\.\d+)/.exec(f);
    let id=null;
    if(pointed){
      const vm2=/(\d+\.\d+\.\d+)/.exec(pointed);
      if(vm2){ for(const tag of ["android-v"+vm2[1],"v"+vm2[1]]){ const m=await relByTag(tag,tk); if(m){ id=m.get(pointed)||null; if(id) break } } }
      if(!id) id=await latestWith(pointed,tk);
    }
    if(!id && alias){ const a=await latestApk(tk); if(a) id=a.id; }
    else {
      if(vm){
        // the android workflow publishes on its own tag (android-v<ver>), the windows build on v<ver>;
        // look in both, android first, so a versioned apk filename always resolves
        for(const tag of ["android-v"+vm[1],"v"+vm[1]]){
          const m=await relByTag(tag,tk);
          if(m){ id=m.get(f)||null; if(id) break }
        }
      }
      if(!id) id=await latestWith(f,tk);
      if(!id&&/\.apk$/i.test(f)){
        const tf=f.replace(/\.apk$/i,"-test.apk");
        if(vm){ const m=await relByTag("v"+vm[1],tk); if(m) id=m.get(tf)||null; }
        if(!id) id=await latestWith(tf,tk);
      }
    }
    if(!id){ diag.push("t"+(ti+1)+":no-asset"); continue; }
    const h=new Headers({authorization:"Bearer "+tk,accept:"application/octet-stream","user-agent":"mye-med"});
    if(rng) h.set("range",rng);
    const first=await fetch("https://api.github.com/repos/"+REPO+"/releases/assets/"+id,{headers:h,redirect:"manual"});
    const loc=first.headers.get("location");
    if(!loc){ if([401,403,404].includes(first.status)){ diag.push("t"+(ti+1)+":asset"+first.status); continue; } up=first; }
    else { const h2=new Headers(); if(rng) h2.set("range",rng); up=await fetch(loc,{headers:h2,redirect:"follow"}); }
    break;
  }
  if(!up||[401,404].includes(up.status)){
    // the repository is private, so a public github.com redirect cannot serve these bytes;
    // instead the failure names itself so a route-wide break never looks like a missing file
    /* 18 Dec 2026: the x-apk-diag header shipped internal detail to every caller. The same
       line is logged, where a deploy or a tail can read it, and the caller sees only "not found". */
    console.error("apk: no asset for " + f + " (" + (diag.join(",")||"none") + ")");
    const o=new Headers();
    o.set("cache-control","no-store");
    return new Response("Not found",{status:404,headers:o});
  }
  const o=new Headers();
  for(const k of ["content-length","content-range","etag","last-modified"]){const v=up.headers.get(k);if(v)o.set(k,v)}
  o.set("content-type","application/vnd.android.package-archive");
  /* a bare /apk saves under the name of the build it actually served, so two downloads can be told apart */
  o.set("content-disposition",'attachment; filename="'+(bare&&pointed?pointed:f)+'"');
  o.set("accept-ranges","bytes");
  o.set("cache-control","public, max-age=3600");
  o.set("x-robots-tag","noindex, noarchive");
  if(diag.length) console.error("apk: served " + f + " via " + diag.join(","));
  return new Response(request.method==="HEAD"?null:up.body,{status:up.status,headers:o});
}
