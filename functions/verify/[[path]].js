// Pipeline verification route: prove what the site actually serves for a paid pack.
//
// Why this exists
// ---------------
// Every other publish can be verified the way it should be: fetch the served path and
// compare its sha256 to the file that was meant to ship. A paid pack cannot. /paid-packs/
// answers 401 to anyone without a session, and packs/index/<sid>.json answers 302 to
// /dl/_blocked, so the last few paid publishes were "verified" by the upload log plus the
// sha of the local file - evidence about what was sent, not about what is served.
//
// What it is
// ----------
//   GET /verify/pack/<name>.zip          -> {path, bytes, sha256}
//   GET /verify/index/<sid>.json         -> {path, bytes, sha256}
//   GET /verify/member/<pack>/<member>   -> {path, bytes, sha256}   (one entry inside a zip)
//
// Authenticated by a shared secret in the `x-mye-verify` header, held only in the Pages
// project's environment and in the operator's vault. There is no query-parameter form: a
// secret in a URL ends up in logs and Referer, which is the known debt of the ?token= path
// in the /dl/ gate and is not worth repeating here.
//
// What it does NOT do
// -------------------
// It is not a bypass and it widens nothing for a visitor. Anonymous callers get 401 with a
// body that names no file, no pack and no size. The route reads only files that already
// exist under /paid-packs/ or /packs/index/ - it takes a name, never a path, refuses
// anything containing a slash or a dot-dot, and never lists a directory. It answers a hash,
// not the bytes, so it cannot be used to obtain paid content even by someone who steals the
// header.

const MAX_BYTES = 48 * 1024 * 1024;   // a pack this big is a fault, not a file to hash

function bad(status, msg) {
  return new Response(JSON.stringify({ ok: false, error: msg }), {
    status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' }
  });
}

// Constant-time-ish compare. Length is compared first because a length mismatch cannot be
// hidden; the loop then always touches every byte so the timing does not follow the prefix.
function sameSecret(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function safeName(s) {
  if (!s || s.length > 200) return null;
  if (s.includes('/') || s.includes('\\') || s.includes('..')) return null;
  if (!/^[A-Za-z0-9._-]+$/.test(s)) return null;
  return s;
}

async function sha256(buf) {
  const d = await crypto.subtle.digest('SHA-256', buf);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function hashAsset(env, url, assetPath) {
  let res;
  try {
    res = await env.ASSETS.fetch(new URL(assetPath, url.origin).toString());
  } catch (e) {
    return { error: 'asset fetch failed' };
  }
  if (!res) return { error: 'not found', status: 0 };
  // A 3xx is not "missing": a _redirects rule owns that path and points it somewhere else
  // (/packs/index/msk.json -> /dl/_blocked 302). It means "this is not the root the file
  // lives under", so the caller tries its next root instead of reporting a hard failure.
  if (res.status >= 300 && res.status < 400) {
    return { error: 'redirected', status: res.status, location: res.headers.get('location') || '' };
  }
  if (!res.ok) return { error: 'not found', status: res.status };
  const buf = await res.arrayBuffer();
  if (buf.byteLength > MAX_BYTES) return { error: 'asset over the hash cap', bytes: buf.byteLength };
  return { bytes: buf.byteLength, sha256: await sha256(buf), buf };
}

// Read the way /pf does: a name is not a path, and a name does not say which root it lives
// under. Paid packs sit in /paid-packs/, free packs in /packs/, and a paid path under
// /packs/ is redirected to /dl/_blocked by a rule - so a redirect means "wrong root, try
// the next one", never "the file is gone". This used to read /paid-packs/ alone, which is
// why every free pack answered 404 from here on 19 Dec 2026.
async function findAsset(env, url, roots, name) {
  const tried = [];
  for (const root of roots) {
    const assetPath = root + name;
    const r = await hashAsset(env, url, assetPath);
    if (!r.error) return Object.assign({ path: assetPath }, r);
    tried.push({ path: assetPath, status: r.status, error: r.error, location: r.location });
  }
  return { tried };
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);

  if (request.method !== 'GET' && request.method !== 'HEAD') return bad(405, 'GET only');

  const want = env.MYE_VERIFY_KEY;
  if (!want) return bad(503, 'verification is not configured');
  const got = request.headers.get('x-mye-verify') || '';
  if (!sameSecret(got, want)) return bad(401, 'unauthorized');

  const parts = url.pathname.split('/').filter(Boolean);   // ['verify', kind, ...names]
  const kind = parts[1] || '';

  if (kind === 'pack' || kind === 'index') {
    const name = safeName(parts[2] || '');
    if (!name) return bad(400, 'bad name');
    const roots = kind === 'pack'
      ? ['/paid-packs/', '/packs/']
      : ['/packs/index/', '/paid-packs/index/'];
    const r = await findAsset(env, url, roots, name);
    if (!r.sha256) {
      const where = roots.join(' or ');
      return new Response(JSON.stringify({
        ok: false, error: 'not found under ' + where, tried: r.tried
      }), { status: 404, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
    }
    return new Response(JSON.stringify({
      ok: true, path: r.path, bytes: r.bytes, sha256: r.sha256
    }), { headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
  }

  if (kind === 'member') {
    const pack = safeName(parts[2] || '');
    const member = parts.slice(3).join('/');       // a zip member path may contain '/'
    if (!pack || !member || member.includes('..')) return bad(400, 'bad member');
    const r = await findAsset(env, url, ['/paid-packs/', '/packs/'], pack);
    if (!r.sha256) return bad(404, 'pack not found');
    // Minimal zip reader: locate the member in the central directory and hash its bytes.
    const m = await memberSha(r.buf, member);
    if (!m) return bad(404, 'no such member');
    return new Response(JSON.stringify({
      ok: true, path: r.path + '#' + member,
      packBytes: r.bytes, packSha256: r.sha256, memberBytes: m.bytes, memberSha256: m.sha256
    }), { headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
  }

  return bad(404, 'unknown verification');
}

// Read the zip central directory, find `name`, and hash the stored member bytes. Stored and
// deflated members are both handled; anything else is reported as unreadable rather than
// guessed at.
async function memberSha(buf, name) {
  const u8 = new Uint8Array(buf);
  const dv = new DataView(buf);
  // End of central directory: scan backwards for the signature.
  let eocd = -1;
  for (let i = u8.length - 22; i >= 0 && i > u8.length - 66000; i--) {
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) return null;
  const count = dv.getUint16(eocd + 10, true);
  let off = dv.getUint32(eocd + 16, true);
  const dec = new TextDecoder();
  for (let n = 0; n < count; n++) {
    if (dv.getUint32(off, true) !== 0x02014b50) return null;
    const method = dv.getUint16(off + 10, true);
    const csize = dv.getUint32(off + 20, true);
    const usize = dv.getUint32(off + 24, true);
    const nameLen = dv.getUint16(off + 28, true);
    const extraLen = dv.getUint16(off + 30, true);
    const commentLen = dv.getUint16(off + 32, true);
    const localOff = dv.getUint32(off + 42, true);
    const entryName = dec.decode(u8.subarray(off + 46, off + 46 + nameLen));
    if (entryName === name) {
      const lnameLen = dv.getUint16(localOff + 26, true);
      const lextraLen = dv.getUint16(localOff + 28, true);
      const start = localOff + 30 + lnameLen + lextraLen;
      const raw = u8.subarray(start, start + csize);
      if (method === 0) return { bytes: csize, sha256: await sha256(raw) };
      if (method === 8) {
        const ds = new DecompressionStream('deflate-raw');
        const stream = new Blob([raw]).stream().pipeThrough(ds);
        if (usize > MAX_BYTES) return null;
        const out = new Uint8Array(await new Response(stream).arrayBuffer());
        if (out.length > MAX_BYTES) return null;
        return { bytes: out.length, sha256: await sha256(out), compressed: csize, declared: usize };
      }
      return null;
    }
    off += 46 + nameLen + extraLen + commentLen;
  }
  return null;
}

export { memberSha };
