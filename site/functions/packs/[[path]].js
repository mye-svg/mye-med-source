// The free /packs/ root must never hand over a part that /data/paid-parts.json calls paid.
//
// Two ways it did. The drain MOVED the part's zip out of packs/ into paid-packs/, but an edge
// cache entry created while it was still free outlives the deployment that made it: 90 minutes
// after the move, /packs/msk-ch2-p2.zip still answered 200 with all 17 files while the same path
// with a query string answered 404. And a deployment cannot answer for a path it no longer owns,
// so nothing in the static root could refuse it.
//
// A Function runs before the asset cache and before the static root, so this is the one place
// that can answer for a path the deployment has forgotten. Everything it does not recognise as
// paid goes straight to the assets, unchanged and streamed.
const PAID_URL = '/data/paid-parts.json';
let CACHE = { at: 0, list: null };
const TTL = 60000;

async function paidList(env) {
  const now = Date.now();
  if (CACHE.list && now - CACHE.at < TTL) return CACHE.list;
  try {
    const r = await env.ASSETS.fetch(new Request('https://assets.local' + PAID_URL, { cf: { cacheTtl: 60 } }));
    if (r.ok) {
      const j = await r.json();
      const list = Array.isArray(j && j.parts) ? j.parts.map((x) => String(x).toLowerCase()) : [];
      CACHE = { at: now, list };
      return list;
    }
  } catch (e) {}
  // A failed read must not open the gate: keep the last good list, and on a cold isolate
  // fall back to refusing nothing rather than to guessing (the /pf route still gates reads).
  return CACHE.list || [];
}

const PAY_CONFIG = 'https://medmaster-bot.mye-med.workers.dev/pay/config';
let SEC_CACHE = { at: 0, set: null };
// The panel switches sections on and /pf already gates on that list. This door read only
// data/paid-parts.json, so a section paid in the panel but missing from that file stayed
// downloadable here - money taken, content free. Read both, union them.
function sectionSubject(key) {
  const k = String(key || '').toLowerCase().trim();
  if (!k) return '';
  const i = k.indexOf(':');
  return i >= 0 ? k.slice(i + 1).trim() : k;
}
async function paidSections() {
  const now = Date.now();
  if (SEC_CACHE.set && now - SEC_CACHE.at < TTL) return SEC_CACHE.set;
  try {
    const r = await fetch(PAY_CONFIG, { headers: { accept: 'application/json', 'user-agent': 'mye-gate' } });
    if (!r || !r.ok) return SEC_CACHE.set;
    const j = await r.json();
    const set = new Set((Array.isArray(j && j.paid) ? j.paid : []).map(sectionSubject).filter(Boolean));
    SEC_CACHE = { at: now, set };
    return set;
  } catch (e) { return SEC_CACHE.set; }
}

function partKey(list, subject, ch, part) {
  const s = String(subject || '').toLowerCase();
  if (!s) return false;
  if (list.indexOf(s) >= 0) return true;
  const c = String(ch || '').replace(/^ch/i, '');
  const p = String(part || '').replace(/^p/i, '');
  if (!c || !p) return false;
  return list.indexOf(s + '/' + c + '/' + p) >= 0;
}

function isPaid(path, list, secs) {
  const p = path.toLowerCase();
  if (p.indexOf('/packs/paid/') === 0) return true;
  // /packs/msk-ch2-p2.zip, /packs/msk-ch2-p2-2c40064b.zip
  let m = /^\/packs\/([a-z0-9_-]+?)-ch(\d+)-p(\d+)(?:-[0-9a-f]+)?\.zip$/.exec(p);
  if (m) return partKey(list, m[1], m[2], m[3]);
  // /packs/msk/ch2/p2/anything
  m = /^\/packs\/([a-z0-9_-]+)\/(ch\d+)\/(p\d+)\//.exec(p);
  if (m) return partKey(list, m[1], m[2], m[3]);
  // /packs/lessons/pgnutrition/ch1/L1_EN.pdf - the loose lesson tree. A paid part's bytes
  // were reachable here byte-for-byte (90,204 bytes of L1_EN.pdf) while the same part was 401
  // everywhere else, so the loose tree is covered by the same rule as the zips.
  m = /^\/packs\/lessons\/([a-z0-9_-]+)(?:\/(ch\d+)\/(p\d+))?\//.exec(p);
  if (m && (list.indexOf(m[1]) >= 0 || (m[2] && m[3] && partKey(list, m[1], m[2], m[3])))) return true;
  // 19 Dec 2026: the per-subject JSON files one directory down - qbank, index, les, video-links.
  // They sat outside every rule above, which is why nine _redirects lines were written for them on
  // 14 Dec. A _redirects rule cannot be conditional, so those lines answered 404 to a paying
  // student exactly as readily as to a stranger: the block was right and its mechanism could never
  // serve the people who paid. The list is the same one every other rule here uses - paidList(env)
  // - so there is still exactly one record of what is paid.
  m = /^\/packs\/(?:qbank|index|les|video-links)\/([a-z0-9_-]+)(?:\.json|\.json\.bak\.rows)$/.exec(p);
  if (m && list.indexOf(m[1]) >= 0) return true;
  // /packs/pgnutrition-ch1-p1/ ... a subject whose whole root is paid
  m = /^\/packs\/([a-z0-9_-]+?)(?:-ch\d+-p\d+)?\//.exec(p);
  if (m && list.indexOf(m[1]) >= 0) return true;
  return false;
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  let path = url.pathname;
  try { path = decodeURIComponent(path); } catch (e) {}
  if (path.includes('..') || path.includes('\\')) {
    return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
  }
  // Union of the two lists: the file list and the panel's switched-on sections. Either one
  // marks a subject paid here, so the door cannot be open while the panel says it is sold.
  const base = await paidList(env);
  const secs = await paidSections();
  if (!CACHE.list && !secs) {
    return new Response(JSON.stringify({ ok: false, error: 'gate_unavailable' }), {
      status: 503, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'retry-after': '60' }
    });
  }
  const list = secs ? Array.from(new Set(base.concat(Array.from(secs)))) : base;
  if (isPaid(path, list)) {
    return new Response(JSON.stringify({ ok: false, error: 'paid', msg: 'الجزء ده مدفوع — سجّل دخول من التطبيق.' }), {
      status: 401,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store',
        'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob: https://accounts.google.com https://accounts.google.com/gsi/client https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self'" }
    });
  }
  return env.ASSETS.fetch(request);
}
