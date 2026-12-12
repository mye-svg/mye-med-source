// panel project: functions/_middleware.js
// One definition of the panel's protection. Must live in the source the deploy is built from,
// not in a deployed artifact: a redeploy from source without this file wipes it (happened 12 Dec 16:50).

const CSRF_COOKIE = 'mye_csrf';
const CSRF_HEADER = 'x-mye-csrf';

function secure(h) {
  h.set('Strict-Transport-Security', 'max-age=31536000; includeSubDomains');
  h.set('X-Content-Type-Options', 'nosniff');
  h.set('Referrer-Policy', 'no-referrer');
  h.set('X-Frame-Options', 'DENY');
  h.set('Content-Security-Policy',
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
  h.set('Permissions-Policy', 'geolocation=(), camera=(), microphone=()');
  h.delete('Access-Control-Allow-Origin');
  return h;
}

function json(status, body) {
  return new Response(JSON.stringify(body), { status, headers: secure(new Headers({ 'content-type': 'application/json' })) });
}

export async function onRequest(context) {
  const { request } = context;
  const url = new URL(request.url);
  const method = request.method.toUpperCase();
  const mutating = method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS';

  if (mutating) {
    // 1. same-origin only. No Origin header is accepted (curl/agents), a foreign one is not.
    const origin = request.headers.get('Origin');
    if (origin && origin !== url.origin) return json(403, { ok: false, error: 'origin' });

    // 2. csrf token, double-submit. Login is exempt: there is no session yet to abuse.
    if (url.pathname !== '/api/login') {
      const cookie = request.headers.get('Cookie') || '';
      const m = cookie.match(new RegExp('(?:^|;\\s*)' + CSRF_COOKIE + '=([^;]+)'));
      const token = request.headers.get(CSRF_HEADER) || '';
      if (!m || !token || m[1] !== token) return json(403, { ok: false, error: 'csrf' });
    }
  }

  const res = await context.next();
  const h = secure(new Headers(res.headers));
  const ct = h.get('content-type') || '';
  const hasTok = (request.headers.get('Cookie') || '').includes(CSRF_COOKIE + '=');
  if (ct.includes('text/html') && !hasTok) {
    h.append('Set-Cookie', `${CSRF_COOKIE}=${crypto.randomUUID()}; Path=/; Secure; SameSite=Strict; Max-Age=604800`);
  }
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}
