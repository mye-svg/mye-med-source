// Security headers for every response that comes out of a Pages Function.
// Pages does not apply _headers to function-generated responses, so "/" and the
// /apk, /exe, /lv, /pf proxies were going out bare.
// 15 Dec 2026: a Functions-only restore. The account lost every pages-worker on 14 Dec, and two
// restores were no-ops because the bundle was byte-identical. This constant is the bundle's identity:
// it changes the uploaded bytes AND is sent on every Function response as x-mye-functions, so the
// restore can be proved from outside with one curl instead of being assumed.
// 19 Dec 2026: gha.js now accepts ?token= (a media element cannot send Authorization), so the
// bundle identity moves with it - the header is how the lane tells a new bundle from a stale one.
const MYE_FUNCTIONS_BUILD = '2026-12-19-gha-token';
const H = {
  "strict-transport-security": "max-age=31536000; includeSubDomains",
  "x-content-type-options": "nosniff",
  "referrer-policy": "strict-origin-when-cross-origin",
  "permissions-policy": "geolocation=(self), camera=(), microphone=(self), payment=(self)",
  "content-security-policy": "default-src 'self' https: data: blob:; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https: blob:; style-src 'self' 'unsafe-inline' https:; img-src 'self' https: data: blob:; media-src 'self' https: blob: data:; connect-src 'self' https: wss: blob: data:; frame-ancestors 'self' capacitor: ionic: http://127.0.0.1:* http://localhost:* https://localhost http://localhost https://appassets.androidplatform.net file:; object-src 'none'; base-uri 'self'; form-action 'self'",
};
export async function onRequest({ request, next }) {
  const res = await next();
  const h = new Headers(res.headers);
  for (const k in H) if (!h.has(k)) h.set(k, H[k]);
  h.set("x-mye-functions", MYE_FUNCTIONS_BUILD);
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}

// 14 Dec 2026: touched to force a new Functions bundle. The Pages worker was missing from the
// account and byte-identical bundles were a no-op upload, so two restores left it deleted.
