const C='mye-med-v1';
self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil((async()=>{const ks=await caches.keys();await Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)));await self.clients.claim()})())});
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(u.origin!==location.origin)return;
 // network-first for everything same-origin: fresh index/packs/chunks after each deploy,
 // cached copy only as an offline fallback. Offline pack reading does not go through fetch.
 e.respondWith((async()=>{const c=await caches.open(C);
  try{const r=await fetch(e.request,{cache:'no-store'});if(r.ok)c.put(e.request,r.clone());return r}
  catch(err){const m=await c.match(e.request);return m||Response.error()}})());
});
self.addEventListener('push',e=>{
 let d={};try{d=e.data.json()}catch(_){try{d={body:e.data.text()}}catch(_){}}
 e.waitUntil(self.registration.showNotification(d.title||'MYE MED',{body:d.body||'',icon:'/icon-192.png',badge:'/icon-192.png',dir:'rtl',lang:'ar',data:{u:(d.u||'/')}}))
});
self.addEventListener('notificationclick',e=>{
 e.notification.close();
 e.waitUntil(clients.openWindow((e.notification.data&&e.notification.data.u)||'/'))
});
