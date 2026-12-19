// The /dl/ folder is a flat file store for the app: per-lesson PDFs, subject-wide
// documents, nothing browsable. The directory listing answers 404; a named file is
// served to a caller entitled to it.
//
// Why this file exists at all: /dl/ used to hand every file to anyone who knew a name,
// with no session and no section check. A paid part's lessons are sitting in the same
// folder as the free study PDFs, so the folder itself cannot tell them apart. The index
// can: every lesson row carries its /dl/ name beside the part it belongs to, and
// tools/deploy/gen_dl_map.py turns that into data/dl-map.json at deploy time.
//
// The rule, in order:
//   1. No map, or an unreadable one -> fail closed. A gate that cannot tell what it is
//      serving does not serve.
//   2. Name not in the map -> fail closed (404). Every name the app links is in the map;
//      anything else is not a file this route is responsible for.
//   3. Name in the map, part not paid -> serve exactly as before, no call to the bot,
//      so free traffic stays anonymous and fast.
//   4. Name in the map, part paid -> serve only to a session the bot confirms as active.
//      A refusal is a 401 with words a student can act on, and every refusal is logged
//      with the name and the part so a paying student who is locked out can be found
//      later instead of argued about.
//
// Auth is the same channel /pf/ uses: `authorization: Bearer` first (what the app
// sends), `?token=` second (what a plain link can carry). Same known debt: a query
// token lands in logs and Referer.

const PAY_ME = 'https://medmaster-bot.mye-med.workers.dev/pay/me';
const PAY_CONFIG = 'https://medmaster-bot.mye-med.workers.dev/pay/config';
let PAID_SEC_CACHE = null;
const SUB_PAGE = '/sub';

let MAP_CACHE = null;   // { at: epoch ms, map: {name: key} }
let PAID_CACHE = null;  // { at: epoch ms, set: Set }
const TTL = 60000;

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
      headers: { accept: 'application/json', 'user-agent': 'mye-dl-gate', authorization: 'Bearer ' + token }
    });
    if (!r.ok) return false;
    const j = await r.json();
    return !!(j && j.ok && j.active === true);
  } catch (e) { return false; }
}

async function dlMap(env, url) {
  const now = Date.now();
  if (MAP_CACHE && now - MAP_CACHE.at < TTL) return MAP_CACHE.map;
  try {
    const r = await env.ASSETS.fetch(new URL('/data/dl-map.json', url.origin).toString());
    if (!r || !r.ok) return null;
    const j = await r.json();
    const map = (j && j.map) || null;
    if (!map || typeof map !== 'object') return null;
    MAP_CACHE = { at: now, map };
    return map;
  } catch (e) { return null; }
}

// The paid list lives in the deploy tree, exactly as /pf/ reads it. A key is either a
// whole part ("msk/2/1") or a whole subject ("pgnutrition"); both count here, because
// paid-parts.json itself uses both shapes.
async function paidParts(env, url) {
  const now = Date.now();
  if (PAID_CACHE && now - PAID_CACHE.at < TTL) return PAID_CACHE.set;
  try {
    const r = await env.ASSETS.fetch(new URL('/data/paid-parts.json', url.origin).toString());
    if (!r || !r.ok) return null;
    const j = await r.json();
    const parts = Array.isArray(j && j.parts) ? j.parts : [];
    const set = new Set(parts.map((s) => String(s).toLowerCase()));
    PAID_CACHE = { at: now, set };
    return set;
  } catch (e) { return null; }
}

function isPaid(set, key) {
  if (!set) return false;
  const k = String(key).toLowerCase();
  if (set.has(k)) return true;
  const subj = k.split('/')[0];
  return !!subj && set.has(subj);
}

function deniedHtml(url) {
  const back = SUB_PAGE;
  return '<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<title>محتوى مدفوع — MYE_N</title>' +
    '<body style="font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif;background:#0e1512;color:#e8f0e9;margin:0;display:grid;place-items:center;min-height:100vh">' +
    '<div style="max-width:30rem;padding:2rem;text-align:center;line-height:1.9">' +
    '<h1 style="font-size:1.25rem;color:#c6ff00;margin:0 0 .75rem">الملف ده ضمن قسم مدفوع</h1>' +
    '<p style="margin:0 0 1rem">سجّل دخول بحسابك المفعّل وافتح الملف من داخل التطبيق، أو اشترك من صفحة الاشتراك.</p>' +
    '<p style="margin:0"><a href="' + back + '" style="display:inline-block;background:#c6ff00;color:#0e1512;padding:.7rem 1.4rem;border-radius:.6rem;text-decoration:none;font-weight:700">صفحة الاشتراك</a></p>' +
    '<p style="margin:1.25rem 0 0;font-size:.85rem;opacity:.7">لو أنت مشترك بالفعل، افتح الملف من التطبيق بعد تسجيل الدخول.</p>' +
    '</div></body></html>';
}

function denied(request) {
  const wantsHtml = /text\/html/i.test(request.headers.get('accept') || '');
  const headers = {
    'cache-control': 'no-store',
    'www-authenticate': 'Bearer',
  };
  if (wantsHtml) {
    headers['content-type'] = 'text/html; charset=utf-8';
    return new Response(deniedHtml(new URL(request.url)), { status: 401, headers });
  }
  headers['content-type'] = 'application/json; charset=utf-8';
  return new Response(JSON.stringify({
    ok: false,
    error: 'paid',
    msg: 'الملف ده ضمن قسم مدفوع. سجّل دخول بحسابك المفعّل وافتح الملف من التطبيق، أو اشترك من صفحة الاشتراك.',
    subscribe: SUB_PAGE
  }), { status: 401, headers });
}

// Best-effort: a refusal must never depend on the log succeeding, and the file must
// never be delayed by it. Counters plus a short rolling list of the last refusals.
function logDeny(context, name, part) {
  /* Observability must not cost the budget the paid content needs. This used to do two KV
     writes per refusal (a daily counter and a rolling list) in the same namespace that holds
     the paid bytes, so every expired session competed with the content it was refusing. On
     15 Dec the account hit its KV daily write limit and the gate could not have stored a
     single paid file. Refusals now go to the runtime log only: still visible in the log
     stream and in `wrangler pages deployment tail`, and they cost nothing. */
  try {
    console.log(JSON.stringify({ ev: 'dl401', ts: new Date().toISOString(),
      name: String(name).slice(0, 120), part: String(part).slice(0, 60) }));
  } catch (e) { /* a refusal must never depend on the log */ }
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
    if (!r || !r.ok) return null;
    const j = await r.json();
    const list = Array.isArray(j && j.paid) ? j.paid : [];
    const set = new Set(list.map(sectionSubject).filter(Boolean));
    PAID_SEC_CACHE = { at: now, set };
    return set;
  } catch (e) { return null; }
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const name = url.pathname.replace(/^\/dl\/?/, '');
  if (name === '' || /^index\.html?$/i.test(name) || name.indexOf('/') >= 0 || name.indexOf('\\') >= 0 || name.indexOf('..') >= 0) {
    return new Response('Not found', {
      status: 404,
      headers: { 'content-type': 'text/plain;charset=UTF-8', 'x-robots-tag': 'noindex, nofollow', 'cache-control': 'no-store' }
    });
  }

  const map = await dlMap(env, url);
  if (!map) {
    return new Response(JSON.stringify({
      ok: false, error: 'gate_unavailable',
      msg: 'خدمة الملفات مش متاحة دلوقتي. جرّب تاني بعد شوية.'
    }), {
      status: 503,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'retry-after': '60' }
    });
  }

  // Superseded names resolve BEFORE the map lookup: they are not rows in the map and never
  // will be, so a map miss must not 404 them. Both redirect to a NAME, and the client
  // re-requests it, so every rule below still runs on the request that serves bytes.
  // Superseded /dl/ lesson names: the door once carried the same lesson under two numberings.
  const DLALIAS = {
    'msk-ch1-p3-L27.pdf': 'msk-ch1-p3-L9.pdf',
  };
  if (DLALIAS[name]) {
    return new Response(null, {
      status: 308,
      headers: { location: '/dl/' + encodeURIComponent(DLALIAS[name]), 'cache-control': 'public, max-age=300', 'x-robots-tag': 'noindex, nofollow' },
    });
  }

  const ALIAS = {
    'MYE-pharm-ch1-v2.pdf': ['pharm', 1],
    'MYE-pharm-ch1-v3.pdf': ['pharm', 1],
    'MYE-pharm-ch1-v4.pdf': ['pharm', 1],
    'MYE-pharm-ch2.pdf': ['pharm', 2],
    'PAT-ch1-Cell-Injury-and-Cell-Death.pdf': ['pat', 1],
    'PAT-ch3-Neoplasia.pdf': ['pat', 3],
    'PAT-ch4-Haemodynamic-Disorders.pdf': ['pat', 4],
  };
  if (ALIAS[name]) {
    try {
      const [asub, achn] = ALIAS[name];
      const br = await env.ASSETS.fetch(new URL('/notes/books.json', url.origin).toString());
      if (br.ok) {
        const bj = await br.json();
        const sj = (bj.subjects || []).find((x) => String(x.id) === asub);
        const ch = sj && (sj.chapters || []).find((c) => +c.n === +achn);
        const cur = ch && ch.f ? String(ch.f).split('/').pop() : '';
        if (cur && cur !== name) {
          return new Response(null, {
            status: 308,
            headers: { location: '/notes/' + encodeURIComponent(cur), 'cache-control': 'public, max-age=300', 'x-robots-tag': 'noindex, nofollow' },
          });
        }
      }
    } catch (e) { /* fall through: an unreadable catalogue must not break a download */ }
  }

  const part = map[name];
  if (!part) {
    /* 19 Dec 2026: /notes redirects superseded chapter names and /dl 404'd on the same names, so a
       student holding an old /dl link was told "not found" instead of being given the book. On a
       map miss, resolve the chapter through books.json with any -vN suffix stripped and 308 to the
       current name. Nothing is served on this pass, so the paid check runs on the re-request,
       exactly as the ALIAS redirect above does. A failed lookup falls through to the 404. */
    try {
      const br = await env.ASSETS.fetch(new URL('/notes/books.json', url.origin).toString());
      if (br.ok) {
        const bj = await br.json();
        const strip = (x) => String(x).replace(/-v\d+(\.pdf)$/i, '$1').toLowerCase();
        const want = strip(name);
        for (const s of (bj.subjects || [])) {
          for (const c of (s.chapters || [])) {
            const cur = c && c.f ? String(c.f).split('/').pop() : '';
            if (cur && cur !== name && strip(cur) === want) {
              return new Response(null, {
                status: 308,
                headers: { location: '/notes/' + encodeURIComponent(cur), 'cache-control': 'public, max-age=300', 'x-robots-tag': 'noindex, nofollow' },
              });
            }
          }
        }
      }
    } catch (e) { /* fall through to the 404: an unreadable catalogue must not invent a redirect */ }
    return new Response('Not found', {
      status: 404,
      headers: { 'content-type': 'text/plain;charset=UTF-8', 'x-robots-tag': 'noindex, nofollow', 'cache-control': 'no-store' }
    });
  }

  const paidSet = await paidParts(env, url);
  const secs = await paidSections(env);
  if (!paidSet && !secs) {
    return new Response(JSON.stringify({ ok: false, error: 'gate_unavailable' }), {
      status: 503, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'retry-after': '60' }
    });
  }
  const paidHit = isPaid(paidSet, part) ||
    !!(secs && secs.has(String(part).split('/')[0].toLowerCase()));
  if (paidHit) {
    const ok = await isActive(callerToken(request, url));
    if (!ok) {
      logDeny(context, name, part);
      return denied(request);
    }
  }

  // A superseded name is a redirect, not a second copy. The map authorises a NAME for a
  // subject and the bytes come from dl/<name>, so the map cannot say "old name, current
  // bytes"; a student following an old link keeps the old build otherwise. The target is
  // resolved at request time from notes/books.json - the catalogue of record - so when a
  // chapter moves from v3 to v4 the redirect follows it instead of becoming the next stale
  // name. It sits AFTER the paid check on purpose: a caller who is refused never learns the
  // current name. A failed lookup falls through to the normal path, never to a redirect.
  // ONE OBJECT, MANY NAMES. Every notes chapter is served from notes/. The dl/ folder held a
  // second copy that a republish never touched, and ten chapters diverged because of it: a
  // student following a dl/ link read a book of a different length than the catalogue described.
  // So a name the catalogue of record lists under notes/ is redirected there, after the paid
  // check, and dl/ stops holding a copy anybody reads.
  try {
    const nr = await env.ASSETS.fetch(new URL('/notes/books.json', url.origin).toString());
    if (nr.ok) {
      const nb = await nr.json();
      let isNotes = false;
      for (const s of (nb.subjects || [])) {
        for (const c of (s.chapters || [])) {
          if (c && c.f && String(c.f).split('/').pop() === name) { isNotes = true; break; }
        }
        if (isNotes) break;
      }
      if (isNotes) {
        return new Response(null, {
          status: 308,
          headers: {
            location: '/notes/' + encodeURIComponent(name),
            'content-disposition': 'inline',
            'cache-control': 'no-store',
            'x-robots-tag': 'noindex, nofollow',
          },
        });
      }
    }
  } catch (e) { /* a failed lookup falls through to the normal path, never to a redirect */ }

  // Superseded names, resolved from the catalogue of record rather than from a hardcoded
  // target: the entry names the SUBJECT and CHAPTER, and the current file is whatever
  // books.json says for that chapter today. Move to v4 and this follows, with no edit here.
  // A paid file's bytes are not kept in the free tree: they live under /paid-packs/dl/,
  // which nothing serves without a paying token. This route reads them from there after the
  // check above, so a paying student still downloads, and a future route change or a listing
  // bug cannot hand the same bytes out from /dl/.
  // A paid lesson file is not a static asset either: it is one KV value, read only after the
  // session check above, so the same bytes are not reachable by asking the site for the file.
  let res;
  if (paidHit) {
    let kvBuf = null;
    try { kvBuf = await env.AUDIT_KV.get('paid:file:' + name, 'arrayBuffer'); } catch (e) { kvBuf = null; }
    if (kvBuf) {
      res = new Response(kvBuf, { status: 200, headers: { 'content-type': 'application/pdf' } });
    } else {
      // 16 Dec 2026: the KV copy the comment above describes has never existed - the namespace
      // holds no paid:file: key at all - so every paid download ended at the 500 below. The
      // bytes do live in the tree under /paid-packs/dl/, and this reads them from there AFTER
      // the session check above, the same way /pf/ reads a paid pack. env.ASSETS serves assets
      // and does not run Functions, so this fetch is the file itself and never re-enters the
      // gate; a caller without a valid session never reaches this line.
      try {
        res = await env.ASSETS.fetch(new URL('/paid-packs/dl/' + encodeURIComponent(name), url.origin).toString());
      } catch (e) {
        res = null;
      }
      // Second hop, 16 Dec 2026: 18 of the 51 paid names have no copy under /paid-packs/dl/
      // and all 18 are still in the /dl/ root, so the first hop alone turned those into the
      // 500 below - a paying student owed a file, told "we owe you a file". /dl/* is routed
      // through this function, so the root is only reachable past the session check above;
      // reading it here does not expose it, and this line runs only after isActive() passed.
      if (!res || !res.ok) {
        try {
          res = await env.ASSETS.fetch(new URL('/dl/' + encodeURIComponent(name), url.origin).toString());
        } catch (e) {
          res = null;
        }
      }
      if (!res) res = new Response('', { status: 404 });
    }
  } else {
    res = await env.ASSETS.fetch(request);
  }
  if (paidHit && (!res || !res.ok)) {
    /* A paying student asking for a file that is not there must never look like a locked part:
       401 means "buy it", this means "we owe you a file". Different status, a body that says
       which part and which row, and a log line, so this class of fault cannot hide behind a
       refusal again. */
    try { console.log(JSON.stringify({ t: 'dl_missing_paid', part, name, upstream: (res && res.status) || 0 })); } catch (e) {}
    return new Response('missing_file_behind_valid_session\npart=' + part + '\nfile=' + name + '\n',
      { status: 500, headers: { 'content-type': 'text/plain;charset=UTF-8', 'x-mye-missing': '1',
        'cache-control': 'no-store', 'x-dl-part': encodeURIComponent(part), 'x-robots-tag': 'noindex, nofollow' } });
  }
  if (!res || !res.ok) return res;
  const h = new Headers(res.headers);
  if (paidHit) {
    h.set('cache-control', 'private, max-age=86400');
    h.set('vary', 'authorization');
  } else if (!h.has('cache-control')) {
    h.set('cache-control', 'public, max-age=3600, must-revalidate');
  }
  h.set('x-content-type-options', 'nosniff');
  h.set('x-dl-part', encodeURIComponent(part));
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}
