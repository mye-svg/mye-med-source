/* Map panel: the way in to the curriculum map from a subject page.
   Additive only - it inserts one card next to the subject heading and opens an overlay.
   Names come from the app's own subject and chapter tables, so no label is copied.
   Counts use one helper for the Arabic plural and the Arabic-Indic numerals. */
(function(){
  if(window.__myeMapReady) return; window.__myeMapReady = 1;

  function dig(n){ return String(n).replace(/[0-9]/g, function(d){ return '٠١٢٣٤٥٦٧٨٩'[+d]; }); }
  function arCount(n, kind){
    var one = kind==='chap' ? 'فصل واحد' : 'جزء واحد';
    var two = kind==='chap' ? 'فصلان' : 'جزآن';
    var few = kind==='chap' ? 'فصول' : 'أجزاء';
    var many = kind==='chap' ? 'فصلًا' : 'جزءًا';
    if(n===0) return {num:null, unit: kind==='chap' ? 'لا فصول' : 'لا أجزاء'};
    if(n===1) return {num:null, unit:one};
    if(n===2) return {num:null, unit:two};
    if(n>=3 && n<=10) return {num:dig(n), unit:few};
    return {num:dig(n), unit:many};
  }
  function cnt(n, kind){ var c = arCount(n,kind); return (c.num ? c.num+' ' : '') + c.unit; }

  async function buildOverlay(sid){
    var sj = null;
    try{ sj = (window.sysSubj ? window.sysSubj(sid) : null); }catch(e){}
    var idx = null;
    try{ idx = await window.subjIndex(sid); }catch(e){}
    var chs = (idx && idx.chapters) || {};
    var keys = Object.keys(chs).sort(function(a,b){ return (+a)-(+b); });
    var table = (sj && sj.c) || [];
    var rows = keys.map(function(k){
      var c = chs[k] || {};
      var parts = Object.keys(c.parts || {}).length;
      var pair = table[(+k)-1] || ['', ''];
      return { n:+k, en:pair[0] || '', ar:pair[1] || pair[0] || '', parts:parts };
    });
    var total = rows.reduce(function(s,r){ return s + r.parts; }, 0);

    var ov = document.createElement('div');
    ov.id = 'myemap-ov';
    ov.style.cssText = 'position:fixed;inset:0;z-index:9999;background:#0b100e;overflow:auto;direction:rtl;color:#e8f0e9';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'max-width:720px;margin:0 auto;padding:14px 12px 28px';
    var head = document.createElement('div');
    head.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:12px';
    var ttl = document.createElement('b'); ttl.style.cssText = 'font-size:15px'; ttl.textContent = 'خريطة المنهج';
    var x = document.createElement('button'); x.id = 'myemap-x'; x.className = 'btn sec';
    x.style.cssText = 'padding:6px 14px;border-radius:10px'; x.textContent = 'إغلاق';
    head.appendChild(ttl); head.appendChild(x);
    var hub = document.createElement('div');
    hub.style.cssText = 'border:1px solid rgba(198,255,0,.35);border-radius:14px;padding:14px;text-align:center;margin-bottom:12px;background:rgba(198,255,0,.04)';
    var ar = document.createElement('div'); ar.style.cssText='font-size:19px;font-weight:800'; ar.textContent = (sj && sj.n && sj.n.ar) || sid;
    var en = document.createElement('div'); en.style.cssText='font-size:12px;opacity:.7;margin-top:2px'; en.textContent = (sj && sj.n && sj.n.en) || '';
    var mm = document.createElement('div'); mm.style.cssText='font-size:12px;opacity:.85;margin-top:6px';
    mm.textContent = cnt(rows.length,'chap') + ' · ' + cnt(total,'part');
    hub.appendChild(ar); hub.appendChild(en); hub.appendChild(mm);
    var list = document.createElement('div');
    list.style.cssText = 'border-inline-start:2px solid rgba(198,255,0,.35);padding-inline-start:12px;margin-inline-start:8px';
    rows.forEach(function(r){
      var card = document.createElement('div');
      card.style.cssText = 'position:relative;border:1px solid rgba(255,255,255,.10);border-radius:12px;padding:10px 12px;margin:0 0 10px;background:rgba(255,255,255,.03)';
      var dot = document.createElement('span');
      dot.style.cssText = 'position:absolute;inset-inline-start:-19px;top:50%;width:7px;height:7px;border-radius:50%;background:#c6ff00;transform:translateY(-50%)';
      var top = document.createElement('div');
      top.style.cssText = 'display:flex;align-items:center;gap:8px';
      var badge = document.createElement('span');
      badge.style.cssText = 'flex:0 0 auto;width:22px;height:22px;border-radius:7px;display:grid;place-items:center;font-size:12px;font-weight:800;background:rgba(198,255,0,.15);color:#c6ff00';
      badge.textContent = dig(r.n);
      var name = document.createElement('b'); name.style.cssText='font-size:14px'; name.textContent = r.ar;
      top.appendChild(badge); top.appendChild(name);
      var en2 = document.createElement('div'); en2.style.cssText='font-size:11px;opacity:.65;margin:2px 0 6px;padding-inline-start:30px'; en2.textContent = r.en;
      var bot = document.createElement('div'); bot.style.cssText='font-size:12px;opacity:.9;padding-inline-start:30px';
      var c2 = arCount(r.parts,'part');
      if(c2.num){ var nb=document.createElement('b'); nb.textContent=c2.num; bot.appendChild(nb); bot.appendChild(document.createTextNode(' ')); }
      bot.appendChild(document.createTextNode(c2.unit));
      card.appendChild(dot); card.appendChild(top); card.appendChild(en2); card.appendChild(bot);
      list.appendChild(card);
    });
    wrap.appendChild(head); wrap.appendChild(hub); wrap.appendChild(list);
    ov.appendChild(wrap);
    x.onclick = function(){ ov.remove(); };
    document.body.appendChild(ov);
  }

  window.__myeMapOpen = function(sid){ buildOverlay(sid); };

  var __sid = null, __tries = 0;
  window.__myeMapAdd = function(v){
    if(!v || v.p!=='sub' || !v.s) return;
    __sid = v.s;
    __tries = 0;
    ensure();
  };
  // The app renders, then runs this hook, and can replace the subject body again a moment
  // later; a card inserted once can be wiped by that second paint. So the card is re-asserted
  // for a short window instead of trusting one insertion.
  function ensure(){
    if(!__sid) return;
    if(!document.getElementById('map-subsec')) build(__sid);
    if(!document.getElementById('map-subsec') && __tries < 12){
      __tries++;
      setTimeout(ensure, 200);
    }
  }
  // Which render draws the subject page is not something to assume: the bundle carries more
  // than one UI path. So the card is driven from the page itself - when the subject body appears,
  // its own chapter cards carry the subject id in their data-go attribute. That is the render
  // that actually ran, not the one we hoped for.
  function subjectIdFromPage(){
    var els = document.querySelectorAll('[data-go]');
    for(var i=0;i<els.length;i++){
      var raw = els[i].getAttribute('data-go');
      if(!raw) continue;
      try{
        var o = JSON.parse(raw);
        if(o && o.s && (o.p==='ch' || o.p==='sub')) return o.s;
      }catch(e){}
    }
    return null;
  }
  function onSubjectPage(){
    try{ return document.body.classList.contains('subpage'); }catch(e){ return false; }
  }
  function tick(){
    var card = document.getElementById('map-subsec');
    if(!onSubjectPage()){
      if(card) card.remove();
      return;
    }
    if(card) return;
    var sid = subjectIdFromPage();
    if(sid){ __sid = sid; build(sid); }
  }
  try{
    var mo = new MutationObserver(function(){ tick(); });
    mo.observe(document.documentElement, {childList:true, subtree:true});
    document.addEventListener('DOMContentLoaded', tick);
    setTimeout(tick, 800);
    setTimeout(tick, 2000);
  }catch(e){}

  try{
    if(!document.getElementById('myeMapStyle')){
      var st = document.createElement('style');
      st.id = 'myeMapStyle';
      st.textContent = '#map-subsec{flex:1 1 100%;box-sizing:border-box}' +
        '@media (min-width:700px){#map-subsec{flex:0 1 520px;max-width:520px;margin-inline:auto!important}}';
      (document.head || document.documentElement).appendChild(st);
    }
  }catch(e){}

  function build(sid){
    var v = {p:'sub', s:sid};
    if(document.getElementById('map-subsec')) return;
    var app = document.getElementById('app') || document.body;
    var h2 = app.querySelector('h2') || app.firstChild;
    var sec = document.createElement('div');
    sec.id = 'map-subsec'; sec.className = 'card';
    // On a phone the card fills the column, which is right. On a wide screen the same shape
    // reads better held to a column and centred than stretched across the whole subject panel.
    var wide = (window.innerWidth || 0) >= 700;
    sec.style.margin = wide ? '10px auto' : '10px 0';
    sec.style.width = '100%';
    sec.style.maxWidth = wide ? '520px' : 'none';
    sec.style.alignSelf = wide ? 'center' : 'stretch';
    sec.innerHTML = '<div class="row" style="align-items:center;gap:8px;flex-wrap:wrap">' +
      '<b>🗺️ خريطة المنهج</b>' +
      '<span style="font-size:12px;color:var(--muted)">الفصول وأجزاؤها في نظرة واحدة</span></div>' +
      '<div class="row" id="map-btns" style="margin-top:6px">' +
      '<button class="btn" id="map-open">اعرض الخريطة</button></div>';
    (h2 && h2.parentNode ? h2.parentNode : app).insertBefore(sec, h2 ? h2.nextSibling : null);
    var b = document.getElementById('map-open');
    if(b) b.onclick = function(){ window.__myeMapOpen(v.s); };
  }
})();
