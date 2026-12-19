/* POST /report — a student's report about one question.
   Public endpoint: every field is untrusted. Stored in the Pages KV under qrep:<ts>:<id>.
   Rate limited per device id. Never echoes input back. */
const REASONS = new Set(["wrong_answer", "wrong_option", "typo", "unclear", "missing_image", "duplicate", "other"]);
const MAX = { q: 400, note: 600, opt: 200, subj: 40, ch: 12, lang: 4, dev: 60, key: 40 };

function clip(v, n) {
  return typeof v === "string" ? v.replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, n) : "";
}
function json(o, s, extra) {
  const h = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
  if (extra) for (const k in extra) h[k] = extra[k];
  return new Response(JSON.stringify(o), { status: s || 200, headers: h });
}
function uid() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}
const ORIGIN_OK = new Set(["https://mye-med.pages.dev"]);

export async function onRequestPost({ request, env }) {
  const kv = env && (env.QREP || env.AUDIT_KV || env.KV);
  if (!kv) return json({ ok: false, error: "storage_unavailable" }, 503);
  // same-origin only; an absent Origin is the native app shell
  const origin = request.headers.get("origin") || "";
  if (origin && !ORIGIN_OK.has(origin)) return json({ ok: false, error: "origin" }, 403);
  if (!(request.headers.get("content-type") || "").includes("application/json")) return json({ ok: false, error: "ctype" }, 415);
  const raw = await request.text();
  if (raw.length > 4096) return json({ ok: false, error: "too_big" }, 413);
  // per-IP throttle: 5 per 10 minutes, 30 per day
  const ip = request.headers.get("cf-connecting-ip") || "0.0.0.0";
  const k10 = "rl:" + ip + ":10m", k1d = "rl:" + ip + ":1d";
  let n10 = 0, n1d = 0;
  try { n10 = parseInt((await kv.get(k10)) || "0", 10) || 0; n1d = parseInt((await kv.get(k1d)) || "0", 10) || 0; } catch (e) {}
  if (n10 >= 5 || n1d >= 30) return json({ ok: false, error: "rate" }, 429, { "retry-after": "600" });
  let b = {};
  try { b = JSON.parse(raw); } catch (e) { return json({ ok: false, error: "bad_json" }, 400); }
  const dev = clip(b.dev, MAX.dev) || "anon";
  const reason = REASONS.has(String(b.reason)) ? String(b.reason) : "other";
  const rec = {
    id: uid(),
    ts: new Date().toISOString(),
    key: clip(b.key, MAX.key),
    subj: clip(b.subj, MAX.subj),
    ch: clip(b.ch, MAX.ch),
    q: clip(b.q, MAX.q),
    opt: clip(b.opt, MAX.opt),
    reason: reason,
    note: clip(b.note, MAX.note),
    lang: clip(b.lang, MAX.lang) === "en" ? "en" : "ar",
    dev: dev,
    ua: clip(request.headers.get("user-agent") || "", 120)
  };
  if (!rec.q) return json({ ok: false, error: "no_question" }, 400);
  const rk = "qrate:" + dev;
  let n = 0;
  try { n = parseInt((await kv.get(rk)) || "0", 10) || 0; } catch (e) {}
  if (n >= 20) return json({ ok: false, error: "rate_limited" }, 429);
  try { await kv.put(rk, String(n + 1), { expirationTtl: 86400 }); } catch (e) {}
  try {
    await kv.put(k10, String(n10 + 1), { expirationTtl: 600 });
    await kv.put(k1d, String(n1d + 1), { expirationTtl: 86400 });
  } catch (e) {}
  try { await kv.put("qrep:" + rec.ts + ":" + rec.id, JSON.stringify(rec), { expirationTtl: 180 * 86400 }); }
  catch (e) { return json({ ok: false, error: "write_failed" }, 503); }
  return json({ ok: true, id: rec.id });
}
function timingSafeEq(a, b) {
  const x = new TextEncoder().encode(String(a || ""));
  const y = new TextEncoder().encode(String(b || ""));
  const len = Math.max(x.length, y.length);
  let diff = x.length ^ y.length;
  for (let i = 0; i < len; i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}
export async function onRequestGet({ request, env }) {
  const kv = env && (env.QREP || env.AUDIT_KV || env.KV);
  const key = request.headers.get("x-ctl-auth") || "";
  const want = env && env.AUDIT_PROXY_KEY;
  if (!want) return json({ ok: false, error: "not_configured" }, 503);
  if (!key || !timingSafeEq(key, want)) return json({ ok: false, error: "forbidden" }, 403);
  if (!kv) return json({ ok: false, error: "storage_unavailable" }, 503);
  const l = await kv.list({ prefix: "qrep:", limit: 200 });
  const items = [];
  for (const k of l.keys) {
    try { const v = await kv.get(k.name, "json"); if (v) items.push(v); } catch (e) {}
  }
  items.sort((a, b) => String(b.ts).localeCompare(String(a.ts)));
  return json({ ok: true, count: items.length, items: items });
}
