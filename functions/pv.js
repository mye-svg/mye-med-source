export async function onRequest({request}){
  const u=new URL(request.url);const f=u.searchParams.get("f")||"";
  if(!/^[A-Za-z0-9][A-Za-z0-9._-]*\.mp4$/i.test(f)||f.includes(".."))return new Response("bad",{status:400});
  const h=new Headers();const r=request.headers.get("range");if(r)h.set("range",r);
  const up=await fetch("https://github.com/mye-svg/mye-med/releases/download/prophets-v1/"+f,{headers:h,redirect:"follow"});
  const o=new Headers();
  for(const k of ["content-range","etag","last-modified"]){const v=up.headers.get(k);if(v)o.set(k,v)}
  o.set("content-type","video/mp4");o.set("x-content-type-options","nosniff");o.set("accept-ranges","bytes");o.set("cache-control","public, max-age=86400");
  if(up.status===404)return new Response(request.method==="HEAD"?null:"Not found",{status:404,headers:o});
  const cl=up.headers.get("content-length");if(cl)o.set("content-length",cl);
  return new Response(request.method==="HEAD"?null:up.body,{status:up.status,headers:o});
}
