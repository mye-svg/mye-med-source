// Server-to-server call to the site's /ctl-lib/* (library index, library PDFs, pack zips).
// Signed with AUDIT_PROXY_KEY, which this project and the site already both hold (the panel already sends it
// to /tools-audit), so no secret is copied anywhere and the key itself never travels over the wire.
// Signature = HMAC-SHA256(key, ts + "\n" + path), valid 5 minutes, bound to that one path.
const enc = new TextEncoder();
const SITE = 'https://mye-med.pages.dev';
function b64u(u) { let s = ''; for (const x of u) s += String.fromCharCode(x); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '') }
export async function ctlGet(env, path, accept) {
  const k = env && env.AUDIT_PROXY_KEY;
  if (!k) return new Response(JSON.stringify({ ok: false, error: 'AUDIT_PROXY_KEY missing' }), { status: 503, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
  const site = (env && env.CTL_SITE) || SITE;
  const ts = String(Date.now());
  const key = await crypto.subtle.importKey('raw', enc.encode(k), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sig = b64u(new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(ts + '\n' + path))));
  return fetch(site + path, { method: 'GET', headers: { 'x-ctl-ts': ts, 'x-ctl-sig': sig, accept: accept || '*/*' } });
}
