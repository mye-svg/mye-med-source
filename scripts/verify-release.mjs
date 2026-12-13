#!/usr/bin/env node
// Verify a published release the way the app does, from the public site only.
//
// The app refuses a manifest whose signature does not verify (main.js signedManifest():
// version.json bytes + version.json.sig against version.json.pub, and the RSA pair as a
// second check). This runs the same checks from outside, and pins the two public keys by
// their SPKI fingerprint so a swapped key is a failure, not a pass.
//
//   node scripts/verify-release.mjs                       # check the live site
//   node scripts/verify-release.mjs --base http://localhost:8788
//   node scripts/verify-release.mjs --allow-any-key        # key pinning off (diagnosis only)
import crypto from 'node:crypto';

const ED_PIN = '209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7';
const RSA_PIN = '27df86af73ebd9a0ac1f674814212d07773d9668e6d419b9fab59154c80d6159';

const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf('--' + n); return i >= 0 ? args[i + 1] : d; };
const flag = (n) => args.includes('--' + n);
const base = (opt('base', 'https://mye-med.pages.dev')).replace(/\/$/, '');
const allowAnyKey = flag('allow-any-key');

const get = async (p) => {
  const r = await fetch(base + p + '?t=' + Date.now(), { cache: 'no-store' });
  if (!r.ok) throw new Error(p + ' answered ' + r.status);
  return Buffer.from(await r.arrayBuffer());
};
const pin = (pem) => crypto.createHash('sha256').update(crypto.createPublicKey(pem).export({ type: 'spki', format: 'der' })).digest('hex');

let failed = 0;
const check = (ok, label, detail = '') => {
  console.log((ok ? 'PASS  ' : 'FAIL  ') + label + (detail ? '  (' + detail + ')' : ''));
  if (!ok) failed++;
};

try {
  const bytes = await get('/version.json');
  const man = JSON.parse(bytes.toString('utf8'));
  console.log('manifest: version ' + man.version + ', winver ' + man.winver + ', androidver ' + man.androidver);
  console.log('sha256(version.json) = ' + crypto.createHash('sha256').update(bytes).digest('hex'));

  for (const [label, sigPath, pubPath, alg, wantPin] of [
    ['ed25519', '/version.json.sig', '/version.json.pub', null, ED_PIN],
    ['rsa', '/version.json.rsa.sig', '/version.json.rsa.pub', 'sha256', RSA_PIN],
  ]) {
    let sig, pem;
    try { sig = await get(sigPath); pem = await get(pubPath); }
    catch (e) { check(false, label + ': signature files present', e.message); continue; }
    const got = pin(pem.toString('utf8'));
    check(allowAnyKey || got === wantPin, label + ': public key is the pinned one', got.slice(0, 16) + '…');
    let ok = false;
    try {
      const key = crypto.createPublicKey(pem.toString('utf8'));
      ok = alg ? crypto.verify(alg, bytes, key, sig) : crypto.verify(null, bytes, key, sig);
    } catch (e) { ok = false; }
    check(ok, label + ': signature verifies over the exact manifest bytes');
  }

  // A tampered manifest must not verify: flip one byte and re-check the ed25519 signature.
  const tampered = Buffer.from(bytes); tampered[Math.max(0, tampered.indexOf(0x22))] ^= 0x01;
  const edPub = crypto.createPublicKey((await get('/version.json.pub')).toString('utf8'));
  const edSig = await get('/version.json.sig');
  check(!crypto.verify(null, tampered, edPub, edSig), 'tampered manifest is rejected');

  const want = { winSha256: man.winSha256, apkSha256: man.apkSha256 };
  for (const [urlKey, hashKey] of [['exe', 'winSha256'], ['apk', 'apkSha256']]) {
    if (!man[urlKey]) continue;
    const url = man[urlKey].replace(/^https?:\/\/[^/]+/, base);
    try {
      const r = await fetch(url, { headers: { 'user-agent': 'mye-verify-release' } });
      if (!r.ok) { check(false, urlKey + ' is downloadable', 'HTTP ' + r.status); continue; }
      const h = crypto.createHash('sha256');
      let n = 0;
      for await (const chunk of r.body) { h.update(chunk); n += chunk.length; }
      check(h.digest('hex') === String(man[hashKey]).toLowerCase(), urlKey + ' sha256 matches the manifest', n + ' bytes');
    } catch (e) { check(false, urlKey + ' is downloadable', e.message.slice(0, 60)); }
  }
} catch (e) {
  check(false, 'release readable', e.message.slice(0, 80));
}
console.log(failed ? 'RELEASE VERIFY FAILED: ' + failed + ' check(s)' : 'RELEASE VERIFIED: manifest signature, pinned keys and artifact hashes');
process.exit(failed ? 1 : 0);
