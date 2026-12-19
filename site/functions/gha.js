const TAGS=new Set(["stories-v1","sakina-v1","lesson-videos-drama-v1","tajweed-v1","horror-v1","prophets-v1","lesson-videos-shebl-v1"]);
/* 19 Dec 2026: which tags are PAID content. Empty, and that is a finding rather than a default:
   /data/paid-parts.json lists 23 entries and every one of them is a part id (msk, pgnutrition) -
   no video tag is a paid part, so the 18 Dec Bearer requirement was put on a route that carries
   nothing to protect, and it closed seven free tags including Sakina, which returned 206 to an
   anonymous caller the day before. A tag that is later sold goes in this set and gets the gate
   back; the Bearer and ?token= paths stay in place for it, unchanged. */
const PAID_TAGS=new Set([]);
const PAY_ME="https://medmaster-bot.mye-med.workers.dev/pay/me";
/* 18 Dec 2026: media on this route was served to anyone who knew a tag and a file name.
   The caller must now present a Bearer token that the bot's /pay/me accepts as active.
   Taken from the third-party patch set reviewed on that date; the tag allowlist and the
   rest of this file are unchanged from HEAD. */
function bearer(req){
  const h=(req.headers.get("authorization")||"").trim();
  const m=/^Bearer\s+(\S.*)$/i.exec(h);
  return m?m[1].trim():"";
}
async function isAuthed(req){
  const tok=bearer(req);
  if(!tok) return false;
  try{
    const r=await fetch(PAY_ME,{headers:{authorization:"Bearer "+tok,accept:"application/json","user-agent":"mye-media-gate"}});
    if(!r.ok) return false;
    const j=await r.json();
    return !!(j&&j.ok&&j.active===true);
  }catch(e){return false;}
}
const REPO="mye-svg/mye-med";
const cache=new Map();
let preferred=null;
async function assetMap(tag,tok,idx){
  const key=tag+"#"+idx;
  const c=cache.get(key);
  if(c&&Date.now()-c.at<300000) return c.map;
  const r=await fetch("https://api.github.com/repos/"+REPO+"/releases/tags/"+tag,{headers:{authorization:"Bearer "+tok,accept:"application/vnd.github+json","user-agent":"mye-med"}});
  if(!r.ok) return null;
  const j=await r.json();
  /* The release object carries only the first page of assets, and this release has 300+.
     A name that fell outside that page resolved to a 404 even though the asset existed, so the
     map is built by walking every page until the list ends. */
  const m=new Map();
  for(let page=1;page<=20;page++){
    const pr=await fetch("https://api.github.com/repos/"+REPO+"/releases/"+j.id+"/assets?per_page=100&page="+page,
      {headers:{authorization:"Bearer "+tok,accept:"application/vnd.github+json","user-agent":"mye-med"}});
    if(!pr.ok) break;
    const list=await pr.json();
    if(!Array.isArray(list)||!list.length) break;
    for(const a of list) m.set(a.name,a.id);
    if(list.length<100) break;
  }
  cache.set(key,{at:Date.now(),map:m});
  return m;
}
export async function onRequest({request,env}){
  const u=new URL(request.url);
  const t=u.searchParams.get("t")||"";
  const f=u.searchParams.get("f")||"";
  if(!TAGS.has(t)) return new Response(JSON.stringify({error:"signin"}),{status:401,headers:{"content-type":"application/json","cache-control":"no-store","www-authenticate":"Bearer","x-content-type-options":"nosniff"}});
  /* An unknown tag and an unpaid tag are different answers and used to be the same 401. */
  if(PAID_TAGS.has(t)&&!(await isAuthed(request))) return new Response(JSON.stringify({error:"signin"}),{status:401,headers:{"content-type":"application/json","cache-control":"no-store","www-authenticate":"Bearer","x-content-type-options":"nosniff"}});
  if(!/^[A-Za-z0-9._-]+$/.test(f)||f.includes("..")) return new Response("bad",{status:400});
  const rng=request.headers.get("range");
  const toks=[env&&env.GH_MEDIA_TOKEN,env&&env.GH_MED_TOKEN].filter(Boolean);
  let order=toks.map((_,i)=>i);
  if(preferred!==null&&preferred<order.length) order=[preferred].concat(order.filter(i=>i!==preferred));
  let up=null;
  for(const i of order){
    const tk=toks[i];
    const m=await assetMap(t,tk,i);
    if(!m) continue;
    const id=m.get(f);
    if(!id) continue;
    const h=new Headers({authorization:"Bearer "+tk,accept:"application/octet-stream","user-agent":"mye-med"});
    if(rng) h.set("range",rng);
    const first=await fetch("https://api.github.com/repos/"+REPO+"/releases/assets/"+id,{headers:h,redirect:"manual"});
    const loc=first.headers.get("location");
    if(!loc){ if(first.status===404||first.status===401||first.status===403) continue; up=first; }
    else{
      const h2=new Headers(); if(rng) h2.set("range",rng);
      up=await fetch(loc,{headers:h2,redirect:"follow"});
    }
    preferred=i;
    break;
  }
  if(!up||up.status===404||up.status===401) return new Response("Not found",{status:404});
  const o=new Headers();
  for(const k of ["content-length","content-range","etag","last-modified"]){const v=up.headers.get(k);if(v)o.set(k,v)}
  const CT={mp4:"video/mp4",m4v:"video/mp4",webm:"video/webm",mov:"video/quicktime",jpg:"image/jpeg",jpeg:"image/jpeg",png:"image/png",webp:"image/webp",gif:"image/gif",mp3:"audio/mpeg",m4a:"audio/mp4",wav:"audio/wav",ogg:"audio/ogg",pdf:"application/pdf",vtt:"text/vtt",srt:"text/plain",json:"application/json",txt:"text/plain"};
  const ext=(f.split(".").pop()||"").toLowerCase();
  o.set("content-type",CT[ext]||up.headers.get("content-type")||"application/octet-stream");
  o.set("accept-ranges","bytes");
  o.set("cache-control","private, max-age=86400");
  o.set("x-robots-tag","noindex, noarchive");
  return new Response(request.method==="HEAD"?null:up.body,{status:up.status,headers:o});
}
