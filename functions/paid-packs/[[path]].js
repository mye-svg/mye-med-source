// Paid content packs. Everything under /paid-packs/ is served only to a caller the bot
// worker confirms as active; everything else under /packs/ is static and untouched by
// this file (the route is /paid-packs/*, so free pack traffic never enters a function).
//
// Why a path and not a list of files: a list of exceptions gets forgotten. A pack that
// is published under /packs/paid/ is gated because of where it lives, so a new paid pack
// can never be exposed by someone forgetting to add it to a list.
//
// Why not /packs/paid/: _routes.json excludes /packs/* from Functions to keep free pack
// traffic purely static, and Pages routes cannot carve an exception inside an excluded
// splat (wrangler rejects overlapping rules). So the paid root sits outside /packs/.
//
// Auth: `Authorization: Bearer <token>` only. No `?token=`: a query token lands in server
// logs and in Referer, which is the debt the /pf gate already carries and this one does not.
//
// A part that is not under /packs/paid/ is not affected by any of this: /data/paid-parts.json
// is read by the offline check (tools/index/check_paid_off_free_path.py) and by /pf, not here.

const PAY_ME = 'https://medmaster-bot.mye-med.workers.dev/pay/me';
const NAME_OK = /^[a-z0-9][a-z0-9._-]*$/i;

function bearer(request) {
  const h = (request.headers.get('authorization') || '').trim();
  const m = /^Bearer\s+(\S.*)$/i.exec(h);
  return m ? m[1].trim() : '';
}

async function isActive(token) {
  if (!token) return false;
  // The token travels as a header, not as ?token=: the bot's /pay/me reads only the
  // Authorization header, so the query form answered {"ok":false,"error":"auth"} for every
  // caller - a paying student included - and this route refused everyone while /pf, which
  // sends the header, let the same token through. Found by opening the paid zip with an
  // account that holds an entitlement: 401 with a valid token is the bug this fixes.
  try {
    const r = await fetch(PAY_ME, {
      headers: { accept: 'application/json', 'user-agent': 'mye-packs-gate', authorization: 'Bearer ' + token }
    });
    if (!r.ok) return false;
    const j = await r.json();
    return !!(j && j.ok && j.active === true);
  } catch (e) { return false; }
}

function denied() {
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

export async function onRequest(context) {
  const { request, params, env, next } = context;
  const url = new URL(request.url);
  const segs = Array.isArray(params.path) ? params.path : [params.path].filter(Boolean);

  // Deep paths must REACH THE GATE, not fall past it. The old limit of two segments answered
  // 404 for /paid-packs/lessons/<subject>/ch<N>/L1_EN.pdf, which then fell through to the static
  // layer - safe only while the static layer cannot find those files, and a leak the day a
  // deploy makes them findable. A malformed segment is still a 404; a well-formed deep path is
  // now refused by the session check like every other paid path.
  if (!segs.length || segs.length > 6 || !segs.every((s) => NAME_OK.test(s))) {
    return new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });
  }

  if (!(await isActive(bearer(request)))) return denied();

  // the caller is active: serve the file itself, with no directory listing and no cache
  // that could be shared between users
  const asset = await env.ASSETS.fetch(new URL('/paid-packs/' + segs.join('/'), url.origin).toString());
  if (!asset || !asset.ok) {
    // 16 Dec 2026: a valid session asking for a paid file that is not in the store was told
    // 404 "not found", which reads as "this never existed, stop asking". The caller has paid
    // and we owe them a file, so this answers the same way /pf/ does for the same condition:
    // 503, come back. A malformed name is still a 404 above - that one is the caller's.
    return new Response('pack unavailable\npath=' + segs.join('/') + '\n', {
      status: 503,
      headers: { 'content-type': 'text/plain;charset=UTF-8', 'cache-control': 'no-store',
        'retry-after': '60', 'x-robots-tag': 'noindex, nofollow' }
    });
  }
  const h = new Headers(asset.headers);
  h.set('cache-control', 'private, max-age=86400');
  h.set('vary', 'authorization');
  h.set('x-content-type-options', 'nosniff');
  return new Response(asset.body, { status: 200, headers: h });
}
