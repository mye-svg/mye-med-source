import { startTrial, trialState, TRIAL_MS } from './trial.js';

function memKV(failGet = false) {
  const m = new Map();
  return {
    store: m,
    async get(k, t) { if (failGet) throw new Error('kv down'); const v = m.get(k); if (v === undefined) return null; return t === 'json' ? JSON.parse(v.v) : v.v; },
    async put(k, v, o) { m.set(k, { v, o }); },
  };
}
const req = (body) => new Request('https://x/trial/start', { method: 'POST', body: JSON.stringify(body) });
let pass = 0, fail = 0;
const ok = (name, cond, extra = '') => { if (cond) { pass++; console.log('  PASS', name); } else { fail++; console.log('  FAIL', name, extra); } };
const J = async (r) => ({ status: r.status, body: await r.json() });

// 1. fresh trial
{
  const kv = memKV();
  const r = await J(await startTrial(req({ device: 'dev-aaaaaaaa' }), { TRIAL_OTP: '' }, { kv, email: 'a@x.com', user: {} }));
  ok('fresh trial granted', r.status === 200 && r.body.active === true, JSON.stringify(r));
  const hours = (r.body.until - Date.now()) / 3600000;
  ok('exactly 168 hours (7 days)', Math.abs(hours - 168) < 0.01, hours + 'h');
  ok('NOT 72 hours any more', Math.abs(hours - 72) > 1, hours + 'h - the trial went back to 3 days');
  ok('entitlement written as plan=trial', kv.store.get('ent:a@x.com').v.includes('"plan":"trial"'));
  ok('device marker written', [...kv.store.keys()].some((k) => k.startsWith('tv:')));
}

// 2. same email, second device, while active -> already
{
  const kv = memKV();
  await startTrial(req({ device: 'dev-aaaaaaaa' }), {}, { kv, email: 'a@x.com', user: {} });
  const before = kv.store.get('ent:a@x.com').v;
  const r = await J(await startTrial(req({ device: 'dev-bbbbbbbb' }), {}, { kv, email: 'a@x.com', user: {} }));
  ok('second device same account = already', r.body.already === true, JSON.stringify(r.body));
  ok('entitlement untouched', kv.store.get('ent:a@x.com').v === before);
}

// 3. different email, same device -> refused
{
  const kv = memKV();
  await startTrial(req({ device: 'dev-aaaaaaaa' }), {}, { kv, email: 'a@x.com', user: {} });
  const r = await J(await startTrial(req({ device: 'dev-aaaaaaaa' }), {}, { kv, email: 'b@x.com', user: {} }));
  ok('device cap refuses a second account', r.status === 409 && r.body.error === 'device_used', JSON.stringify(r.body));
  ok('no entitlement for the second account', kv.store.get('ent:b@x.com') === undefined);
}

// 4/5. the one OTP switch
{
  const kv = memKV();
  const r1 = await J(await startTrial(req({ device: 'dev-cccccccc' }), { TRIAL_OTP: '1' }, { kv, email: 'c@x.com', user: {} }));
  ok('OTP on + no verified phone = refused', r1.status === 403 && r1.body.error === 'phone_required', JSON.stringify(r1.body));
  const r2 = await J(await startTrial(req({ device: 'dev-cccccccc' }), { TRIAL_OTP: '1' }, { kv, email: 'c@x.com', user: { phone_verified: true } }));
  ok('OTP on + verified phone = granted', r2.status === 200 && r2.body.active === true, JSON.stringify(r2.body));
  const kv2 = memKV();
  const r3 = await J(await startTrial(req({ device: 'dev-dddddddd' }), { TRIAL_OTP: 'garbage' }, { kv: kv2, email: 'd@x.com', user: {} }));
  ok('any value but "1" leaves the gate off', r3.status === 200, JSON.stringify(r3.body));
}

// 6. storage down -> closed
{
  const kv = memKV(true);
  const r = await J(await startTrial(req({ device: 'dev-eeeeeeee' }), {}, { kv, email: 'e@x.com', user: {} }));
  ok('storage failure refuses the trial', r.status === 503, JSON.stringify(r.body));
  ok('nothing written on failure', kv.store.size === 0);
  const r2 = await J(await startTrial(req({ device: 'dev-eeeeeeee' }), {}, { kv: null, email: 'e@x.com', user: {} }));
  ok('no KV binding refuses', r2.status === 503);
}

// 7. an existing paid entitlement is never shortened
{
  const kv = memKV();
  const longUntil = Date.now() + 200 * 864e5;
  kv.store.set('ent:p@x.com', { v: JSON.stringify({ until: longUntil, plan: 'year', code: 'X', ts: 1 }) });
  const r = await J(await startTrial(req({ device: 'dev-ffffffff' }), {}, { kv, email: 'p@x.com', user: {} }));
  ok('paid account gets already, not a trial', r.body.already === true && r.body.until === longUntil, JSON.stringify(r.body));
  ok('paid entitlement untouched', JSON.parse(kv.store.get('ent:p@x.com').v).plan === 'year');
}

// 8. state endpoint
{
  const kv = memKV();
  await startTrial(req({ device: 'dev-aaaaaaaa' }), {}, { kv, email: 'a@x.com', user: {} });
  const u = new URL('https://x/trial/me?device=dev-aaaaaaaa');
  const s = await J(await trialState(new Request(u), {}, { kv, email: 'a@x.com' }));
  ok('state: active + used', s.body.active === true && s.body.used === true, JSON.stringify(s.body));
  const s2 = await J(await trialState(new Request('https://x/trial/me?device=dev-zzzzzzzz'), {}, { kv, email: 'a@x.com' }));
  ok('state: other device not used', s2.body.used === false, JSON.stringify(s2.body));
  const s3 = await J(await trialState(new Request(u), {}, { kv, email: null }));
  ok('state without auth = 401', s3.status === 401);
}

// 9. an expired trial cannot be restarted on the same device
{
  const kv = memKV();
  await startTrial(req({ device: 'dev-gggggggg' }), {}, { kv, email: 'g@x.com', user: {} });
  kv.store.set('ent:g@x.com', { v: JSON.stringify({ until: Date.now() - 86400000, plan: 'trial', code: 'trial', ts: 1 }) });
  const r = await J(await startTrial(req({ device: 'dev-gggggggg' }), {}, { kv, email: 'g@x.com', user: {} }));
  ok('expired trial cannot be restarted', r.status === 409 && r.body.error === 'trial_used', JSON.stringify(r.body));
  ok('expired entitlement left as expired', JSON.parse(kv.store.get('ent:g@x.com').v).until < Date.now());
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
