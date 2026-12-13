// The trial: one per device, 7 days, opens every paid part and its question bank.
//
// It is expressed as an ordinary entitlement (`ent:<email>` with plan "trial"), which is the
// record /pay/me and the /paid-packs/ gate already read, so no other surface changes.
//
// Rules, all decided with the owner:
//  - it starts on the first request from the app, not at signup (a forgotten account keeps it)
//  - 168 hours (7 days) exactly, and what closes is the paid parts and their bank; the Quran section is
//    never touched by this file and no flag can gate it
//  - one trial per device, always; the device marker is written even when the flag below is off
//  - the phone gate is ONE switch: TRIAL_OTP === "1" requires a verified phone, anything else
//    (unset, "0", garbage) leaves it off
//  - worst case it stays closed: any read failure, missing marker store, or unreadable
//    entitlement refuses the trial instead of granting one
const TRIAL_MS = 7 * 24 * 3600 * 1000; // 7 days (owner decision 2026-12-13)
const MARKER_TTL = 400 * 86400;

function jout(o, st) {
  return new Response(JSON.stringify(o), {
    status: st || 200,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }
  });
}

async function sha(s) {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

async function startTrial(req, env, deps) {
  const { kv, email, user } = deps;
  if (!email) return jout({ ok: false, error: 'auth' }, 401);
  if (!kv) return jout({ ok: false, error: 'storage' }, 503);

  let b = {};
  try { b = await req.json(); } catch (e) { return jout({ ok: false, error: 'bad_json' }, 400); }
  const device = String(b.device || '').trim();
  if (device.length < 8 || device.length > 200) return jout({ ok: false, error: 'bad_device' }, 400);

  // an existing paid entitlement is never touched or shortened
  let cur = null;
  try { cur = await kv.get('ent:' + email, 'json'); } catch (e) { return jout({ ok: false, error: 'storage' }, 503); }
  if (cur && cur.until > Date.now()) return jout({ ok: true, already: true, active: true, until: cur.until, plan: cur.plan || '' });

  // the phone gate is one switch, and it fails closed
  const otpOn = String(env.TRIAL_OTP || '') === '1';
  if (otpOn && !(user && user.phone_verified === true)) {
    return jout({ ok: false, error: 'phone_required' }, 403);
  }

  const dkey = 'tv:' + (await sha('trial-device:' + device));
  let marker = null;
  try { marker = await kv.get(dkey, 'json'); } catch (e) { return jout({ ok: false, error: 'storage' }, 503); }
  // a marker exists only because a trial was already granted on this device: the same account
  // cannot restart it after it ends, and a different account cannot claim the device at all
  if (marker && marker.email && marker.email !== email) {
    return jout({ ok: false, error: 'device_used' }, 409);
  }
  if (marker && marker.email === email) {
    return jout({ ok: false, error: 'trial_used' }, 409);
  }

  const until = Date.now() + TRIAL_MS;
  const val = JSON.stringify({ until, plan: 'trial', code: 'trial', price: 0, ts: Date.now() });
  try {
    await kv.put('ent:' + email, val);
    await kv.put(dkey, JSON.stringify({ email, ts: Date.now() }), { expirationTtl: MARKER_TTL });
  } catch (e) {
    return jout({ ok: false, error: 'storage' }, 503);
  }
  // read it back: a trial that was not actually written must not report success
  let back = null;
  try { back = await kv.get('ent:' + email, 'json'); } catch (e) { back = null; }
  if (!back || back.until !== until) return jout({ ok: false, error: 'storage' }, 503);
  return jout({ ok: true, active: true, until, plan: 'trial' });
}

async function trialState(req, env, deps) {
  const { kv, email } = deps;
  if (!email) return jout({ ok: false, error: 'auth' }, 401);
  if (!kv) return jout({ ok: false, error: 'storage' }, 503);
  const url = new URL(req.url);
  const device = String(url.searchParams.get('device') || '').trim();
  let e = null;
  try { e = await kv.get('ent:' + email, 'json'); } catch (x) { return jout({ ok: false, error: 'storage' }, 503); }
  const active = !!(e && e.until > Date.now());
  let used = false;
  if (device.length >= 8) {
    try { used = !!(await kv.get('tv:' + (await sha('trial-device:' + device)))); } catch (x) { used = true; }
  }
  return jout({ ok: true, active, until: (e && e.until) || 0, plan: (e && e.plan) || '', used });
}

async function trialHandle(req, env, url, deps) {
  const p = url.pathname;
  if (req.method === 'OPTIONS') return new Response(null, { status: 204 });
  if (p === '/trial/start' && req.method === 'POST') return startTrial(req, env, deps);
  if (p === '/trial/me' && req.method === 'GET') return trialState(req, env, deps);
  return null;
}

export { trialHandle, startTrial, trialState, TRIAL_MS };
