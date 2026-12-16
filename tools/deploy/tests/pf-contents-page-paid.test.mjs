import fs from 'node:fs';
const mod = await import('/tmp/msk22/functions/pf/[[path]].js');
const zip = fs.readFileSync('/tmp/probe_nomerged.zip');
let payMe = { ok: true, active: false };
function env() {
  return {
    AUDIT_KV: { get: async () => null, put: async () => ({}) },
    ASSETS: {
      fetch: async (u) => {
        const s = typeof u === 'string' ? u : u.toString();
        if (s.includes('/data/paid-parts.json')) return new Response(JSON.stringify({ parts: ['probe/1/1'] }), { status: 200, headers: { 'content-type': 'application/json' } });
        if (s.includes('/packs/probe-ch1-p1.zip') || s.includes('/paid-packs/probe-ch1-p1.zip')) return new Response(zip, { status: 200, headers: { 'content-type': 'application/zip' } });
        return new Response('not found', { status: 404 });
      },
    },
  };
}
globalThis.fetch = async () => new Response(JSON.stringify(payMe), { status: 200, headers: { 'content-type': 'application/json' } });
async function run(label, headers) {
  const req = new Request('https://mye-med.pages.dev/pf/probe/ch1/p1/en', { headers });
  const res = await mod.onRequest({ request: req, env: env(), waitUntil: () => {} });
  const ct = res.headers.get('content-type') || '';
  const body = ct.includes('text/html') ? await res.text() : '';
  const links = body ? [...body.matchAll(/href="([^"]+)"/g)].map((m) => m[1]) : [];
  console.log(label, '| status', res.status, '| ct', ct, '| contents', res.headers.get('x-pf-contents'), '| links', links.length, links.join(' '));
}
payMe = { ok: true, active: false };
await run('PAID no session      ', {});
payMe = { ok: true, active: true };
await run('PAID valid session   ', { authorization: 'Bearer test-token' });
payMe = { ok: true, active: false };
await run('PAID invalid session ', { authorization: 'Bearer wrong-token' });
