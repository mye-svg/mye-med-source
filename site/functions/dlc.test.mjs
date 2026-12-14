// node --test site/functions/dlc.test.mjs
// Proves the three things the move to D1 has to keep: a download counts once, the three
// keys move together, and KV still answers when D1 is unreachable.
import test from 'node:test';
import assert from 'node:assert';
import { onRequest } from './dlc.js';

function mockD1({ fail = false } = {}) {
  const rows = new Map();
  const calls = [];
  const db = {
    rows, calls,
    prepare(sql) {
      return { bind: (...a) => ({ sql, a }) };
    },
    async batch(stmts) {
      if (fail) throw new Error('D1_ERROR: unavailable');
      // one transaction: every statement lands or none does
      const staged = new Map(rows);
      for (const s of stmts) {
        calls.push(s.a[0]);
        const k = s.a[0];
        staged.set(k, (staged.get(k) || 0) + 1);
      }
      rows.clear();
      for (const [k, v] of staged) rows.set(k, v);
    }
  };
  return db;
}

function mockKV({ fail = false } = {}) {
  const rows = new Map();
  return {
    rows,
    async get(k) { if (fail) throw new Error('KV down'); return rows.has(k) ? String(rows.get(k)) : null; },
    async put(k, v) { if (fail) throw new Error('KV down'); rows.set(k, Number(v)); }
  };
}

const post = (env, body) => onRequest({ request: new Request('https://x/dlc', {
  method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json' }
}), env });

test('one download increments exactly three keys, once each', async () => {
  const db = mockD1();
  const res = await post({ DL_D1: db }, { k: 'anat/1/1', t: 'pack' });
  const j = await res.json();
  assert.equal(j.ok, true);
  assert.equal(j.store, 'd1');
  assert.equal(db.calls.length, 3);
  assert.deepEqual([...db.rows.entries()].map(([k, n]) => [k, n]).sort(), [
    ['dl:d:' + new Date().toISOString().slice(0, 10) + ':pack', 1],
    ['dl:p:anat/1/1:pack', 1],
    ['dl:tot:pack', 1]
  ]);
});

test('five downloads count five, not four - the lost update the KV path can suffer', async () => {
  const db = mockD1();
  for (let i = 0; i < 5; i++) await post({ DL_D1: db }, { k: 'anat/1/1', t: 'pack' });
  assert.equal(db.rows.get('dl:tot:pack'), 5);
  assert.equal(db.rows.get('dl:p:anat/1/1:pack'), 5);
});

test('D1 unreachable falls back to KV and says so', async () => {
  const db = mockD1({ fail: true });
  const kv = mockKV();
  const j = await (await post({ DL_D1: db, AUDIT_KV: kv }, { k: 'phys/2/3', t: 'pdf' })).json();
  assert.equal(j.ok, true);
  assert.equal(j.store, 'kv');
  assert.equal(kv.rows.get('dl:tot:pdf'), 1);
});

test('no store at all still answers ok:false and never throws', async () => {
  const j = await (await post({}, { k: 'phys/2/3', t: 'pdf' })).json();
  assert.equal(j.ok, false);
  assert.equal(j.error, 'no-store');
});

test('a bad key is refused before any store is touched', async () => {
  const db = mockD1();
  const j = await (await post({ DL_D1: db }, { k: '../../etc', t: 'pack' })).json();
  assert.equal(j.ok, false);
  assert.equal(db.calls.length, 0);
});
