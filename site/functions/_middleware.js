// Security headers for every response that comes out of a Pages Function.
// Pages does not apply _headers to function-generated responses, so "/" and the
// /apk, /exe, /lv, /pf proxies were going out bare.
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
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}
