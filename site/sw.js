const C='mye-med-f736677552';
// 18 Dec 2026 (register CL-offline): the /js/ branch cached a response only when content-length was
// above 0. The live app.js is served with content-encoding: br and NO content-length header, so every
// script failed that gate and the cache held zero /js/ keys while the page loaded 33 of them - offline
// reload gave the shell and none of the application. Size the clone instead of trusting a header the
// edge does not always send.
async function putC(c,req,r){
  try{
    const L=+r.headers.get('content-length')||0;
    if(L>=31457280) return false;
    const b=await r.clone().blob();
    if(!b.size||b.size>=31457280) return false;
    await c.put(req,new Response(b,{status:r.status,statusText:r.statusText,headers:r.headers}));
    return true;
  }catch(e){return false}
}

self.addEventListener('install',e=>{e.waitUntil((async()=>{try{const c=await caches.open(C);await c.addAll(['/vendor/pdf-lib.min.js','/adhkar/data.js','/adhkar/ui.js','/atlas/','/atlas/atlas-viewer.js','/atlas/data/manifest.json','/atlas/data/content.json'])}catch(_){}})().then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil((async()=>{const ks=await caches.keys();/* Clean the app's own old caches only. Deleting every cache that is not the current app
   cache also deleted the student's saved hadith library (mm-hadith-lib) and their saved PDFs
   (mye-med-pdf) on every deploy, while the UI still claimed they were saved offline. */
await Promise.all(ks.filter(k=>k!==C&&k.indexOf('mye-med-')===0).map(k=>caches.delete(k)));/* 18 Dec 2026: a profile can also hold a zero-entry cache literally named 'undefined' - a leftover
   from an older worker that passed no name to caches.open. It belongs to nobody, so sweep it too. */
await Promise.all(ks.filter(k=>k==='undefined'||k==='').map(k=>caches.delete(k)));await self.clients.claim();try{const cs=await self.clients.matchAll({type:'window',includeUncontrolled:true});cs.forEach(function(x){try{x.postMessage({mmUpdate:1})}catch(_){}})}catch(_){}})())});
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(u.origin!==location.origin)return;
 if(e.request.method!=='GET')return;
 // v16: app shell (index) and static assets are stale-while-revalidate, so the app opens instantly
 // and fully offline (Windows shell, PWA). Revalidation uses ETag (304 = almost no bytes).
 const isShell=(u.pathname==='/'||u.pathname==='/index.html')&&(e.request.mode==='navigate'||e.request.destination==='document');
 const isStatic=/\.(js|css|png|jpe?g|webp|svg|ico|woff2?|ttf|glb|gltf)$/i.test(u.pathname)&&!/^\/(lv|api|functions|tools|ctl)/.test(u.pathname)&&u.pathname!=='/sw.js';
 const isMan=/^\/(drama|atlas|atlas3d|ij|dis)\/.*\.json$/.test(u.pathname);
 const isData=/(^\/content-index\.json$)|(^\/(practical|data|packs)\/.*\.json$)/.test(u.pathname);
 if(/^\/js\//.test(u.pathname)){
  e.respondWith((async()=>{const c=await caches.open(C);
   try{const r=await fetch(e.request,{cache:'no-store'});
    if(r&&r.ok&&!r.redirected){await putC(c,e.request,r);return r}
    const m=await c.match(e.request);return (m&&m.ok&&m.type!=='opaque')?m:r}catch(err){
    const m=await c.match(e.request);return (m&&m.ok&&m.type!=='opaque')?m:Response.error()}})());
  return;
 }
 if(isData){
  // data files (practical/data.json, content-index, packs json): always network-first with no-store,
  // so a visitor sees the numbers from the newest deploy on the first load after it. Cache is offline fallback only.
  e.respondWith((async()=>{const c=await caches.open(C);
   try{const r=await fetch(e.request,{cache:'no-store'});if(r&&r.ok&&!r.redirected){const L=+r.headers.get('content-length')||0;if(L<30*1048576)c.put(e.request,r.clone())}return r}
   catch(err){const m=await c.match(e.request);return m||Response.error()}})());
  return;
 }
 if(isMan){
  // v448: data manifests (drama/atlas/...) change daily -> always network-first, cache only as offline fallback.
  e.respondWith((async()=>{const c=await caches.open(C);
   try{const r=await fetch(e.request,{cache:'no-store'});if(r&&r.ok&&!r.redirected){const L=+r.headers.get('content-length')||0;if(L<30*1048576)c.put(e.request,r.clone())}return r}
   catch(err){const m=await c.match(e.request);return m||Response.error()}})());
  return;
 }
 if(isShell){
  e.respondWith((async()=>{const c=await caches.open(C);
   try{const r=await fetch('/',{cache:'no-store'});if(r&&r.ok&&!r.redirected){const L=+r.headers.get('content-length')||0;if(L<30*1048576)await c.put(new Request('/index.html'),r.clone())}return r}
   catch(err){const hit=await c.match(new Request('/index.html'));return hit||Response.error()}})());
  return;
 }
 if(isStatic){
  e.respondWith((async()=>{const c=await caches.open(C);const key=isShell?new Request('/index.html'):e.request;
   const hit=await c.match(key);
   const upd=fetch(isShell?'/':e.request,{cache:'no-cache'}).then(async r=>{if(r&&r.ok&&!r.redirected){const L=+r.headers.get('content-length')||0;if(L<30*1048576){const old=hit&&hit.headers.get('etag');await c.put(key,r.clone());if(isShell&&old&&old!==r.headers.get('etag')){const cs=await self.clients.matchAll();cs.forEach(x=>x.postMessage({mmUpdate:1}))}}}return r}).catch(()=>null);
   if(hit&&hit.ok&&hit.type!=='opaque'&&!hit.redirected){e.waitUntil(upd);return hit}
   const r=await upd;return (r&&r.ok&&!r.redirected)?r:fetch(e.request)})());
  return;
 }
 // network-first for everything same-origin: fresh index/packs/chunks after each deploy,
 // cached copy only as an offline fallback. Offline pack reading does not go through fetch.
 e.respondWith((async()=>{const c=await caches.open(C);
  try{const gp=/^\/(packs|ospe|data)\//.test(u.pathname);const r=await fetch(e.request,gp?{}:{cache:'no-store'});if(r.ok){const L=+r.headers.get('content-length')||0;if(L<2097152/*MAXCACHE 2MB*/&&!gp)c.put(e.request,r.clone());else if(L<2097152)c.put(e.request,r.clone())}return r}
  catch(err){const m=await c.match(e.request);return m||Response.error()}})());
});
self.addEventListener('push',e=>{
 let d={};try{d=e.data.json()}catch(_){try{d={body:e.data.text()}}catch(_){}}
 e.waitUntil(self.registration.showNotification(d.title||'MYE_N',{body:d.body||'',icon:'/icon-192.png',badge:'/icon-192.png',dir:'rtl',lang:'ar',data:{u:(d.u||'/')}}))
});
self.addEventListener('notificationclick',e=>{
 e.notification.close();
 e.waitUntil(clients.openWindow((e.notification.data&&e.notification.data.u)||'/'))
});

self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil((async()=>{const cs=await self.clients.matchAll({type:'window',includeUncontrolled:true});if(cs.length){try{await cs[0].focus();return}catch(_){}}try{await self.clients.openWindow((e.notification.data&&e.notification.data.u)||'/')}catch(_){}})())});
