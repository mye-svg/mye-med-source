// mye-errors — runtime error store for MYE_N (site, Windows, Android, bot).
// Free tier: D1 only. No KV writes (the account's daily KV write budget is
// shared with the user's own reports and is not a safe place for error volume).
// The panel owns admin auth. Its own admin endpoint answers 200 only for a live
// panel session, so it is the oracle here instead of a second copy of the secret.
const PANEL_ADMIN = 'https://mye-ctl-02372ecdc6cf.pages.dev/api/errreps';
const STATUSES = { new: 1, fixing: 1, fixed: 1, ignored: 1 };
const SURFS = { web: 1, win: 1, android: 1, bot: 1 };

// Rows our own probes created before the test flag existed. They are flagged, never
// deleted: the panel hides test rows by default and "show tests" still lists them.
const TEST_FPS = ['5f0c49611d', 'beef0001', 'c97cb33a39', 'd54411d03f', 'cafe9999', 'deadbeef1', 'cafe1234', 'fc27998a4c', '1a4aa2fb5c', 'e8c1c66b37'];
let __seeded = 0;
async function seedTest(env) {
  if (__seeded) return;
  __seeded = 1;
  try { await env.DB.prepare('ALTER TABLE rt_errors ADD COLUMN test INTEGER NOT NULL DEFAULT 0').run(); } catch (e) {}
  try {
    const q = 'UPDATE rt_errors SET test = 1 WHERE fp IN (' + TEST_FPS.map(function () { return '?'; }).join(',') + ')';
    const st = env.DB.prepare(q);
    await st.bind.apply(st, TEST_FPS).run();
  } catch (e) {}
}

const OK_ORIGIN = /^https:\/\/([a-z0-9-]+\.)?mye-med\.pages\.dev$|^https?:\/\/localhost(:\d+)?$|^https?:\/\/127\.0\.0\.1(:\d+)?$/;

function cors(origin) {
  const h = {};
  if (origin && OK_ORIGIN.test(origin)) {
    h['access-control-allow-origin'] = origin;
    h['access-control-allow-methods'] = 'POST, OPTIONS';
    h['access-control-allow-headers'] = 'content-type';
    h['access-control-max-age'] = '86400';
    h['vary'] = 'origin';
  }
  return h;
}

function json(o, s, origin) {
  return new Response(JSON.stringify(o), {
    status: s || 200,
    headers: Object.assign({ 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }, cors(origin))
  });
}

function scrub(v, len) {
  let s = String(v == null ? '' : v);
  s = s.replace(/[?#][^\s"'<>)\]]*/g, '');
  s = s.replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[email]');
  s = s.replace(/\+?\d[\d\s().-]{6,}\d/g, '[number]');
  s = s.replace(/\b[a-f0-9]{20,}\b/gi, '[hash]');
  s = s.replace(/\b[A-Za-z0-9_\-]{28,}\b/g, '[token]');
  s = s.replace(/\s+/g, ' ').trim();
  return s.slice(0, len || 200);
}

const DDL = [
  `CREATE TABLE IF NOT EXISTS rt_errors (fp TEXT PRIMARY KEY, kind TEXT, msg TEXT, stack TEXT, file TEXT, line INTEGER, col INTEGER, path TEXT, ver TEXT, surf TEXT, lang TEXT, count INTEGER NOT NULL DEFAULT 0, first INTEGER, last INTEGER, status TEXT NOT NULL DEFAULT 'new', status_at INTEGER, versions TEXT DEFAULT '{}', surfaces TEXT DEFAULT '{}')`,
  `CREATE INDEX IF NOT EXISTS rt_errors_last ON rt_errors(last DESC)`,
  `CREATE TABLE IF NOT EXISTS rt_fixes (fp TEXT PRIMARY KEY, no INTEGER, url TEXT, at INTEGER)`
];

async function ensure(env) {
  for (const q of DDL) await env.DB.prepare(q).run();
}

async function withTable(env, fn) {
  try {
    return await fn();
  } catch (e) {
    const m = String(e && e.message || e);
    if (!/no such table/i.test(m)) throw e;
    await ensure(env);
    return await fn();
  }
}

function bump(mapJson, key) {
  let m = {};
  try { m = JSON.parse(mapJson || '{}') || {}; } catch (e) { m = {}; }
  if (!m || typeof m !== 'object') m = {};
  const keys = Object.keys(m);
  if (keys.length > 12 && !m[key]) return JSON.stringify(m);
  m[key] = (parseInt(m[key], 10) || 0) + 1;
  return JSON.stringify(m);
}

// best-effort, per-isolate: the real cap is the client's own budget
const hits = new Map();
function limited(ip) {
  const now = Date.now();
  const k = ip + ':' + Math.floor(now / 3600000);
  if (hits.size > 500) hits.clear();
  const n = (hits.get(k) || 0) + 1;
  hits.set(k, n);
  return n > 30;
}

async function isAdmin(request) {
  try {
    const r = await fetch(PANEL_ADMIN, { headers: { cookie: request.headers.get('cookie') || '' } });
    return r.ok;
  } catch (e) { return false; }
}

async function report(env, request, origin) {
  let raw = '';
  try { raw = await request.text(); } catch (e) { raw = ''; }
  if (!raw) return json({ ok: false, error: 'empty' }, 400);
  if (raw.length > 6000) return json({ ok: false, error: 'too_large' }, 413);
  let d;
  try { d = JSON.parse(raw); } catch (e) { return json({ ok: false, error: 'json' }, 400); }
  if (!d || typeof d !== 'object') return json({ ok: false, error: 'json' }, 400);
  const fp = String(d.fp || '').toLowerCase();
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  const ip = request.headers.get('cf-connecting-ip') || 'x';
  if (limited(ip)) return json({ ok: false, error: 'rate' }, 429);

  const now = Date.now();
  const ver = scrub(d.ver, 20);
  const surf = SURFS[String(d.surf)] ? String(d.surf) : 'web';
  const rec = {
    kind: scrub(d.k, 12) || 'js',
    msg: scrub(d.msg, 200),
    stack: scrub(d.stack, 900),
    file: scrub(d.file, 160),
    line: parseInt(d.line, 10) || 0,
    col: parseInt(d.col, 10) || 0,
    path: scrub(d.path, 120),
    ver,
    surf,
    lang: scrub(d.lang, 8)
  };
  if (!rec.msg) return json({ ok: false, error: 'msg' }, 400);

  const out = await withTable(env, async () => {
    const prev = await env.DB.prepare('SELECT count, first, versions, surfaces FROM rt_errors WHERE fp = ?').bind(fp).first();
    if (prev) {
      const versions = bump(prev.versions, ver || 'unknown');
      const surfaces = bump(prev.surfaces, surf);
      await env.DB.prepare(
        'UPDATE rt_errors SET count = count + 1, last = ?, ver = ?, surf = ?, path = ?, kind = ?, ' +
        'msg = CASE WHEN ? <> \'\' THEN ? ELSE msg END, stack = CASE WHEN ? <> \'\' THEN ? ELSE stack END, ' +
        'file = CASE WHEN ? <> \'\' THEN ? ELSE file END, line = CASE WHEN ? > 0 THEN ? ELSE line END, ' +
        'versions = ?, surfaces = ? WHERE fp = ?'
      ).bind(now, rec.ver, rec.surf, rec.path, rec.kind,
        rec.msg, rec.msg, rec.stack, rec.stack,
        rec.file, rec.file, rec.line, rec.line,
        versions, surfaces, fp).run();
      return { count: (prev.count || 0) + 1 };
    }
    await env.DB.prepare(
      'INSERT INTO rt_errors (fp, kind, msg, stack, file, line, col, path, ver, surf, lang, count, first, last, status, versions, surfaces) ' +
      'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, \'new\', ?, ?)'
    ).bind(fp, rec.kind, rec.msg, rec.stack, rec.file, rec.line, rec.col, rec.path, rec.ver, rec.surf, rec.lang, now, now,
      bump('{}', ver || 'unknown'), bump('{}', surf)).run();
    return { count: 1 };
  });
  return json({ ok: true, fp, count: out.count }, 200, origin);
}

async function list(env, url) {
  let rows = [];
  try {
    rows = await withTable(env, async () => {
      const r = await env.DB.prepare(
        'SELECT fp, msg, count, last, first, status, surf, path, ver, kind, test FROM rt_errors ORDER BY last DESC LIMIT 300'
      ).all();
      return (r && r.results) || [];
    });
  } catch (e) {
    // the test column is added lazily; if it is not there yet the listing must still work
    rows = await withTable(env, async () => {
      const r = await env.DB.prepare(
        'SELECT fp, msg, count, last, first, status, surf, path, ver, kind FROM rt_errors ORDER BY last DESC LIMIT 300'
      ).all();
      return (r && r.results) || [];
    });
  }
  const status = url.searchParams.get('status') || '';
  const surf = url.searchParams.get('surf') || '';
  const inclTest = url.searchParams.get('incl') === 'test';
  const items = rows.filter((x) => (!status || x.status === status) && (!surf || x.surf === surf) && (inclTest || !x.test));
  try {
    const fx = await withTable(env, async () => (await env.DB.prepare('SELECT fp, no, url FROM rt_fixes').all()).results || []);
    const m = {};
    for (const f of fx) m[f.fp] = f;
    for (const it of items) if (m[it.fp]) { it.fix_no = m[it.fp].no; it.fix_url = m[it.fp].url; }
  } catch (e) {}
  return json({ ok: true, count: items.length, items });
}

async function item(env, url) {
  const fp = String(url.searchParams.get('fp') || '').toLowerCase();
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  const row = await withTable(env, async () => env.DB.prepare('SELECT * FROM rt_errors WHERE fp = ?').bind(fp).first());
  if (!row) return json({ ok: false, error: 'notfound' }, 404);
  return json({ ok: true, item: row });
}

async function setStatus(env, request) {
  let d;
  try { d = await request.json(); } catch (e) { return json({ ok: false, error: 'json' }, 400); }
  const fp = String(d && d.fp || '').toLowerCase();
  const status = String(d && d.status || '');
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  if (!STATUSES[status]) return json({ ok: false, error: 'status' }, 400);
  const res = await withTable(env, async () => env.DB.prepare('UPDATE rt_errors SET status = ?, status_at = ? WHERE fp = ?')
    .bind(status, Date.now(), fp).run());
  const changed = (res && (res.meta && res.meta.changes)) || 0;
  if (!changed) return json({ ok: false, error: 'notfound' }, 404);
  return json({ ok: true, fp, status });
}

const GH_REPO = 'mye-svg/mye-med-source';
const FIX_BRANCH = 'panel-fixes';

function b64utf8(str) {
  const bytes = new TextEncoder().encode(String(str));
  let bin = '';
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

function ghHeaders(env) {
  return { authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github+json', 'user-agent': 'mye-errors', 'content-type': 'application/json' };
}

async function ghJson(env, path, init) {
  const r = await fetch('https://api.github.com/repos/' + GH_REPO + path, Object.assign({ headers: ghHeaders(env) }, init || {}));
  let j = null;
  try { j = await r.json(); } catch (e) { j = null; }
  return { status: r.status, ok: r.ok, body: j };
}

async function ensureBranch(env) {
  const have = await ghJson(env, '/git/ref/heads/' + FIX_BRANCH);
  if (have.ok) return null;
  const repo = await ghJson(env, '');
  if (!repo.ok) return 'repo_' + repo.status;
  const def = (repo.body && repo.body.default_branch) || 'main';
  const head = await ghJson(env, '/git/ref/heads/' + def);
  if (!head.ok) return 'head_' + head.status;
  const made = await ghJson(env, '/git/refs', { method: 'POST', body: JSON.stringify({ ref: 'refs/heads/' + FIX_BRANCH, sha: head.body.object.sha }) });
  if (!made.ok && made.status !== 422) return 'mkbranch_' + made.status;
  return null;
}

async function writeFixFile(env, fp, md) {
  const e0 = await ensureBranch(env);
  if (e0) return { error: e0 };
  const path = '/contents/panel-fixes/' + fp + '.md';
  const cur = await ghJson(env, path + '?ref=' + FIX_BRANCH);
  const sha = cur.ok && cur.body && cur.body.sha ? cur.body.sha : null;
  const payload = { message: (sha ? 'fix request update: ' : 'fix request: ') + fp, content: b64utf8(md), branch: FIX_BRANCH };
  if (sha) payload.sha = sha;
  const put = await ghJson(env, path, { method: 'PUT', body: JSON.stringify(payload) });
  if (!put.ok) return { error: 'put_' + put.status, detail: String((put.body && put.body.message) || '').slice(0, 160) };
  const c = put.body && put.body.content;
  return { url: (c && c.html_url) || ('https://github.com/' + GH_REPO + '/blob/' + FIX_BRANCH + '/panel-fixes/' + fp + '.md') };
}

function iso(t) { try { return new Date(Number(t)).toISOString().replace('.000Z', 'Z'); } catch (e) { return ''; } }

async function openFix(env, request) {
  let d;
  try { d = await request.json(); } catch (e) { return json({ ok: false, error: 'json' }, 400); }
  const fp = String(d && d.fp || '').toLowerCase();
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  const prev = await withTable(env, async () => env.DB.prepare('SELECT no, url FROM rt_fixes WHERE fp = ?').bind(fp).first());
  if (prev && prev.url) return json({ ok: true, already: true, fix_no: prev.no, fix_url: prev.url });
  const row = await withTable(env, async () => env.DB.prepare('SELECT * FROM rt_errors WHERE fp = ?').bind(fp).first());
  if (!row) return json({ ok: false, error: 'notfound' }, 404);
  if (!env.GH_TOKEN) return json({ ok: false, error: 'no_token' }, 503);
  const where = (row.path || '(no path)');
  const title = '[runtime error] ' + String(row.msg || '').slice(0, 90) + ' - ' + where;
  const md = [
    '# ' + title,
    '',
    'Opened from the admin panel (Errors card).',
    '',
    '- fingerprint: `' + fp + '`',
    '- message: ' + String(row.msg || ''),
    '- page: `' + where + '`',
    '- surface: ' + String(row.surf || '') + (row.ver ? ' | version: ' + String(row.ver) : ''),
    '- times seen: ' + String(row.count || 0) + ' | first ' + iso(row.first) + ' | last ' + iso(row.last),
    '- where in the code: `' + String(row.file || '?') + (row.line ? ':' + row.line : '') + (row.col ? ':' + row.col : '') + '`',
    '',
    '```',
    String(row.stack || '(no stack)').slice(0, 1500),
    '```',
    '',
    'Raised automatically by the device and redacted there before sending: no account, no name, no email, no lesson text.'
  ].join('\n');
  const made = await writeFixFile(env, fp, md + '\n');
  if (made.error) return json({ ok: false, error: made.error, detail: made.detail || '' }, 502);
  await withTable(env, async () => env.DB.prepare('INSERT OR REPLACE INTO rt_fixes (fp, no, url, at) VALUES (?, ?, ?, ?)').bind(fp, 0, made.url, Date.now()).run());
  await withTable(env, async () => env.DB.prepare('UPDATE rt_errors SET status = ?, status_at = ? WHERE fp = ?').bind('fixing', Date.now(), fp).run());
  return json({ ok: true, fix_url: made.url });
}

async function deleteRow(env, request) {
  let d;
  try { d = await request.json(); } catch (e) { return json({ ok: false, error: 'json' }, 400); }
  const fp = String(d && d.fp || '').toLowerCase();
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  const res = await withTable(env, async () => env.DB.prepare('DELETE FROM rt_errors WHERE fp = ?').bind(fp).run());
  try { await withTable(env, async () => env.DB.prepare('DELETE FROM rt_fixes WHERE fp = ?').bind(fp).run()); } catch (e) {}
  const changed = (res && res.meta && res.meta.changes) || 0;
  return json({ ok: true, fp, deleted: changed });
}

async function markTest(env, request) {
  let d;
  try { d = await request.json(); } catch (e) { return json({ ok: false, error: 'json' }, 400); }
  const fp = String(d && d.fp || '').toLowerCase();
  if (!/^[a-f0-9]{4,16}$/.test(fp)) return json({ ok: false, error: 'fp' }, 400);
  const on = d && d.test === false ? 0 : 1;
  const res = await withTable(env, async () => env.DB.prepare('UPDATE rt_errors SET test = ? WHERE fp = ?').bind(on, fp).run());
  const changed = (res && res.meta && res.meta.changes) || 0;
  if (!changed) return json({ ok: false, error: 'notfound' }, 404);
  return json({ ok: true, fp, test: on });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const p = url.pathname.replace(/\/+$/, '') || '/';
    const origin = request.headers.get('origin') || '';
    try {
      try { await seedTest(env); } catch (e) {}
      if (request.method === 'OPTIONS') {
        if (origin && !OK_ORIGIN.test(origin)) return new Response(null, { status: 403 });
        return new Response(null, { status: 204, headers: cors(origin) });
      }
      if (p === '/report' && request.method === 'POST') {
        if (origin && !OK_ORIGIN.test(origin)) return json({ ok: false, error: 'origin' }, 403, origin);
        return await report(env, request, origin);
      }
      if (p === '/health') return json({ ok: true, store: env.DB ? 'd1' : 'none' });
      if (p === '/list' && request.method === 'GET') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await list(env, url);
      }
      if (p === '/item' && request.method === 'GET') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await item(env, url);
      }
      if (p === '/mark-test' && request.method === 'POST') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await markTest(env, request);
      }
      if (p === '/delete' && request.method === 'POST') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await deleteRow(env, request);
      }
      if (p === '/fix' && request.method === 'POST') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await openFix(env, request);
      }
      if (p === '/status' && request.method === 'POST') {
        if (!(await isAdmin(request))) return json({ ok: false, error: 'auth' }, 401);
        return await setStatus(env, request);
      }
      return json({ ok: false, error: 'notfound' }, 404);
    } catch (e) {
      return json({ ok: false, error: String(e && e.message || e).slice(0, 300) }, 500);
    }
  }
};
