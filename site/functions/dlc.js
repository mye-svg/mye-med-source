// Count one download that started inside the app.
//   POST /dlc   {"k":"<subj>/<ch>/<p>","t":"pack"|"pdf"}
// The app fires this with sendBeacon when a download begins, so the reply is never read.
// Every answer is a 200 with ok:true|false: a counter must never be able to break a
// download or a PDF open.
//
// Why not count on /packs/*.zip: those zips are static assets on the hot path. A function
// in front of them would slow every download and add one more thing that can fail. So the
// number comes from the app itself. That makes it a count of downloads STARTED IN THE APP,
// not of bytes served: a zip pulled straight from a browser address bar, a download
// manager, or a mirror is not counted. The panel says this in plain words.
//
// Storage: D1 when the binding is present, KV when it is not or when D1 fails.
// The KV path is a read-then-write on three keys, so two downloads landing together can
// lose one of the increments. D1 increments in a single statement and the three keys go in
// one batch, so a download counts exactly once and all three keys move together or not at
// all. The KV path is kept as the fallback because a counter that stops counting is worse
// than a counter that occasionally undercounts.
const KINDS = { pack: 1, pdf: 1 };

function reply(obj, status) {
  return new Response(JSON.stringify(obj), {
    status: status || 200,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'access-control-allow-origin': '*'
    }
  });
}

function keysFor(k, t, day) {
  return ['dl:p:' + k + ':' + t, 'dl:tot:' + t, 'dl:d:' + day + ':' + t];
}

async function bump(kv, key) {
  const cur = parseInt(await kv.get(key), 10) || 0;
  await kv.put(key, String(cur + 1));
}

async function toD1(db, keys, now) {
  const stmt = 'INSERT INTO dl_count (k, n, updated_at) VALUES (?, 1, ?) ' +
               'ON CONFLICT(k) DO UPDATE SET n = n + 1, updated_at = excluded.updated_at';
  await db.batch(keys.map((k) => db.prepare(stmt).bind(k, now)));
}

async function toKV(kv, keys) {
  for (const key of keys) await bump(kv, key);
}

export async function onRequest(context) {
  const request = context.request;
  if (request.method === 'OPTIONS') {
    return new Response(null, { status: 204, headers: {
      'access-control-allow-origin': '*',
      'access-control-allow-headers': 'content-type',
      'access-control-allow-methods': 'POST'
    }});
  }
  if (request.method !== 'POST') return reply({ ok: false, error: 'method' }, 405);
  let body = null;
  try { body = await request.json(); } catch (e) { return reply({ ok: false, error: 'body' }); }
  const k = String((body && body.k) || '').toLowerCase();
  const t = String((body && body.t) || '');
  if (!KINDS[t] || !/^[a-z0-9_-]+\/\d{1,4}\/\d{1,4}$/.test(k)) return reply({ ok: false, error: 'key' });
  const env = context.env || {};
  const day = new Date().toISOString().slice(0, 10);
  const keys = keysFor(k, t, day);
  const now = new Date().toISOString();
  if (env.DL_D1) {
    try {
      await toD1(env.DL_D1, keys, now);
      return reply({ ok: true, store: 'd1' });
    } catch (e) {
      // Fall through to KV. The reply still says ok, and `store` says which one took it,
      // so a silent switch to the fallback is visible in the response instead of invisible.
    }
  }
  const kv = env.AUDIT_KV;
  if (!kv) return reply({ ok: false, error: 'no-store' });
  try {
    await toKV(kv, keys);
  } catch (e) { return reply({ ok: false, error: 'write' }); }
  return reply({ ok: true, store: 'kv' });
}
