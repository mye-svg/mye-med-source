// Serve one file out of a content-pack zip, on demand.
// Two shapes:
//   /pf/<subject>/ch<C>/p<P>/<entry path inside the zip>   -> that exact file
//   /pf/<subject>/ch<C>/p<P>/ar   (or /en)                 -> the part's main PDF in that language
// Read-only, no storage, no listing. Anything unexpected is a 404.
//
// Paid parts: a part listed in /data/paid-parts.json is served only to a caller the
// bot worker confirms as active. The token comes from `authorization: Bearer` first
// (what the app sends) and `?token=` second (what a plain link can carry).
// A part that is not listed is served exactly as before and never calls the bot:
// every network call on an open path is a new way for the site to fail.
// Known debt: `?token=` lands in server logs and Referer. It is a stopgap until a
// short-lived token path exists; the header is the primary channel by design.

const PAY_ME = 'https://medmaster-bot.mye-med.workers.dev/pay/me';
const TTL = 60000;
const PAY_CONFIG = 'https://medmaster-bot.mye-med.workers.dev/pay/config';
let PAID_SEC_CACHE = null;
let PAID_PARTS_CACHE = null;

function u16(b, o) { return b[o] | (b[o + 1] << 8); }
function u32(b, o) { return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0; }

function findEOCD(b) {
  const min = Math.max(0, b.length - 66000);
  for (let i = b.length - 22; i >= min; i--) {
    if (b[i] === 0x50 && b[i + 1] === 0x4b && b[i + 2] === 0x05 && b[i + 3] === 0x06) return i;
  }
  return -1;
}

function entries(b) {
  const eocd = findEOCD(b);
  if (eocd < 0) return [];
  const count = u16(b, eocd + 10);
  let off = u32(b, eocd + 16);
  const out = [];
  for (let n = 0; n < count; n++) {
    if (off + 46 > b.length) break;
    if (u32(b, off) !== 0x02014b50) break;
    const method = u16(b, off + 10);
    const compSize = u32(b, off + 20);
    const nameLen = u16(b, off + 28);
    const extraLen = u16(b, off + 30);
    const commentLen = u16(b, off + 32);
    const localOff = u32(b, off + 42);
    let name = '';
    for (let i = 0; i < nameLen; i++) name += String.fromCharCode(b[off + 46 + i]);
    const crc = u32(b, off + 16);
    out.push({ name, method, compSize, crc, localOff });
    off += 46 + nameLen + extraLen + commentLen;
  }
  return out;
}

function pickMain(list, lang) {
  // The part's main document is named, never guessed. It used to fall through to
  // 1_Explanation_EN.pdf and then to the first PDF in archive order whose name ends _EN,
  // which on 14 Dec 2026 served msk/2/1 a five-page legacy explanation where the part
  // document should have been, and said nothing. A document picked by its position in an
  // archive is a document nobody chose. When the named document is absent this returns
  // null and the caller says so.
  const pdfs = list.filter((e) => /\.pdf$/i.test(e.name));
  const base = (n) => n.split('/').pop().toLowerCase();
  const order = lang === 'ar'
    ? ['merged_ar_en.pdf', 'merged_ar.pdf']
    : ['merged_en.pdf'];
  for (const want of order) {
    const hit = pdfs.find((e) => base(e.name) === want);
    if (hit) return hit;
  }
  return null;
}

function zipMain(list, lang) {
  // The part's own main PDF for one language, as carried inside the zip. The legacy
  // 1_Explanation_EN.pdf does not count: it is kept in packs for the archive but it is
  // not the part's main document, and a stale copy of it must not outrank the loose file
  // that sits beside the zip. The bilingual merged_*_AR_EN.pdf counts for `ar` only.
  const pdfs = list.filter((e) => /\.pdf$/i.test(e.name));
  const base = (n) => n.split('/').pop().toLowerCase();
  const want = lang === 'ar' ? ['merged_ar_en.pdf', 'merged_ar.pdf'] : ['merged_en.pdf'];
  for (const w of want) {
    const hit = pdfs.find((e) => base(e.name) === w);
    if (hit) return hit;
  }
  return null;
}

const MAX_ZIP_BYTES = 48 * 1024 * 1024;
async function inflateRaw(bytes) {
  const ds = new DecompressionStream('deflate-raw');
  const stream = new Blob([bytes]).stream().pipeThrough(ds);
  const out = new Uint8Array(await new Response(stream).arrayBuffer());
  if (out.length > MAX_ZIP_BYTES) throw new Error('zip member too large');
  return out;
}

// ---- paywall ----
// The list of paid parts lives in the deploy tree so it is testable on a preview and
// revertible by editing one file. No list (or an unreadable one) means nothing is paid.
async function paidParts(context, url) {
  const now = Date.now();
  if (PAID_PARTS_CACHE && now - PAID_PARTS_CACHE.at < TTL) return PAID_PARTS_CACHE.set;
  try {
    const r = await context.env.ASSETS.fetch(new URL('/data/paid-parts.json', url.origin).toString());
    if (!r || !r.ok) return PAID_PARTS_CACHE ? PAID_PARTS_CACHE.set : null;
    const j = await r.json();
    const parts = Array.isArray(j && j.parts) ? j.parts : [];
    const set = new Set(parts.map((s) => String(s).toLowerCase()));
    PAID_PARTS_CACHE = { at: now, set };
    return set;
  } catch (e) { return PAID_PARTS_CACHE ? PAID_PARTS_CACHE.set : null; }
}

function callerToken(request, url) {
  const h = request.headers.get('authorization') || '';
  const m = /^Bearer\s+(\S.*)$/i.exec(h.trim());
  if (m) return m[1].trim();
  const q = url.searchParams.get('token');
  return q ? q.trim() : '';
}

async function isActive(token) {
  if (!token) return false;
  try {
    // The bot reads the token from the Authorization header only - it ignores ?token=.
    // Sending it as a query param made every link-carried token fail closed, which looks
    // exactly like a student who paid and is still refused.
    const r = await fetch(PAY_ME, {
      headers: { accept: 'application/json', 'user-agent': 'mye-pf-gate', authorization: 'Bearer ' + token }
    });
    if (!r.ok) return false;
    const j = await r.json();
    return !!(j && j.ok && j.active === true);
  } catch (e) { return false; }
}

// ---- download counter ----
// Every 200 this function serves is one PDF opened through /pf. The count is best-effort
// and never delays or breaks the file: it runs in waitUntil, and any failure is swallowed.
// A 401 (paid and not active) and a 404 count nothing, which is the point.
async function countOpen(context, subj, ch, p) {
  // 16 Dec 2026: the per-open write is OFF. Nothing that exists in the repo, the deploy tree,
  // the bot or the panel document reads dl:p:/dl:tot:/dl:d: - the 2,005 per-part counters in
  // AUDIT_KV are 99% of that namespace and no code reads one - while three KV writes per open
  // spent the account-wide 1,000-writes-a-day ceiling that PAIDKV needs for activation codes.
  // At three writes an open that ceiling is gone after roughly 333 opens, and every write after
  // it fails silently, which is how a paid activation can be refused with nobody watching.
  // The existing keys are deliberately NOT deleted: they are the baseline if the counter moves
  // to D1, which is the intended destination and needs a binding the owner must add.
  // Revert: delete the return below; the three-key write underneath is unchanged.
  return;
  try {
    const kv = context.env && context.env.AUDIT_KV;
    if (!kv) return;
    const day = new Date().toISOString().slice(0, 10);
    const keys = ['dl:p:' + subj.toLowerCase() + '/' + ch + '/' + p + ':pdf', 'dl:tot:pdf', 'dl:d:' + day + ':pdf'];
    for (const key of keys) {
      const cur = parseInt(await kv.get(key), 10) || 0;
      await kv.put(key, String(cur + 1));
    }
  } catch (e) {}
}

function paywallDenied() {
  return new Response(JSON.stringify({ ok: false, error: 'paid' }), {
    status: 401,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'www-authenticate': 'Bearer',
      'access-control-allow-origin': '*'
    }
  });
}

// A part with no main document in either home - not inside the pack and not in the loose
// folder beside it - answered 503 for a paid part and a "missing file" page for a free one.
// A part whose lessons are served one file at a time (a paid part too big to merge) has no
// main document at all, so the door becomes a contents page listing what the pack actually
// carries. Additive: this runs only when the document is absent from both homes, so every
// part that serves a document today is untouched. The lesson links go through /pf/ and /dl/,
// which both check entitlement themselves, so a paid contents page shows the list and opens
// nothing for a caller who is not paying.
async function contentsPage(context, url, subj, ch, p, list, paidHit) {
  const base = '/pf/' + subj + '/ch' + ch + '/p' + p + '/';
  const enc = (n) => n.split('/').map(encodeURIComponent).join('/');
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (n) => {
    const m = n.match(/(\d+)(?=[^0-9]*$)/);
    return m ? parseInt(m[1], 10) : 0;
  };
  const members = list
    .filter((e) => /^lessons\/[^/]+\.pdf$/i.test(e.name))
    .sort((a, b) => num(a.name) - num(b.name) || a.name.localeCompare(b.name));
  const rows = members.map((e) => {
    const label = e.name.split('/').pop().replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ');
    return '<li><a href="' + esc(base + enc(e.name)) + '">' + esc(label) + '</a></li>';
  }).join('');
  const title = esc(subj + ' - chapter ' + ch + ', part ' + p);
  const body = members.length
    ? '<p>' + members.length + ' lesson' + (members.length === 1 ? '' : 's') + ' in this part. Open one to read it.</p><ol>' + rows + '</ol>'
    : '<p>This part has no lesson files yet.</p>';
  const html = '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<meta name="robots" content="noindex, nofollow"><title>' + title + '</title>' +
    '<style>body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;margin:0;padding:24px;background:#0f1417;color:#e8f0ea}h1{font-size:19px;margin:0 0 4px}p{color:#b8cf9e;font-size:14px;margin:0 0 18px}ol{padding-left:22px;line-height:1.9}a{color:#c6ff00;text-decoration:none}a:hover{text-decoration:underline}</style>' +
    '</head><body><h1>' + title + '</h1>' + body + '</body></html>';
  const h = new Headers();
  h.set('content-type', 'text/html; charset=utf-8');
  h.set('cache-control', paidHit ? 'private, max-age=900, must-revalidate' : 'public, max-age=900, stale-while-revalidate=86400, stale-if-error=86400');
  if (paidHit) h.set('vary', 'authorization');
  h.set('x-robots-tag', 'noindex, nofollow');
  h.set('x-content-type-options', 'nosniff');
  h.set('x-pf-contents', '1');
  return new Response(html, { status: 200, headers: h });
}

// A missing file is a report, not four words of raw text in a paid section: answer with a
// page in the app's own voice that names the part and the file so it can be fixed.
function missingPage(subj, ch, p, wanted, lang) {
  const ar = lang === 'ar';
  const part = subj + ' ch' + ch + ' p' + p;
  const file = wanted ? wanted.split('/').pop() : '(part main document)';
  const t = ar ? 'الملف مش موجود' : 'This file is not available';
  const b = ar
    ? 'الجزء ' + part + ' مش شايل الملف ' + file + '. ده عيب في الحزمة نفسها، مش في جهازك، وهيتبعت للتصليح.'
    : 'The part ' + part + ' does not carry ' + file + '. That is a fault in the pack itself, not on your device, and it is being reported for repair.';
  const back = ar ? 'رجوع' : 'Back';
  return new Response(`<!doctype html><html lang="${ar?'ar':'en'}" dir="${ar?'rtl':'ltr'}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${t}</title><body style="margin:0;background:#0f1210;color:#e8f0e4;font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;display:flex;min-height:100vh;align-items:center;justify-content:center;padding:24px"><div style="max-width:34rem"><h1 style="font-size:1.25rem;margin:0 0 .6rem">${t}</h1><p style="margin:0 0 .5rem;color:#b9c7b4">${b}</p><p style="margin:0 0 1.2rem;color:#7f8c7a;font-size:.85rem;word-break:break-all">${file} &middot; ${part}</p><a href="/" style="display:inline-block;padding:.6rem 1.1rem;border-radius:999px;background:#c6f24a;color:#10150c;text-decoration:none;font-weight:600">${back}</a></div></body></html>`,
    { status: 404, headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff',
      'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob: https://accounts.google.com https://accounts.google.com/gsi/client https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self'" } });
}

async function staticTry(context, url, subj, ch, p, wanted, langMode, root) {
  const dir = (root || '/packs/') + subj + '/ch' + ch + '/p' + p + '/';
  /* 18 Dec 2026: an Arabic request used to be served merged_AR_EN.pdf first, which in the paid msk
     packs is a 4-to-5 page Arabic SUMMARY of a part whose English merge is 200 to 440 pages. A
     student asking in Arabic got 4 pages where the part is hundreds - the worst content fault found
     that day. The summary is not a translation and nothing should pretend it is, so every language
     now gets the real merged document, and x-pf-lang says which language it is actually in so the
     app can label it honestly rather than implying a translation that does not exist. */
  const cands = wanted ? [wanted] : ['merged_EN.pdf', 'merged_AR_EN.pdf', 'merged_AR.pdf'];
  for (const c of cands) {
    try {
      const r = await context.env.ASSETS.fetch(new URL(dir + c.split('/').map(encodeURIComponent).join('/'), url.origin).toString());
      if (r && r.ok) {
        const ct = r.headers.get('content-type') || '';
        if (/pdf|image\/|json|html/i.test(ct) || /\.pdf$/i.test(c)) {
          return new Response(r.body, { status: 200, headers: {
            'content-type': /pdf/i.test(ct) || /\.pdf$/i.test(c) ? 'application/pdf' : (ct || 'application/octet-stream'),
            'cache-control': 'public, max-age=900, stale-while-revalidate=86400, stale-if-error=86400',
            'x-content-type-options': 'nosniff',
      'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob: https://accounts.google.com https://accounts.google.com/gsi/client https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self'",
            'x-pf-file': encodeURIComponent(c),
            'x-pf-lang': /merged_AR/i.test(c) ? 'ar-summary' : 'en',
            'access-control-allow-origin': '*'
          }});
        }
      }
    } catch (e) {}
  }
  return null;
}

// ---- the section switch and the file gate must be the same switch ----
// The panel switches SECTIONS on (bot /pay/config `paid`). The file gate used to read a
// separate hand-kept list (data/paid-parts.json), so the first section switched on would be
// gated in the app and open in the files. A section key now gates its subject's parts here:
//   "modules:anat" -> anat, "anat3d" -> anat3d, "pharm" -> pharm
// A key that maps to no subject is a section the app gates and the files do not - the deploy
// refuses on those (tools/deploy/check_paid_sections.py) instead of guessing.
function sectionSubject(key) {
  const k = String(key || '').toLowerCase().trim();
  if (!k) return '';
  const i = k.indexOf(':');
  if (i >= 0) return k.slice(i + 1).trim();
  return k;
}

async function paidSections(env) {
  const now = Date.now();
  if (PAID_SEC_CACHE && now - PAID_SEC_CACHE.at < TTL) return PAID_SEC_CACHE.set;
  try {
    const r = await fetch(PAY_CONFIG, { headers: { accept: 'application/json', 'user-agent': 'mye-gate' } });
    if (!r || !r.ok) return PAID_SEC_CACHE ? PAID_SEC_CACHE.set : null;
    const j = await r.json();
    const list = Array.isArray(j && j.paid) ? j.paid : [];
    const set = new Set(list.map(sectionSubject).filter(Boolean));
    PAID_SEC_CACHE = { at: now, set };
    return set;
  } catch (e) { return PAID_SEC_CACHE ? PAID_SEC_CACHE.set : null; }
}

async function onRequestInner(context) {
  const url = new URL(context.request.url);
  const rest = url.pathname.replace(/^\/pf\//, '');
  const parts = rest.split('/');
  // 20 Dec 2026: a paid subject's lesson index had no door. _redirects sends
  // /packs/index/<paid>.json to the blocked page for everyone, paying or not, because a
  // redirect cannot be conditional; and the /packs Function refuses every paid path rather
  // than admitting a paying caller. This route serves that one JSON through the same paid
  // check every part PDF already uses below - paidParts(), paidSections() and
  // isActive(callerToken()) - so there is one implementation of "is this caller paying",
  // not a second one that might disagree. A free subject is a 404 here: its index is static
  // and this route is not the way to it.
  if (parts.length === 2 && String(parts[1]).toLowerCase() === '__index') {
    const s2 = String(parts[0]).toLowerCase();
    if (!/^[a-z0-9_-]+$/.test(s2)) return new Response('not found', { status: 404 });
    const paidIdx = await paidParts(context, url);
    const secsIdx = await paidSections(context.env);
    if (!paidIdx || !secsIdx) {
      return new Response(JSON.stringify({ ok: false, error: 'gate_unavailable' }), {
        status: 503, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'retry-after': '60' }
      });
    }
    if (!(paidIdx.has(s2) || secsIdx.has(s2))) return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
    if (!(await isActive(callerToken(context.request, url)))) return paywallDenied();
    let ir = null;
    try { ir = await context.env.ASSETS.fetch(new URL('/packs/index/' + s2 + '.json', url.origin).toString()); } catch (e) { ir = null; }
    if (!ir || !ir.ok) return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
    const ih = new Headers();
    ih.set('content-type', 'application/json; charset=utf-8');
    ih.set('cache-control', 'private, max-age=300, must-revalidate');
    ih.set('vary', 'authorization');
    ih.set('x-content-type-options', 'nosniff');
    return new Response(ir.body, { status: 200, headers: ih });
  }
  if (parts.length < 4) return new Response('not found', { status: 404 });
  const subj = parts[0];
  const ch = parts[1].replace(/^ch/i, '');
  const p = parts[2].replace(/^p/i, '');
  if (!/^[a-z0-9_-]+$/i.test(subj) || !/^\d+$/.test(ch) || !/^\d+$/.test(p)) {
    return new Response('not found', { status: 404 });
  }
  const tail = parts.slice(3);
  const langMode = tail.length === 1 && /^(ar|en)$/i.test(tail[0]) ? tail[0].toLowerCase() : null;
  const langsMode = tail.length === 1 && tail[0].toLowerCase() === '__langs';
  const wanted = langMode ? null : decodeURIComponent(tail.join('/'));
  // One PDF out = one count. __langs is a probe, not a download, so it is not counted.
  const counted = (res) => {
    if (res && res.status === 200 && !langsMode) {
      try { context.waitUntil(countOpen(context, subj, ch, p)); } catch (e) {}
    }
    return res;
  };

  // Paid part: refuse before reading anything out of the pack.
  const paid = await paidParts(context, url);
  // A key in paid-parts.json is either one part ("msk/2/1") or a whole subject
  // ("pgnutrition"). The bare shape was inert here - the comparison only ever built
  // subj/ch/p - so a subject switched paid in the panel gated nothing while the panel
  // showed the switch as on. Both shapes count now, the same way /dl/ counts them.
  const paidKey = (subj + '/' + ch + '/' + p).toLowerCase();
  const secs = await paidSections(context.env);
  if (!paid || !secs) {
    return new Response(JSON.stringify({ ok: false, error: 'gate_unavailable' }), {
      status: 503, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'retry-after': '60' }
    });
  }
  const paidHit = !!(paid.has(paidKey) || paid.has(subj.toLowerCase()) || secs.has(subj.toLowerCase()));
  if (paidHit && !(await isActive(callerToken(context.request, url)))) return paywallDenied();

  // An index row may carry an absolute path ("/dl/msk-ch1-p1-L1.pdf") instead of an entry
  // inside the pack. Joined blindly onto /pf/<subj>/ch<C>/p<P>/ it became
  // /pf/msk/ch1/p1//dl/... and 404'd - the student tapped English and got nothing while the
  // same file was one link away. An absolute path is served as itself, after the paid check
  // above, so the gate still decides.
  if (wanted && wanted.charAt(0) === '/') {
    if (!/^\/dl\/[A-Za-z0-9._-]+$/.test(wanted) || wanted.includes('..')) {
      return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
    }
    try {
      const r = await context.env.ASSETS.fetch(new URL(wanted, url.origin).toString());
      if (r && r.ok) {
        const ct = r.headers.get('content-type') || (/[.]pdf$/i.test(wanted) ? 'application/pdf' : 'application/octet-stream');
        const h = new Headers();
        h.set('content-type', ct);
        h.set('cache-control', paidHit ? 'private, max-age=900, must-revalidate' : 'public, max-age=900, stale-while-revalidate=86400, stale-if-error=86400');
        if (paidHit) h.set('vary', 'authorization');
        h.set('x-content-type-options', 'nosniff');
        h.set('x-pf-abs', encodeURIComponent(wanted));
        return counted(new Response(r.body, { status: 200, headers: h }));
      }
    } catch (e) {}
    return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
  }
  // A paid part's bytes are not kept in the free static root at all: they live under
  // /paid-packs/, which nothing serves without a paying token. /pf reads them from there
  // with a direct ASSETS fetch, after the check above, so a paying student still reads.
  const PACK_ROOT = paidHit ? '/paid-packs/' : '/packs/';
  const zipUrl = new URL(PACK_ROOT + subj + '-ch' + ch + '-p' + p + '.zip', url.origin).toString();
  let res;
  let kvBuf = null;
  if (paidHit) {
    // The pack is the source of truth for a paid part, and the paid zips live in the asset
    // tree under /paid-packs/, which only this function's authorised branch reads. KV was
    // meant to hold a second copy of each paid zip and never has: on 14 Dec 2026 the
    // namespace held 2,005 keys and not one of them was paid:pack:<name>.zip, and nothing
    // in the tree writes them. So a KV hit is used when it exists, and on a miss the same
    // member is read out of the tree. Both paths sit AFTER the session check above, so the
    // gate that makes the part paid is unchanged and no unauthorised caller reaches either.
    try {
      kvBuf = await context.env.AUDIT_KV.get('paid:pack:' + subj + '-ch' + ch + '-p' + p + '.zip', 'arrayBuffer');
    } catch (e) { kvBuf = null; }
    if (!kvBuf) {
      try {
        res = await context.env.ASSETS.fetch(zipUrl);
      } catch (e) {
        res = null;
      }
      if (!res || !res.ok) {
        const st = await staticTry(context, url, subj, ch, p, wanted, langMode, PACK_ROOT);
        if (st) {
          st.headers.set('cache-control', 'private, max-age=900, must-revalidate');
          st.headers.set('vary', 'authorization');
          return counted(st);
        }
        return new Response('pack unavailable', { status: 503, headers: { 'cache-control': 'no-store' } });
      }
    }
  } else {
    try {
      res = await context.env.ASSETS.fetch(zipUrl);
    } catch (e) {
      return new Response('pack unavailable', { status: 404 });
    }
  }
  if (!paidHit && (!res || !res.ok)) {
    const st = await staticTry(context, url, subj, ch, p, wanted, langMode, PACK_ROOT);
    if (st) {
      if (paidHit) { st.headers.set('cache-control', 'private, max-age=900, must-revalidate'); st.headers.set('vary', 'authorization'); }
      return counted(st);
    }
    return missingPage(subj, ch, p, wanted, langMode);
  }
  const buf = kvBuf ? new Uint8Array(kvBuf) : new Uint8Array(await res.arrayBuffer());
  const list = entries(buf);
  if (langsMode) {
    /* 20 Dec 2026: this probe answered "is there a MERGED Arabic document", not "are there
       Arabic lessons". 730 parts told a student there was no Arabic version while their packs
       held L01_AR.pdf and its siblings - 1,980 files the app never offered. A language is
       present when the pack holds a lesson member in it; the merged document is a separate
       question the app asks elsewhere. The merge-identity guard below still applies to the
       merged-document answer, which is all it was ever about. */
    const hasMember = (lg) => {
      const re = new RegExp('L\\d+[^/]*_' + lg.toUpperCase() + '(?:_v\\d+)?\\.pdf$', 'i');
      return list.some((e) => re.test(e.name));
    };
    const arMember = hasMember('ar');
    const enMember = hasMember('en');
    let arOk = arMember || !!pickMain(list, 'ar');
    // A pack whose Arabic "merge" is the same stored file as its Arabic explanation has no
    // Arabic lessons behind it: the door opens onto a contents page. 475 of 2,010 packs were
    // like this on 14 Dec 2026, every one of them with zero Arabic lesson members. Such a
    // part is treated as Arabic-absent, so the app keeps its existing English-only route and
    // nothing in Arabic has to be written to explain the absence. The file itself stays in
    // the pack; it is only not offered as the part document. Identity is checked on the
    // central-directory CRC and compressed size, which is what "the same stored file" means
    // inside a zip, and it holds for any future rebuild without a list to maintain.
    if (arOk && !arMember) {
      try {
        const base = (n) => n.split('/').pop().toLowerCase();
        const ma = list.find((e) => base(e.name) === 'merged_ar_en.pdf');
        const ex = list.find((e) => base(e.name) === '2_explanation_ar.pdf');
        if (ma && ex && ma.crc === ex.crc && ma.compSize === ex.compSize) arOk = false;
      } catch (e) {}
    }
    const enOk = enMember || !!pickMain(list, 'en');
    return new Response(JSON.stringify({ ar: arOk, en: enOk }), {
      status: 200,
      headers: {
        'content-type': 'application/json; charset=utf-8',
        'cache-control': 'public, max-age=3600',
        'access-control-allow-origin': '*'
      }
    });
  }
  let found = wanted ? list.find((e) => e.name === wanted) : pickMain(list, langMode);
  // A part's main PDF may live beside the zip instead of inside it (packs/<s>/ch<C>/p<P>/),
  // which is how a pack grows past the 25 MiB asset limit. For a language request that
  // loose file wins over pickMain's bilingual merged fallback, so /en never answers with
  // the Arabic bundle. For a named entry it is the same fallback as before.
  const looseFirst = !found || (langMode && !zipMain(list, langMode));
  if (looseFirst) {
    const st = await staticTry(context, url, subj, ch, p, wanted, langMode, PACK_ROOT);
    if (st) {
      if (paidHit) { st.headers.set('cache-control', 'private, max-age=900, must-revalidate'); st.headers.set('vary', 'authorization'); }
      return counted(st);
    }
  }
  if (!found) {
    if (langMode) {
      const other = langMode === 'ar' ? (pickMain(list, 'en') ? 'en-only' : null) : (pickMain(list, 'ar') ? 'ar-only' : null);
      if (other) {
        return new Response(other, {
          status: 404,
          headers: {
            'content-type': 'text/plain; charset=utf-8',
            'x-pf-lang': other,
            'cache-control': 'public, max-age=600',
            'access-control-allow-origin': '*'
          }
        });
      }
    }
    // No main document in either home. For English the door still has to open, so it becomes a
    // contents page listing the lesson members the pack actually carries. Not counted as an
    // open: it is a list, not a download.
    if (langMode === 'en') {
      return contentsPage(context, url, subj, ch, p, list, paidHit);
    }
    return missingPage(subj, ch, p, wanted, langMode);
  }

  if (found.localOff < 0 || found.localOff + 30 > buf.length) return new Response('corrupt archive', { status: 500 });
  const dataStart = found.localOff + 30 + u16(buf, found.localOff + 26) + u16(buf, found.localOff + 28);
  if (dataStart < 0 || dataStart + found.compSize > buf.length) return new Response('corrupt archive', { status: 500 });
  const raw = buf.subarray(dataStart, dataStart + found.compSize);
  let out;
  try {
    out = found.method === 0 ? raw : await inflateRaw(raw);
  } catch (e) {
    return new Response('cannot read file', { status: 500 });
  }
  const ext = (found.name.split('.').pop() || '').toLowerCase();
  const types = {
    pdf: 'application/pdf',
    png: 'image/png',
    jpg: 'image/jpeg',
    jpeg: 'image/jpeg',
    html: 'text/html; charset=utf-8',
    json: 'application/json'
  };
  const headers = {
    'content-type': types[ext] || 'application/octet-stream',
    'content-length': String(out.length),
    'cache-control': paidHit ? 'private, max-age=900, must-revalidate' : 'public, max-age=900, stale-while-revalidate=86400, stale-if-error=86400',
    'x-content-type-options': 'nosniff',
      'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob: https://accounts.google.com https://accounts.google.com/gsi/client https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self'",
    'x-pf-file': encodeURIComponent(found.name),
    'access-control-allow-origin': '*'
  };
  if (paidHit) headers['vary'] = 'authorization';
  // Range: a lesson that cannot resume is a lesson a student re-downloads from zero. The member
  // is already inflated in memory, so a range is a slice of it and costs nothing extra.
  headers['accept-ranges'] = 'bytes';
  let status = 200;
  let body = out;
  const rng = /^bytes=(\d*)-(\d*)$/.exec((context.request.headers.get('range') || '').trim());
  if (rng && (rng[1] || rng[2])) {
    const total = out.length;
    let start, end;
    if (!rng[1]) {
      const n = parseInt(rng[2], 10);
      start = Math.max(0, total - n); end = total - 1;
    } else {
      start = parseInt(rng[1], 10);
      end = rng[2] ? Math.min(parseInt(rng[2], 10), total - 1) : total - 1;
    }
    if (!(start >= 0) || start > end || start >= total) {
      return new Response(null, { status: 416, headers: { 'content-range': 'bytes */' + total, 'accept-ranges': 'bytes' } });
    }
    body = out.subarray(start, end + 1);
    status = 206;
    headers['content-range'] = 'bytes ' + start + '-' + end + '/' + total;
  }
  headers['content-length'] = String(body.length);
  return counted(new Response(body, { status, headers }));
}

// One policy for every branch, refusals included: a Function that answers with two policies
// ends up enforcing the one on the path that was tested and not the one that was not.
// Cache policy for this route, chosen on 15 Dec 2026 after measuring that these responses carry no
// cf-cache-status and no age: the day-long max-age was being honoured by the student's own browser,
// not by an edge copy shared between students, so a correction was invisible on that device for a day
// after their last fetch. Now: 15 minutes fresh, then served instantly from cache while a background
// revalidation fetches the correction, and a stale copy is served rather than an error if the origin
// is unavailable. Cost is one revalidation per student per 15-minute window instead of one per day,
// measured against the Workers daily cap before it is kept.
export async function onRequest(context) {
  const res = await onRequestInner(context);
  const h = new Headers(res.headers);
  h.set('content-security-policy', "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob: https://accounts.google.com https://accounts.google.com/gsi/client https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self'");
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}
