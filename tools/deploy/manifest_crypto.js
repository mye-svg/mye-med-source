// Verify the release signing material of a deploy tree, in the runtime the pipeline already has.
//
// usage: node manifest_crypto.js <tree> <expect-ed25519-spki> <expect-rsa-spki>
// prints one JSON object: keys compared, signatures verified, and what failed.
//
// Signature files are base64 text on the site (version.json.sig is 88 characters that decode to a
// 64-byte Ed25519 signature, version.json.rsa.sig is 512 characters that decode to 384 bytes), so a
// raw length is not the signature length. Decoding first is the difference between "the RSA pair is
// inconsistent" and "it verifies".
const c = require('crypto');
const fs = require('fs');
const path = require('path');

const [, , tree, edPin, rsaPin] = process.argv;
const out = { ed: {}, rsa: {}, errors: [] };

function spki(key) {
  return c.createHash('sha256').update(key.export({ type: 'spki', format: 'der' })).digest('hex');
}

function readKey(file) {
  const text = fs.readFileSync(file, 'utf8');
  return /BEGIN (PUBLIC KEY|RSA PUBLIC KEY)/.test(text)
    ? c.createPublicKey(text)
    : c.createPublicKey({ key: Buffer.from(text.trim(), 'base64'), format: 'der', type: 'spki' });
}

// The signature may be base64 text or raw bytes. Try base64 first, keep it only if it decodes to a
// length the key can accept, otherwise pass the raw bytes through.
function readSig(file, wantLen) {
  const raw = fs.readFileSync(file);
  const text = raw.toString('utf8').trim();
  if (/^[A-Za-z0-9+/=\r\n]+$/.test(text)) {
    const decoded = Buffer.from(text, 'base64');
    if (decoded.length === wantLen || (wantLen === null && decoded.length > 0)) {
      return { sig: decoded, decoded: true, len: decoded.length, rawLen: raw.length };
    }
  }
  return { sig: raw, decoded: false, len: raw.length, rawLen: raw.length };
}

function one(kind, keyFile, sigFile, verify, wantLen) {
  const r = out[kind];
  if (!fs.existsSync(keyFile)) { out.errors.push(kind + ': missing ' + path.basename(keyFile)); return; }
  if (!fs.existsSync(sigFile)) { out.errors.push(kind + ': missing ' + path.basename(sigFile)); return; }
  let key;
  try {
    key = readKey(keyFile);
  } catch (e) {
    out.errors.push(kind + ': public key unreadable (' + e.message + ')');
    return;
  }
  r.spki = spki(key);
  r.pin = kind === 'ed' ? edPin : rsaPin;
  r.pin_ok = r.spki === r.pin;
  r.bits = key.asymmetricKeyDetails && key.asymmetricKeyDetails.modulusLength || null;
  const s = readSig(sigFile, wantLen(key));
  r.sig_decoded = s.decoded;
  r.sig_len = s.len;
  r.sig_file_len = s.rawLen;
  if (!r.pin_ok) return; // a key that is not the pinned one cannot verify anything meaningful
  try {
    r.sig_ok = verify(key, s.sig);
  } catch (e) {
    r.sig_ok = false;
    out.errors.push(kind + ': verify threw (' + e.message + ')');
  }
}

function wantLen(key) {
  const det = key.asymmetricKeyDetails || {};
  if (det.modulusLength) return det.modulusLength / 8;
  return 64; // Ed25519
}

const data = fs.readFileSync(path.join(tree, 'version.json'));
one('ed', path.join(tree, 'version.json.pub'), path.join(tree, 'version.json.sig'),
  (k, sig) => c.verify(null, data, k, sig), wantLen);
one('rsa', path.join(tree, 'version.json.rsa.pub'), path.join(tree, 'version.json.rsa.sig'),
  (k, sig) => c.verify('sha256', data, k, sig), wantLen);

console.log(JSON.stringify(out));
