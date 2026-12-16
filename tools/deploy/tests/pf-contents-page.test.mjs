import fs from 'node:fs';
const mod = await import('/tmp/msk22/functions/pf/[[path]].js');
const zipNo = fs.readFileSync('/tmp/src/tools/deploy/tests/fixture-nomerged.zip');
const zipYes = fs.readFileSync('/tmp/src/tools/deploy/tests/fixture-withm-merged.zip');
function env(zip) {
  return {
    AUDIT_KV: { get: async () => null, put: async () => ({}) },
    ASSETS: {
      fetch: async (u) => {
        const s = typeof u === 'string' ? u : u.toString();
        if (s.includes('/data/paid-parts.json')) return new Response(JSON.stringify({ parts: [] }), { status: 200, headers: { 'content-type': 'application/json' } });
        if (s.includes('/packs/probe-ch1-p1.zip')) return new Response(zip, { status: 200, headers: { 'content-type': 'application/zip' } });
        return new Response('not found', { status: 404 });
      },
    },
  };
}
globalThis.fetch = async () => new Response('{}', { status: 500 });
async function run(zip, label) {
  const req = new Request('https://mye-med.pages.dev/pf/probe/ch1/p1/en');
  const ctx = { request: req, env: env(zip), waitUntil: () => {}, next: async () => new Response('x') };
  const res = await mod.onRequest(ctx);
  const ct = res.headers.get('content-type') || '';
  const body = ct.includes('text/html') ? await res.text() : '';
  console.log(label, '| status', res.status, '| ct', ct, '| x-pf-contents', res.headers.get('x-pf-contents'), '| bytes', res.headers.get('content-length') || (body.length || 'stream'));
  if (body) {
    const links = [...body.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
    console.log('   links:', links);
  } else {
    console.log('   body starts:', (await res.arrayBuffer()).byteLength, 'bytes, not html');
  }
}
await run(zipNo, 'NO merged anywhere');
await run(zipYes, 'merged present');
