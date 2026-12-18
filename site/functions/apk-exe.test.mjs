// node --test functions/apk-exe.test.mjs
// Proves the 18 Dec 2026 fixes: a bare /apk and a bare /exe answer with the current build
// instead of 400 "bad", a bad name is a plain 404, and no response carries x-apk-diag.
import test from 'node:test';
import assert from 'node:assert';
import { onRequest as apk } from './apk/[[path]].js';
import { onRequest as exe } from './exe/[[path]].js';

const VJ = {
  apk: 'https://mye-med.pages.dev/apk/mye-med-android-9.0.93.apk',
  exe: 'https://mye-med.pages.dev/exe/mye-med-windows-setup-9.0.86.exe'
};

function assets() {
  return { fetch: async () => new Response(JSON.stringify(VJ), { status: 200, headers: { 'content-type': 'application/json' } }) };
}

function stubFetch(seen) {
  return async (url) => {
    seen.push(String(url));
    if (String(url).includes('/releases/tags/')) {
      const tag = String(url).split('/tags/')[1];
      const name = tag.includes('9.0.93') ? 'mye-med-android-9.0.93.apk' : 'mye-med-windows-setup-9.0.86.exe';
      return new Response(JSON.stringify({ assets: [{ name, id: 42 }] }), { status: 200 });
    }
    if (String(url).includes('/releases/assets/')) {
      return new Response(null, { status: 302, headers: { location: 'https://cdn.example/asset' } });
    }
    return new Response('BYTES', { status: 200, headers: { 'content-length': '5' } });
  };
}

test('bare /apk serves the build version.json points at, with no diagnostic header', async () => {
  const seen = [];
  globalThis.fetch = stubFetch(seen);
  const r = await apk({ request: new Request('https://mye-med.pages.dev/apk'), env: { ASSETS: assets(), GH_MEDIA_TOKEN: 't' } });
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('x-apk-diag'), null);
  assert.match(r.headers.get('content-disposition'), /mye-med-android-9\.0\.93\.apk/);
  assert.ok(seen.some(u => u.includes('android-v9.0.93')), 'looked in the android tag first');
});

test('bare /exe serves the installer version.json points at', async () => {
  const seen = [];
  globalThis.fetch = stubFetch(seen);
  const r = await exe({ request: new Request('https://mye-med.pages.dev/exe'), env: { ASSETS: assets(), GH_MEDIA_TOKEN: 't' } });
  assert.equal(r.status, 200);
  assert.match(r.headers.get('content-disposition') || '', /mye-med-windows-setup-9\.0\.86\.exe/);
});

test('a name that is not a plain filename is a plain 404, not 400 bad', async () => {
  globalThis.fetch = stubFetch([]);
  const r = await apk({ request: new Request('https://mye-med.pages.dev/apk/%2E%2E%2Fx'), env: { ASSETS: assets() } });
  assert.equal(r.status, 404);
  assert.equal(await r.text(), 'not found');
});
