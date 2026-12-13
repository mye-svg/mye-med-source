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

// The key the packaged app pins in UPDATE_PUBKEY_SPKI (desktop/shipped-9.0.43/main.js).
// This is the client's own truth: a manifest is accepted iff it verifies under THIS key.
// The .pub files on the site are what other verifiers read, so they are checked
// separately - a stale .pub does not stop the app, but it does break every outside check.
const APP_ED_SPKI_B64 = 'MCowBQYDK2VwAyEAOx0XoHQYzbRJt6oFAraBUhkaeFLk0oV0ZwZwMutQtY8=';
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

  // 1. The check the app itself performs: signature over the exact bytes, app's key.
  const appKey = crypto.createPublicKey({ key: Buffer.from(APP_ED_SPKI_B64, 'base64'), format: 'der', type: 'spki' });
  const edSigB64 = (await get('/version.json.sig')).toString('utf8');
  const edSig = Buffer.from(edSigB64.replace(/\s+/g, ''), 'base64');
  let appOk = false;
  try { appOk = crypto.verify(null, bytes, appKey, edSig); } catch (e) { appOk = false; }
  check(appOk, 'ed25519: manifest verifies under the key the app pins', ED_PIN.slice(0, 16) + '…');

  // 2. The public key the site publishes must be that same key, or every outside
  //    verifier (and this script's own second opinion) reads a key that cannot work.
  try {
    const pubPem = (await get('/version.json.pub')).toString('utf8');
    const got = pin(pubPem);
    check(allowAnyKey || got === ED_PIN, 'ed25519: the published .pub is the key the app pins', got.slice(0, 16) + '…');
  } catch (e) { check(false, 'ed25519: published .pub readable', e.message.slice(0, 60)); }

  // 3. The RSA pair is a second opinion some verifiers use. It is only meaningful if
  //    the signature length matches the key size (a 4096-bit signature cannot verify
  //    under a 3072-bit key, whatever the bytes say).
  try {
    const rsaPub = (await get('/version.json.rsa.pub')).toString('utf8');
    const rsaSig = Buffer.from((await get('/version.json.rsa.sig')).toString('utf8').replace(/\s+/g, ''), 'base64');
    const rk = crypto.createPublicKey(rsaPub);
    const got = pin(rsaPub);
    check(got === RSA_PIN, 'rsa: the published .pub is the pinned key', got.slice(0, 16) + '…');
    const keyBytes = Math.ceil(rk.asymmetricKeyDetails.modulusLength / 8);
    check(rsaSig.length === keyBytes, 'rsa: decoded signature length matches the key size',
          rsaSig.length + ' byte sig vs ' + keyBytes + ' byte key');
    let ok = false;
    try { ok = crypto.verify('sha256', bytes, rk, rsaSig); } catch (e) { ok = false; }
    check(ok, 'rsa: signature verifies over the manifest bytes');
  } catch (e) { check(false, 'rsa: pair readable', e.message.slice(0, 60)); }

  // A tampered manifest must not verify: flip one byte and re-check the ed25519 signature.
  const tampered = Buffer.from(bytes); tampered[Math.max(0, tampered.indexOf(0x22))] ^= 0x01;
  check(!crypto.verify(null, tampered, appKey, edSig), 'tampered manifest is rejected');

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
