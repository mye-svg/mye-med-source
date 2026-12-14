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

async function bump(kv, key) {
  const cur = parseInt(await kv.get(key), 10) || 0;
  await kv.put(key, String(cur + 1));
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
  const kv = context.env && context.env.AUDIT_KV;
  if (!kv) return reply({ ok: false, error: 'no-store' });
  const day = new Date().toISOString().slice(0, 10);
  try {
    await Promise.all([
      bump(kv, 'dl:p:' + k + ':' + t),
      bump(kv, 'dl:tot:' + t),
      bump(kv, 'dl:d:' + day + ':' + t)
    ]);
  } catch (e) { return reply({ ok: false, error: 'write' }); }
  return reply({ ok: true });
}
