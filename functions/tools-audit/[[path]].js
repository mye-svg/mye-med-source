
// /tools-audit — content audit + repair page for the practical tree.
// Reached through the admin panel proxy (x-ctl-auth) and directly at /tools-audit.
const IDX = "/practical/audit-index.json";

function jd(o, status) {
  return new Response(JSON.stringify(o), {status: status || 200, headers: {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"}});
}

async function loadIndex(origin) {
  const r = await fetch(origin + IDX + "?cb=" + Date.now(), {cf: {cacheTtl: 0}});
  if (!r.ok) throw new Error("audit-index " + r.status);
  return await r.json();
}

function analyse(idx) {
  const have = new Set(idx.manifest || []);
  const cards = idx.cards || [];
  const keys = idx.keys || [];
  const byId = new Map();
  const brokenImg = [];
  const aBad = [];
  const noAnswer = [];
  const perKeyMd5 = new Map();
  for (const c of cards) {
    const id = c[0], k = c[1], name = c[2] || "", aOk = c[3], md = c[4] || "";
    if (!byId.has(id)) byId.set(id, []);
    byId.get(id).push(k);
    if (name && !have.has(name)) brokenImg.push({key: k, id: id, img: name});
    if (aOk === 0) aBad.push({key: k, id: id});
    if (aOk === 2) noAnswer.push({key: k, id: id});
    if (name && md) {
      const kk = k + "|" + md;
      if (!perKeyMd5.has(kk)) perKeyMd5.set(kk, []);
      perKeyMd5.get(kk).push({id: id, img: name});
    }
  }
  const dupIds = [];
  for (const [id, ks] of byId) if (ks.length > 1) dupIds.push({id: id, keys: ks});
  const dupImgInPart = [];
  for (const [kk, list] of perKeyMd5) if (list.length > 1) dupImgInPart.push({key: kk.split("|")[0], md5: kk.split("|")[1], cards: list});
  // phantom keys: two different keys carrying exactly the same card ids
  const setId = new Map();
  for (const c of cards) {
    const k = c[1];
    if (!setId.has(k)) setId.set(k, new Set());
    setId.get(k).add(c[0]);
  }
  const sig = new Map();
  for (const [k, s] of setId) {
    const sigKey = Array.from(s).sort().join(",");
    if (!sig.has(sigKey)) sig.set(sigKey, []);
    sig.get(sigKey).push(k);
  }
  const phantomKeys = [];
  for (const [s, ks] of sig) {
    if (ks.length > 1) {
      const prefixes = new Set(ks.map(k => k.split("/")[0]));
      if (prefixes.size > 1) {
        const keep = ks.slice().sort((a, b) => b.length - a.length)[0];
        for (const k of ks) if (k !== keep) phantomKeys.push({key: k, same_as: keep, cards: setId.get(k).size});
      }
    }
  }
  const emptyKeys = keys.filter(k => k[1] === 0).map(k => k[0]);
  return {counts: idx.counts, generated: idx.generated, brokenImg, dupIds, dupImgInPart, phantomKeys, aBad, noAnswer, emptyKeys,
          totals: {brokenImg: brokenImg.length, dupIds: dupIds.length, dupImgInPart: dupImgInPart.length,
                   phantomKeys: phantomKeys.length, aBad: aBad.length, noAnswer: noAnswer.length, emptyKeys: emptyKeys.length}};
}

const PAGE = (body) => new Response("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">" +
  "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex,nofollow\">" +
  "<title>\u0641\u062d\u0635 \u0648\u0625\u0635\u0644\u0627\u062d \u2014 MYE_N</title><style>" +
  ":root{--bg:#0b1220;--card:#121c2e;--line:#22304a;--tx:#e6eefc;--mut:#8fa3c0;--ok:#22c55e;--warn:#f59e0b;--bad:#ef4444}" +
  "*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font-family:system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;padding:18px}" +
  ".wrap{max-width:1050px;margin:0 auto}h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mut);font-size:13px;margin-bottom:14px;line-height:1.7}" +
  ".card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;margin-bottom:14px}" +
  ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}" +
  ".kpi{background:#0e1728;border:1px solid var(--line);border-radius:12px;padding:10px}" +
  ".kpi b{display:block;font-size:22px}.kpi span{color:var(--mut);font-size:12px}" +
  "button{font-family:inherit;font-size:14px;border:0;border-radius:10px;padding:11px 18px;cursor:pointer;background:#2563eb;color:#fff;font-weight:700}" +
  "button:disabled{opacity:.5;cursor:default}table{width:100%;border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid var(--line);padding:6px 4px;text-align:right}" +
  "th{color:var(--mut);font-weight:600}code{background:#0e1728;padding:1px 6px;border-radius:6px;font-size:12px}" +
  ".bad{color:var(--bad)}.ok{color:var(--ok)}.warn{color:var(--warn)}.pill{display:inline-block;padding:2px 9px;border-radius:999px;background:#0e1728;border:1px solid var(--line);font-size:12px;margin-inline-start:6px}" +
  "</style></head><body><div class=\"wrap\">" + body + "</div></body></html>",
  {headers: {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"}});

const SHELL = "<h1>\u0641\u062d\u0635 \u0648\u0625\u0635\u0644\u0627\u062d \u2014 \u0627\u0644\u0645\u062d\u062a\u0648\u0649 \u0627\u0644\u0639\u0645\u0644\u064a</h1>" +
  "<div class=\"sub\">\u0641\u062d\u0635 \u0642\u0631\u0627\u0621\u0629 \u0641\u0642\u0637 \u0644\u0645\u0644\u0641\u0627\u062a \u0627\u0644\u0645\u0648\u0642\u0639: \u0639\u062f\u062f \u0627\u0644\u0643\u0631\u0648\u062a \u0648\u0627\u0644\u0623\u062c\u0632\u0627\u0621 \u0648\u0627\u0644\u0635\u0648\u0631\u060c \u0648\u0627\u0644\u0635\u0648\u0631 \u0627\u0644\u0645\u0643\u0633\u0648\u0631\u0629\u060c \u0648\u0627\u0644\u0645\u0641\u0627\u062a\u064a\u062d \u0627\u0644\u0645\u0643\u0631\u0631\u0629 \u0623\u0648 \u0627\u0644\u0648\u0647\u0645\u064a\u0629\u060c \u0648\u0627\u0644\u0643\u0631\u0648\u062a \u0627\u0644\u0644\u064a \u062d\u0642\u0644 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0641\u064a\u0647\u0627 \u0645\u0634 \u0646\u0635\u060c \u0648\u0635\u0648\u0631 \u0645\u062a\u0637\u0627\u0628\u0642\u0629 \u0628\u0627\u0644\u0628\u0627\u064a\u062a\u0627\u062a \u062f\u0627\u062e\u0644 \u0646\u0641\u0633 \u0627\u0644\u062c\u0632\u0621." +
  "<br>\u0627\u0644\u0625\u0635\u0644\u0627\u062d \u0645\u062d\u062f\u0648\u062f: \u0628\u064a\u0634\u064a\u0644 \u0627\u0644\u0635\u0648\u0631\u0629 \u0627\u0644\u0645\u0643\u0633\u0648\u0631\u0629 \u0648\u0627\u0644\u0645\u0641\u0627\u062a\u064a\u062d \u0627\u0644\u0648\u0647\u0645\u064a\u0629 \u0628\u0633 \u2014 \u0645\u0641\u064a\u0634 \u062d\u0630\u0641 \u0644\u0623\u064a \u0643\u0627\u0631\u062a \u0623\u0648 \u0633\u0624\u0627\u0644.</div>" +
  "<div class=\"card\" id=\"sum\">\u0628\u064a\u062a\u062d\u0645\u0644\u2026</div>" +
  "<div class=\"card\"><button id=\"fix\" disabled>\u{1F6E0} \u0625\u0635\u0644\u0627\u062d</button> <span id=\"fixmsg\" class=\"sub\"></span></div>" +
  "<div id=\"out\"></div>" +
  "<script>(function(){function el(i){return document.getElementById(i)}function esc(s){return String(s).replace(/[&<>]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})}" +
  "function kpi(n,l){return '<div class=\"kpi\"><b>'+n+'</b><span>'+l+'</span></div>'}" +
  "function table(rows,cols,head){if(!rows.length)return '<div class=\"sub ok\">\u0645\u0641\u064a\u0634 \u0645\u0634\u0627\u0643\u0644 \u0647\u0646\u0627 \u2714</div>';var h='<table><tr>';for(var i=0;i<head.length;i++)h+='<th>'+head[i]+'</th>';h+='</tr>';for(var r=0;r<Math.min(rows.length,200);r++){h+='<tr>';for(var c=0;c<cols.length;c++)h+='<td>'+esc(rows[r][cols[c]])+'</td>';h+='</tr>'}h+='</table>';if(rows.length>200)h+='<div class=\"sub\">\u0648'+(rows.length-200)+' \u063a\u064a\u0631\u0647\u0627 \u0645\u0634 \u0645\u0639\u0631\u0648\u0636\u0629</div>';return h}" +
  "fetch('/tools-audit/api/scan',{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){" +
  "if(!j.ok){el('sum').innerHTML='<span class=\"bad\">\u0641\u0634\u0644 \u0627\u0644\u0641\u062d\u0635: '+esc(j.error||'')+'</span>';return}" +
  "var c=j.counts,t=j.totals;el('sum').innerHTML='<div class=\"grid\">'+kpi(c.cards,'\u0643\u0627\u0631\u062a')+kpi(c.parts,'\u062c\u0632\u0621')+kpi(c.with_image,'\u0628\u0635\u0648\u0631\u0629')+kpi(c.images_on_assets,'\u0635\u0648\u0631\u0629 \u0639\u0644\u0649 \u0627\u0644\u0623\u0635\u0648\u0644')+" +
  "kpi('<span class=\"'+(t.brokenImg?'bad':'ok')+'\">'+t.brokenImg+'</span>','\u0635\u0648\u0631 \u0645\u0643\u0633\u0648\u0631\u0629')+kpi('<span class=\"'+(t.phantomKeys?'bad':'ok')+'\">'+t.phantomKeys+'</span>','\u0645\u0641\u0627\u062a\u064a\u062d \u0648\u0647\u0645\u064a\u0629')+kpi(t.dupIds,'id \u0645\u0643\u0631\u0631')+kpi(t.dupImgInPart,'\u0635\u0648\u0631 \u0645\u062a\u0637\u0627\u0628\u0642\u0629')+kpi(t.aBad,'\u0625\u062c\u0627\u0628\u0629 \u0645\u0634 \u0646\u0635')+kpi(t.noAnswer,'\u0643\u0627\u0631\u062a \u0645\u0646 \u063a\u064a\u0631 \u062d\u0642\u0644 \u0625\u062c\u0627\u0628\u0629')+kpi(t.emptyKeys,'\u062c\u0632\u0621 \u0641\u0627\u0636\u064a')+'</div><div class=\"sub\">\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0641\u062d\u0635: '+esc(j.generated)+'</div>';" +
  "el('out').innerHTML='<div class=\"card\"><h3>\u0635\u0648\u0631 \u0645\u0643\u0633\u0648\u0631\u0629</h3>'+table(j.brokenImg,['key','id','img'],['\u0627\u0644\u062c\u0632\u0621','\u0627\u0644\u0643\u0627\u0631\u062a','\u0627\u0644\u0645\u0644\u0641'])+'</div>'+" +
  "'<div class=\"card\"><h3>\u0645\u0641\u0627\u062a\u064a\u062d \u0648\u0647\u0645\u064a\u0629</h3>'+table(j.phantomKeys,['key','same_as','cards'],['\u0627\u0644\u0645\u0641\u062a\u0627\u062d','\u0646\u0641\u0633 \u0645\u062d\u062a\u0648\u0649','\u0643\u0631\u0648\u062a'])+'</div>'+" +
  "'<div class=\"card\"><h3>id \u0645\u0643\u0631\u0631</h3>'+table(j.dupIds,['id','keys'],['id','\u0627\u0644\u0645\u0641\u0627\u062a\u064a\u062d'])+'</div>'+" +
  "'<div class=\"card\"><h3>\u0635\u0648\u0631 \u0645\u062a\u0637\u0627\u0628\u0642\u0629 \u062f\u0627\u062e\u0644 \u0646\u0641\u0633 \u0627\u0644\u062c\u0632\u0621</h3>'+table(j.dupImgInPart.map(function(x){return {key:x.key,md5:x.md5,cards:x.cards.map(function(c){return c.id}).join(', ')}}),['key','md5','cards'],['\u0627\u0644\u062c\u0632\u0621','md5','\u0627\u0644\u0643\u0631\u0648\u062a'])+'</div>'+" +
  "'<div class=\"card\"><h3>\u0625\u062c\u0627\u0628\u0629 \u0645\u0634 \u0646\u0635</h3>'+table(j.aBad,['key','id'],['\u0627\u0644\u062c\u0632\u0621','\u0627\u0644\u0643\u0627\u0631\u062a'])+'</div>';" +
  "el('fix').disabled=(t.brokenImg+t.phantomKeys)===0;el('fixmsg').textContent=(t.brokenImg+t.phantomKeys)===0?'\u0645\u0641\u064a\u0634 \u062d\u0627\u062c\u0629 \u0645\u062d\u062a\u0627\u062c\u0629 \u0625\u0635\u0644\u0627\u062d':'('+(t.brokenImg+t.phantomKeys)+') \u0639\u0646\u0635\u0631 \u0642\u0627\u0628\u0644 \u0644\u0644\u0625\u0635\u0644\u0627\u062d'" +
  "}).catch(function(e){el('sum').innerHTML='<span class=\"bad\">\u062e\u0637\u0623: '+esc(e)+'</span>'});" +
  "el('fix').onclick=function(){el('fix').disabled=true;el('fixmsg').textContent='\u0628\u064a\u062c\u0647\u0632 \u0627\u0644\u0625\u0635\u0644\u0627\u062d\u2026';" +
  "fetch('/tools-audit/api/fix',{method:'POST',headers:{'content-type':'application/json'},body:'{}'}).then(function(r){return r.json()}).then(function(j){" +
  "if(!j.ok){el('fixmsg').textContent='\u0641\u0634\u0644: '+(j.error||'');return}" +
  "var b=new Blob([JSON.stringify(j.patch,null,1)],{type:'application/json'});var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='repair.json';a.textContent='\u2b07 \u062a\u0646\u0632\u064a\u0644 repair.json';" +
  "el('fixmsg').textContent='\u0627\u0644\u062e\u0637\u0629 \u062c\u0627\u0647\u0632\u0629: '+String(j.summary||'')+' \u2014 ';el('fixmsg').appendChild(a);" +
  "}).catch(function(e){el('fixmsg').textContent='\u062e\u0637\u0623: '+e})}" +
  "})();</script>";

function timingSafeEq(a, b) {
  const x = new TextEncoder().encode(String(a || ""));
  const y = new TextEncoder().encode(String(b || ""));
  const len = Math.max(x.length, y.length);
  let diff = x.length ^ y.length;
  for (let i = 0; i < len; i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

export async function onRequest(context) {
  const _h = String(context.request.headers.get("x-ctl-auth") || "");
  const _k1 = String((context.env && context.env.AUDIT_PROXY_KEY) || "");
  if (!_k1) return new Response("not configured", { status: 503, headers: { "cache-control": "no-store" } });
  if (!_h || !timingSafeEq(_h, _k1)) return new Response("not found", { status: 404, headers: { "cache-control": "no-store" } });
  const req = context.request, u = new URL(req.url), p = u.pathname.replace(/\/+$/, "");
  const origin = u.origin;
  if (p === "/tools-audit/api/scan") {
    try { const idx = await loadIndex(origin); return jd(Object.assign({ok: true}, analyse(idx))); }
    catch (e) { return jd({ok: false, error: String(e && e.message || e)}, 500); }
  }
  if (p === "/tools-audit/api/fix") {
    try {
      const idx = await loadIndex(origin); const a = analyse(idx);
      const patch = {removeImg: a.brokenImg.map(x => ({key: x.key, id: x.id, img: x.img})), removeKeys: a.phantomKeys.map(x => x.key)};
      return jd({ok: true, patch: patch, summary: patch.removeImg.length + " \u0635\u0648\u0631\u0629 \u0645\u0643\u0633\u0648\u0631\u0629 \u062a\u062a\u0634\u0627\u0644 \u0645\u0646 \u0643\u0631\u0648\u062a\u0647\u0627 \u0648" + patch.removeKeys.length + " \u0645\u0641\u062a\u0627\u062d \u0648\u0647\u0645\u064a \u064a\u062a\u0634\u0627\u0644"});
    } catch (e) { return jd({ok: false, error: String(e && e.message || e)}, 500); }
  }
  if (req.method !== "GET" && req.method !== "HEAD") return jd({ok: false, error: "method"}, 405);
  return PAGE(SHELL);
}
