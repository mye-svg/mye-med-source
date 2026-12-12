#!/usr/bin/env node
// panel project: tools/check-live.mjs
// Post-deploy check and the single definition of "the panel is protected".
// Exits 0 only when the live panel carries every header and refuses a foreign-origin write.
// Exits 1 and prints what is wrong otherwise. The monitoring wake reads this, not a prose description.
//
//   node tools/check-live.mjs [url] [expectedPageMd5]
//   default url: https://mye-ctl-02372ecdc6cf.pages.dev

import { createHash } from 'node:crypto';

const BASE = (process.argv[2] || 'https://mye-ctl-02372ecdc6cf.pages.dev').replace(/\/$/, '');
const EXPECT_MD5 = process.argv[3] || '';
const fails = [];
const ok = [];

function check(name, cond, detail) {
  if (cond) ok.push(name); else fails.push(`${name}${detail ? ': ' + detail : ''}`);
}

const page = await fetch(BASE + '/', { redirect: 'manual' });
const h = page.headers;
const body = Buffer.from(await page.arrayBuffer());
const md5 = createHash('md5').update(body).digest('hex');

const csp = h.get('content-security-policy') || '';
check('CSP frame-ancestors none', /frame-ancestors\s+'none'/.test(csp), csp ? 'csp=' + csp.slice(0, 80) : 'no CSP');
check('X-Frame-Options DENY', (h.get('x-frame-options') || '').toUpperCase() === 'DENY', h.get('x-frame-options') || 'missing');
check('HSTS', !!h.get('strict-transport-security'));
check('nosniff', (h.get('x-content-type-options') || '').toLowerCase() === 'nosniff');
check('no wildcard ACAO', h.get('access-control-allow-origin') !== '*', 'ACAO=' + (h.get('access-control-allow-origin') || 'none'));

const foreign = await fetch(BASE + '/api/cfg', {
  method: 'POST',
  headers: { 'content-type': 'application/json', origin: 'https://evil.example' },
  body: '{}'
});
const fbody = await foreign.text();
check('foreign-origin write refused', foreign.status === 403 && fbody.includes('origin'),
  `status=${foreign.status} body=${fbody.slice(0, 60)}`);

if (EXPECT_MD5) check('panel page hash', md5 === EXPECT_MD5, `live=${md5} expected=${EXPECT_MD5}`);

console.log(`panel ${BASE}`);
console.log(`page md5 ${md5}`);
for (const o of ok) console.log('  ok   ' + o);
for (const f of fails) console.log('  FAIL ' + f);
if (fails.length) {
  console.error(`\n[panel-check] FAIL: ${fails.length} protection(s) missing on the live panel.`);
  process.exit(1);
}
console.log('\n[panel-check] PASS');
