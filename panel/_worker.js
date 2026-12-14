var __defProp = Object.defineProperty;
let __PANEL_PK = "";
const __fetch0 = globalThis.fetch;
globalThis.fetch = function (u, o) {
  try {
    const url = typeof u === "string" ? u : (u && u.url) || "";
    if (__PANEL_PK && url.indexOf("medmaster-bot.mye-med.workers.dev") !== -1) {
      const init = Object.assign({}, o || {});
      const h = new Headers(init.headers || {});
      h.set("x-panel-internal", __PANEL_PK);
      init.headers = h;
      return __fetch0(u, init);
    }
  } catch (e) {}
  return __fetch0(u, o);
};
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// api/errrep.js
var KINDS = { content: 1, repair: 1 };
var TYPES = { wrong_image: 1, wrong_info: 1, missing_text: 1, other: 1 };
function hdr(c) {
  const o = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
  const org = c.request.headers.get("origin") || "";
  if (org === "https://mye-med.pages.dev" || org === "https://mye-ctl-02372ecdc6cf.pages.dev") {
    o["access-control-allow-origin"] = org;
    o["access-control-allow-methods"] = "POST, OPTIONS";
    o["access-control-allow-headers"] = "content-type";
    o["access-control-max-age"] = "86400";
    o["vary"] = "origin";
  }
  return o;
}
__name(hdr, "hdr");
function out(body, status, c) {
  return new Response(JSON.stringify(body), { status: status || 200, headers: hdr(c) });
}
__name(out, "out");
async function onRequestOptions(c) {
  return new Response(null, { status: 204, headers: hdr(c) });
}
__name(onRequestOptions, "onRequestOptions");
async function onRequestPost(c) {
  const kv = c.env && c.env.ERRKV;
  if (!kv)
    return out({ ok: false, error: "storage" }, 503, c);
  let raw;
  try {
    raw = await c.request.text();
  } catch (e) {
    return out({ ok: false, error: "body" }, 400, c);
  }
  if (!raw || raw.length > 4e3)
    return out({ ok: false, error: "too_large" }, 413, c);
  let d;
  try {
    d = JSON.parse(raw);
  } catch (e) {
    return out({ ok: false, error: "json" }, 400, c);
  }
  if (!d || typeof d !== "object")
    return out({ ok: false, error: "json" }, 400, c);
  const kind = KINDS[String(d.kind || "content")] ? String(d.kind || "content") : "content";
  const type = TYPES[String(d.type || "")] ? String(d.type) : "other";
  const ip = c.request.headers.get("cf-connecting-ip") || "x";
  const hour = Math.floor(Date.now() / 36e5);
  const hk = "rl:" + ip + ":" + hour;
  let n = 0;
  try {
    n = parseInt(await kv.get(hk) || "0", 10) || 0;
  } catch (e) {
  }
  if (n >= 40)
    return out({ ok: false, error: "rate" }, 429, c);
  try {
    await kv.put(hk, String(n + 1), { expirationTtl: 7200 });
  } catch (e) {
  }
  const s = /* @__PURE__ */ __name((v, len) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, len), "s");
  const ts = Date.now();
  const id = ts.toString(36) + "-" + Math.random().toString(36).slice(2, 8);
  const rec = {
    id,
    kind,
    type,
    section: s(d.section, 60),
    chapter: s(d.chapter, 10),
    part: s(d.part, 10),
    itemId: s(d.itemId, 90),
    itemText: s(d.itemText, 400),
    title: s(d.title, 140),
    page: s(d.page, 220),
    note: s(d.note, 600),
    check: s(d.check, 160),
    sev: s(d.sev, 20),
    details: s(d.details, 700),
    dev: s(d.dev, 40),
    ua: s(c.request.headers.get("user-agent"), 160),
    ts,
    at: new Date(ts).toISOString(),
    status: "new"
  };
  const meta = {
    ts,
    kind,
    type,
    status: "new",
    section: rec.section,
    itemId: rec.itemId,
    title: rec.title || rec.check,
    note: rec.note.slice(0, 240),
    page: rec.page
  };
  try {
    await kv.put("rep:" + ts + ":" + id, JSON.stringify(rec), { metadata: meta });
  } catch (e) {
    return out({ ok: false, error: "store" }, 500, c);
  }
  return out({ ok: true, id }, 200, c);
}
__name(onRequestPost, "onRequestPost");

// api/errreps.js
var W = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
var STATUSES = { new: 1, done: 1, ignored: 1 };
function out2(body, status) {
  return new Response(JSON.stringify(body), {
    status: status || 200,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" }
  });
}
__name(out2, "out");
async function authed(c) {
  try {
    const r = await fetch(W + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return r.ok;
  } catch (e) {
    return false;
  }
}
__name(authed, "authed");
async function onRequestGet(c) {
  if (!await authed(c))
    return out2({ ok: false, error: "auth" }, 401);
  const kv = c.env && c.env.ERRKV;
  if (!kv)
    return out2({ ok: false, error: "storage" }, 503);
  const items = [];
  let cursor = void 0;
  for (let i = 0; i < 3; i++) {
    const page = await kv.list({ prefix: "rep:", limit: 1e3, cursor });
    for (const k of page.keys) {
      const m = k.metadata || {};
      items.push({
        key: k.name,
        id: k.name.replace(/^rep:\d+:/, ""),
        ts: m.ts || 0,
        at: m.ts ? new Date(m.ts).toISOString() : "",
        kind: m.kind || "content",
        type: m.type || "other",
        status: m.status || "new",
        section: m.section || "",
        itemId: m.itemId || "",
        title: m.title || "",
        note: m.note || "",
        page: m.page || ""
      });
    }
    if (!page.list_complete)
      cursor = page.cursor;
    else
      break;
  }
  items.sort((a, b) => b.ts - a.ts);
  return out2({ ok: true, count: items.length, items: items.slice(0, 400) });
}
__name(onRequestGet, "onRequestGet");
async function onRequestPost2(c) {
  if (!await authed(c))
    return out2({ ok: false, error: "auth" }, 401);
  const kv = c.env && c.env.ERRKV;
  if (!kv)
    return out2({ ok: false, error: "storage" }, 503);
  let d;
  try {
    d = await c.request.json();
  } catch (e) {
    return out2({ ok: false, error: "json" }, 400);
  }
  const key = String(d && d.key || "");
  const status = String(d && d.status || "");
  if (!/^rep:\d+:[\w-]+$/.test(key))
    return out2({ ok: false, error: "key" }, 400);
  if (!STATUSES[status])
    return out2({ ok: false, error: "status" }, 400);
  const raw = await kv.get(key);
  if (!raw)
    return out2({ ok: false, error: "notfound" }, 404);
  let rec;
  try {
    rec = JSON.parse(raw);
  } catch (e) {
    rec = { id: key };
  }
  rec.status = status;
  const meta = {
    ts: rec.ts || 0,
    kind: rec.kind || "content",
    type: rec.type || "other",
    status,
    section: rec.section || "",
    itemId: rec.itemId || "",
    title: rec.title || rec.check || "",
    note: String(rec.note || "").slice(0, 240),
    page: rec.page || ""
  };
  await kv.put(key, JSON.stringify(rec), { metadata: meta });
  return out2({ ok: true, key, status });
}
__name(onRequestPost2, "onRequestPost");

// ../lib/guide.js
var guide_default = [{ "id": "A0", "part": "A", "title": "\u0645\u0642\u062F\u0645\u0629 \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644", "html": '<blockquote>\n<p>\u0627\u0644\u0646\u0633\u062E\u0629 \u062F\u064A \u0645\u0643\u062A\u0648\u0628\u0629 \u064A\u0648\u0645 29 \u0646\u0648\u0641\u0645\u0628\u0631 2026\u060C \u0639\u0644\u0649 \u0627\u0644\u0648\u0636\u0639 \u0627\u0644\u062D\u0642\u064A\u0642\u064A \u0644\u0644\u0645\u0634\u0631\u0648\u0639 \u0648\u0642\u062A\u0647\u0627. \u0645\u0641\u064A\u0634 \u0641\u064A\u0647\u0627 \u0623\u064A \u0643\u0644\u0645\u0629 \u0633\u0631 \u0623\u0648 \u062A\u0648\u0643\u0646: \u0628\u0633 \u0623\u0633\u0645\u0627\u0621 \u0648\u0623\u0645\u0627\u0643\u0646 \u0627\u0644\u062D\u0635\u0648\u0644 \u0639\u0644\u064A\u0647\u0645 (\u0627\u0644\u0623\u0633\u0631\u0627\u0631 \u0643\u0644\u0647\u0627 \u0641\u064A \u0627\u0644\u062E\u0632\u0646\u0629 \u0628\u062A\u0627\u0639\u0629 Instinct\u060C \u0648\u0644\u0648 \u0627\u062D\u062A\u062C\u062A \u062D\u0627\u062C\u0629 \u0645\u0646\u0647\u0627 \u0627\u0637\u0644\u0628 \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 \u0645\u0646\u064A).\n<strong>\u0627\u0644\u0645\u0644\u0641 \u062F\u0647 \u062E\u0627\u0635 \u0628\u064A\u0643.</strong> \u0641\u064A\u0647 \u0644\u064A\u0646\u0643 \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645\u060C \u0641\u0645\u062A\u0646\u0634\u0631\u0647\u0648\u0634 \u0648\u0644\u0627 \u062A\u0631\u0641\u0639\u0647 \u0641\u064A \u0645\u0643\u0627\u0646 \u0639\u0627\u0645.\n\u062A\u0646\u0628\u064A\u0647 \u0637\u0628\u064A \u062B\u0627\u0628\u062A: \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0645\u0633\u0648\u062F\u0627\u062A \u0645\u0631\u0627\u062C\u0639\u0629 \u0645\u062D\u0627\u0636\u0631\u0627\u062A \u062A\u0639\u0644\u064A\u0645\u064A\u0629\u060C \u0645\u0634 \u0628\u0631\u0648\u062A\u0648\u0643\u0648\u0644\u0627\u062A \u0639\u0644\u0627\u062C\u060C \u0648\u063A\u064A\u0631 \u0645\u0648\u062B\u0651\u0642 \u0625\u0643\u0644\u064A\u0646\u064A\u0643\u064A\u064B\u0627. \u0645\u0645\u0646\u0648\u0639 \u062A\u0643\u062A\u0628 "\u0645\u0648\u062B\u0651\u0642" \u0639\u0644\u0649 \u0623\u064A \u0645\u062D\u062A\u0648\u0649.\n\u0623\u064A \u062D\u0627\u062C\u0629 \u0645\u0634 \u0645\u062C\u0631\u0651\u0628\u0629 \u0641\u0639\u0644\u064B\u0627 \u0647\u062A\u0644\u0627\u0642\u064A\u0647\u0627 \u0645\u0643\u062A\u0648\u0628\u0629 "\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628". \u0645\u0642\u062F\u0631\u0634 \u0623\u0642\u0648\u0644\u0643 \u0625\u0646 \u062D\u0627\u062C\u0629 \u0634\u063A\u0627\u0644\u0629 \u0648\u0623\u0646\u0627 \u0645\u0627 \u062C\u0631\u0651\u0628\u062A\u0647\u0627\u0634.</p>\n</blockquote>' }, { "id": "A1", "part": "A", "title": "\u0627\u0632\u0627\u064A \u062A\u0642\u0631\u0627 \u0627\u0644\u062F\u0644\u064A\u0644", "html": "<p>\u0643\u0644 \u0645\u0647\u0645\u0629 \u0645\u0643\u062A\u0648\u0628\u0629 \u0628\u0646\u0641\u0633 \u0627\u0644\u0634\u0643\u0644: <strong>\u062A\u0639\u0645\u0644 \u0625\u064A\u0647\u060C \u0628\u062A\u0639\u0645\u0644\u0647 \u0641\u064A\u0646\u060C \u0627\u0644\u062E\u0637\u0648\u0627\u062A\u060C \u062A\u062A\u0623\u0643\u062F \u0625\u0632\u0627\u064A\u060C \u0644\u0648 \u0628\u0648\u0651\u0638 \u062A\u0631\u062C\u0639 \u0625\u0632\u0627\u064A</strong>. \u0641\u064A \u0643\u0644 \u0645\u0647\u0645\u0629 \u0641\u064A\u0647 \u0639\u0644\u0627\u0645\u0629:</p>\n<ul>\n<li>[\u0644\u0648\u062D\u062F\u0643] <strong>\u062A\u0642\u062F\u0631 \u062A\u0639\u0645\u0644\u0647\u0627 \u0644\u0648\u062D\u062F\u0643</strong> (\u0645\u0646 \u0627\u0644\u0645\u0648\u0628\u0627\u064A\u0644 \u0623\u0648 \u0627\u0644\u0644\u0627\u0628\u062A\u0648\u0628\u060C \u0645\u0646 \u063A\u064A\u0631 \u0623\u0648\u0627\u0645\u0631).</li>\n<li>[\u0644\u0627\u0628\u062A\u0648\u0628] <strong>\u062A\u0642\u062F\u0631 \u0644\u0648\u062D\u062F\u0643 \u0628\u0633 \u0645\u062D\u062A\u0627\u062C\u0629 \u0644\u0627\u0628\u062A\u0648\u0628 \u0648\u0623\u0648\u0627\u0645\u0631</strong> (\u0627\u0644\u0623\u0648\u0627\u0645\u0631 \u0641\u064A \u0627\u0644\u0645\u0644\u062D\u0642).</li>\n<li>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] <strong>\u0627\u0637\u0644\u0628 \u0645\u0646 Instinct</strong> (\u0644\u0623\u0646\u0647\u0627 \u0645\u062D\u062A\u0627\u062C\u0629 \u0643\u0648\u062F \u0623\u0648 \u0623\u062F\u0648\u0627\u062A \u0645\u0634 \u0645\u0648\u062C\u0648\u062F\u0629 \u0639\u0646\u062F\u0643\u060C \u0623\u0648 \u062E\u0637\u0631 \u0644\u0648 \u0627\u062A\u0639\u0645\u0644\u062A \u063A\u0644\u0637).</li>\n</ul>" }, { "id": "A2", "part": "A", "title": "1. \u0627\u0644\u0635\u0648\u0631\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629: \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0646 \u0625\u064A\u0647 \u0648\u0641\u064A\u0646", "html": "<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u062D\u062A\u0629</th>\n<th>\u0641\u064A\u0646</th>\n<th>\u0628\u062A\u062A\u062D\u062F\u0651\u062B \u0625\u0632\u0627\u064A</th>\n<th>\u0645\u064A\u0646 \u064A\u0639\u0645\u0644\u0647\u0627</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639 (\u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0646\u0641\u0633\u0647)</td>\n<td>Cloudflare Pages\u060C \u0645\u0634\u0631\u0648\u0639 <code>mye-med</code>\u060C \u0627\u0644\u0639\u0646\u0648\u0627\u0646 https://mye-med.pages.dev</td>\n<td>\u0646\u0631\u0641\u0639 \u0641\u0648\u0644\u062F\u0631 <code>site/</code> \u0643\u0644\u0647 \u0628\u0623\u0645\u0631 wrangler</td>\n<td>[\u0644\u0627\u0628\u062A\u0648\u0628] \u0623\u0648 [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A]</td>\n</tr>\n<tr>\n<td>\u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 (\u0634\u0628\u0627\u062A\u0631\u060C \u0623\u0633\u0626\u0644\u0629\u060C \u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A\u060C \u062F\u0631\u0648\u0633)</td>\n<td>\u0645\u0644\u0641\u0627\u062A zip \u0627\u0633\u0645\u0647\u0627 <code>\u0627\u0644\u0645\u0627\u062F\u0629-chX-pY.zip</code> \u062C\u0648\u0651\u0647 <code>packs/</code> \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 + \u0646\u0633\u062E\u0629 \u0639\u0644\u0649 GitHub (releases) + \u0645\u0644\u0641 <code>content-index.json</code></td>\n<td>\u0646\u0636\u064A\u0641 \u0627\u0644\u0640 zip \u0648\u0646\u062D\u062F\u0651\u062B \u0627\u0644\u0640 index \u0648\u0646\u0646\u0634\u0631</td>\n<td>[\u0644\u0627\u0628\u062A\u0648\u0628] \u0644\u0644\u0642\u062F\u064A\u0645\u060C [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0644\u062F\u0631\u0648\u0633 \u0627\u0644\u062C\u062F\u064A\u062F\u0629</td>\n</tr>\n<tr>\n<td>\u0623\u0646\u062F\u0631\u0648\u064A\u062F</td>\n<td>APK \u0639\u0644\u0649 GitHub Releases (\u0645\u062B\u0644\u064B\u0627 v9.0.13)</td>\n<td>\u0646\u0628\u0646\u064A \u0648\u0646\u0648\u0642\u0651\u0639 \u0628\u0645\u0641\u062A\u0627\u062D\u0643 \u0648\u0646\u0631\u0641\u0639 Release</td>\n<td>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] (\u0645\u062D\u062A\u0627\u062C \u0623\u062F\u0648\u0627\u062A)</td>\n</tr>\n<tr>\n<td>\u0648\u064A\u0646\u062F\u0648\u0632</td>\n<td>exe (v9.0.15 / win-latest) \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A</td>\n<td>\u063A\u0627\u0644\u0628\u064B\u0627 \u0645\u0646 \u063A\u064A\u0631 \u0625\u0639\u0627\u062F\u0629 \u0628\u0646\u0627\u0621</td>\n<td>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0648 \u0627\u0644\u0634\u0643\u0644 \u0623\u0648 \u0633\u0644\u0648\u0643 \u0627\u0644\u0646\u0627\u0641\u0630\u0629 \u0627\u062A\u063A\u064A\u0631</td>\n</tr>\n<tr>\n<td>\u0628\u0648\u062A \u062A\u0644\u064A\u062C\u0631\u0627\u0645</td>\n<td>Cloudflare Worker \u0627\u0633\u0645\u0647 <code>medmaster-bot</code> (@MohammedYoussefHelper_bot)</td>\n<td>\u0632\u0631 \u0641\u064A \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 \u0644\u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0645\u062D\u062A\u0648\u0649\u060C \u0623\u0648 \u0631\u0641\u0639 \u0627\u0644\u0643\u0648\u062F</td>\n<td>[\u0644\u0648\u062D\u062F\u0643] \u0644\u0644\u0645\u062D\u062A\u0648\u0649\u060C [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0644\u0643\u0648\u062F</td>\n</tr>\n<tr>\n<td>\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 (\u062C\u0648\u062C\u0644 / \u0643\u0648\u062F \u0627\u0644\u0625\u064A\u0645\u064A\u0644)</td>\n<td>Worker \u0627\u0633\u0645\u0647 <code>mye-med-auth</code> + \u0642\u0627\u0639\u062F\u0629 \u0628\u064A\u0627\u0646\u0627\u062A D1</td>\n<td>\u0645\u0641\u064A\u0634 \u062A\u0639\u062F\u064A\u0644 \u0639\u0627\u062F\u0629</td>\n<td>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A]</td>\n</tr>\n<tr>\n<td>\u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645</td>\n<td>\u0645\u0648\u0642\u0639 \u0645\u0646\u0641\u0635\u0644 \u0639\u0644\u0649 Cloudflare Pages (\u0644\u064A\u0646\u0643 \u0641\u064A \u0627\u0644\u0642\u0633\u0645 3)</td>\n<td>\u0628\u062A\u062F\u062E\u0644 \u0628\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F</td>\n<td>[\u0644\u0648\u062D\u062F\u0643]</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0643\u0648\u062F \u0627\u0644\u0643\u0627\u0645\u0644 (\u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629)</td>\n<td>GitHub\u060C \u0645\u0633\u062A\u0648\u062F\u0639 \u062E\u0627\u0635 <code>mye-svg/mye-med-source</code></td>\n<td>\u0628\u0646\u0631\u0641\u0639 \u0646\u0633\u062E\u0629 \u0628\u0639\u062F \u0627\u0644\u062A\u063A\u064A\u064A\u0631\u0627\u062A \u0627\u0644\u0643\u0628\u064A\u0631\u0629</td>\n<td>[\u0644\u0627\u0628\u062A\u0648\u0628]</td>\n</tr>\n<tr>\n<td>\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062A\u062D\u0645\u064A\u0644\u0627\u062A \u0627\u0644\u0639\u0627\u0645</td>\n<td>GitHub <code>mye-svg/mye-med</code> (Releases \u0628\u0633)</td>\n<td>\u0646\u0631\u0641\u0639 \u0645\u0644\u0641\u0627\u062A</td>\n<td>[\u0644\u0648\u062D\u062F\u0643]/[\u0644\u0627\u0628\u062A\u0648\u0628]</td>\n</tr>\n</tbody>\n</table>\n<p><strong>\u0627\u0644\u0642\u0627\u0639\u062F\u0629 \u0627\u0644\u0630\u0647\u0628\u064A\u0629:</strong> \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0628\u064A\u062D\u0645\u0651\u0644 \u0646\u0633\u062E\u062A\u0647 \u0627\u0644\u062E\u0627\u0635\u0629 (\u062C\u0648\u0627\u0647 \u0646\u0633\u062E\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0642\u062A \u0645\u0627 \u0627\u062A\u0628\u0646\u0649). \u0648\u064A\u0646\u062F\u0648\u0632 \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A. \u064A\u0639\u0646\u064A \u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 \u0628\u064A\u0648\u0635\u0644 \u0644\u0648\u064A\u0646\u062F\u0648\u0632 \u0648\u0627\u0644\u0645\u062A\u0635\u0641\u062D \u0641\u0648\u0631\u064B\u0627\u060C \u0648\u0645\u0628\u064A\u0648\u0635\u0644\u0634 \u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u063A\u064A\u0631 \u0644\u0645\u0627 \u0646\u0628\u0646\u064A APK \u062C\u062F\u064A\u062F. \u062F\u0647 \u0627\u0644\u0633\u0628\u0628 \u0625\u0646 \u0645\u0648\u0628\u0627\u064A\u0644\u0643 \u0644\u0633\u0647 \u0628\u064A\u0639\u0631\u0636 \u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629 (\u0645\u062B\u0644\u064B\u0627 8.9.4) \u0644\u062D\u062F \u0645\u0627 \u0646\u0628\u0646\u064A \u0627\u0644\u062F\u0641\u0639\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629.</p>\n<p><strong>\u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631 \u0648\u0627\u062D\u062F \u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0648\u064A\u0646\u062F\u0648\u0632</strong> (\u0642\u0631\u0627\u0631\u0643). \u0627\u0644\u062F\u0641\u0639\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629 \u0627\u0644\u062C\u0627\u064A\u0629 \u0647\u062A\u0628\u0642\u0649 9.0.16 \u0644\u0644\u0627\u062A\u0646\u064A\u0646.</p>" }, { "id": "A3", "part": "A", "title": "2. \u0627\u0644\u0642\u0648\u0627\u0639\u062F \u0627\u0644\u0644\u064A \u0645\u0627\u0634\u064A \u0639\u0644\u064A\u0647\u0627 \u0627\u0644\u0645\u0634\u0631\u0648\u0639 (\u0645\u062A\u0646\u0633\u0627\u0647\u0627\u0634)", "html": '<ol>\n<li><strong>\u0645\u0635\u0627\u062F\u0631 \u0631\u0633\u0645\u064A\u0629 \u0623\u0648 \u0645\u0631\u062E\u0651\u0635\u0629 \u0623\u0648 \u0645\u0641\u062A\u0648\u062D\u0629 \u0628\u0633.</strong> \u0645\u0645\u0646\u0648\u0639 NC \u0648 ND (\u063A\u064A\u0631 \u062A\u062C\u0627\u0631\u064A / \u0645\u0645\u0646\u0648\u0639 \u0627\u0644\u062A\u0639\u062F\u064A\u0644). \u0627\u0644\u0627\u0633\u062A\u062B\u0646\u0627\u0621\u0627\u062A \u0627\u0644\u0644\u064A \u0623\u0646\u062A \u0648\u0627\u0641\u0642\u062A \u0639\u0644\u064A\u0647\u0627: \u0643\u062A\u0628 UCT\u060C \u0643\u062A\u0628 Primary Surgery\u060C \u0648\u0623\u0630\u0646 \u062F\u0627\u062E\u0644\u064A\u0629 \u0648\u0643\u0644\u0649 \u0645\u0646 Z-Anatomy. StatPearls \u0645\u0631\u062E\u0651\u0635 NC-ND \u0641\u0645\u064A\u0646\u0641\u0639\u0634 \u064A\u062A\u062D\u0637 \u0643\u0645\u0635\u062F\u0631 \u0645\u0633\u0645\u0648\u062D.</li>\n<li><strong>\u0645\u0645\u0646\u0648\u0639 \u0646\u0635 \u0642\u0631\u0622\u0646 \u0623\u0648 \u062D\u062F\u064A\u062B \u0623\u0648 \u0642\u0631\u0627\u0621\u0627\u062A \u0645\u0643\u062A\u0648\u0628 \u0628\u0646\u0645\u0648\u0630\u062C \u0630\u0643\u0627\u0621 \u0627\u0635\u0637\u0646\u0627\u0639\u064A.</strong> \u0645\u0645\u0646\u0648\u0639 \u062A\u0644\u0645\u0633 \u0646\u0635 \u0627\u0644\u062A\u062C\u0648\u064A\u062F \u0623\u0648 \u062A\u0644\u0648\u064A\u0646\u0647.</li>\n<li><strong>\u0644\u0627 \u0634\u0631\u0627\u0621 \u0623\u064A \u062D\u0627\u062C\u0629\u060C \u0623\u062F\u0648\u0627\u062A \u0645\u062C\u0627\u0646\u064A\u0629 \u0628\u0633\u060C \u0648\u0645\u0641\u064A\u0634 \u0628\u0646\u064A\u0629 \u0645\u062F\u0641\u0648\u0639\u0629.</strong> \u0623\u064A \u062D\u0627\u062C\u0629 \u0644\u064A\u0647\u0627 \u062A\u0643\u0644\u0641\u0629 \u0647\u062A\u0644\u0627\u0642\u064A\u0647\u0627 \u0645\u0643\u062A\u0648\u0628\u0629 "\u062A\u0643\u0644\u0641\u0629" \u0641\u064A \u0627\u0644\u062F\u0644\u064A\u0644.</li>\n<li><strong>\u0627\u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u064A\u062A\u0628\u0646\u064A\u0634 \u0648\u0644\u0627 \u064A\u0646\u0632\u0644 \u063A\u064A\u0631 \u0628\u0643\u0644\u0645\u062A\u0643 \u0627\u0644\u0635\u0631\u064A\u062D\u0629.</strong></li>\n<li><strong>\u0645\u0645\u0646\u0648\u0639 \u0645\u0633\u062D \u0623\u064A \u0645\u0644\u0641 \u0645\u0646 \u0627\u0644\u0640 releases</strong> (content-v1 \u0648 prophets-v1 \u0648 horror-v1 \u0648 sakina-v1 \u0648 tajweed-v1) \u0645\u0646 \u063A\u064A\u0631 \u0645\u0648\u0627\u0641\u0642\u062A\u0643. \u0644\u0648 \u0645\u0644\u0641 \u0645\u062D\u062A\u0627\u062C \u064A\u062A\u0628\u062F\u0651\u0644 \u0628\u0646\u0641\u0633 \u0627\u0644\u0627\u0633\u0645\u060C \u0627\u0644\u0642\u062F\u064A\u0645 \u0628\u064A\u062A\u0633\u0645\u0651\u0649 <code>old-vN-\u0627\u0644\u0627\u0633\u0645</code> \u0648\u0628\u064A\u0641\u0636\u0644 \u0645\u0648\u062C\u0648\u062F. \u0627\u0644\u0625\u0636\u0627\u0641\u0629 \u0645\u0633\u0645\u0648\u062D\u0629 \u062F\u0627\u064A\u0645\u064B\u0627.</li>\n<li><strong>\u0642\u0627\u0639\u062F\u062A\u0643 \u0627\u0644\u0623\u062E\u064A\u0631\u0629 (18:24): \u0645\u062A\u0645\u0633\u062D\u0634 \u0627\u0644\u0642\u062F\u064A\u0645. \u0627\u0644\u062C\u062F\u064A\u062F \u0628\u064A\u062A\u0636\u0627\u0641 \u062C\u0646\u0628\u0647.</strong> \u0634\u0648\u0641 \u0627\u0644\u0642\u0633\u0645 6.</li>\n<li>\u0623\u0633\u0639\u0627\u0631 \u0627\u0644\u0623\u062F\u0648\u064A\u0629 "\u0625\u0631\u0634\u0627\u062F\u064A\u0629\u060C \u0631\u0627\u062C\u0639 \u0627\u0644\u0635\u064A\u062F\u0644\u064A / \u0647\u064A\u0626\u0629 \u0627\u0644\u062F\u0648\u0627\u0621 \u0627\u0644\u0645\u0635\u0631\u064A\u0629". \u062A\u0633\u062C\u064A\u0644 \u062D\u0642\u0648\u0642 \u0627\u0644\u0645\u0644\u0643\u064A\u0629 \u0641\u064A EGIPA \u0645\u062D\u062A\u0627\u062C \u0645\u0648\u0627\u0641\u0642\u062A\u0643.</li>\n<li>\u0628\u0639\u062F \u0623\u064A \u0646\u0634\u0631: \u0634\u063A\u0651\u0644 \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629 <code>node DH.js</code>. \u0644\u0627\u0632\u0645 \u064A\u0637\u0644\u0639 <strong>cards 559</strong> \u0648 <strong>open fails 0</strong>.</li>\n</ol>' }, { "id": "A4", "part": "A", "title": "3. \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 (Control panel)", "html": "<p><strong>\u0627\u0644\u0644\u064A\u0646\u0643:</strong> https://mye-ctl-02372ecdc6cf.pages.dev/ (\u0644\u064A\u0646\u0643 \u0633\u0631\u0651\u064A\u060C \u0645\u062A\u062D\u0637\u0648\u0634 \u0641\u064A \u0623\u064A \u0635\u0641\u062D\u0629 \u0639\u0627\u0645\u0629). \u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0627\u0644\u0644\u064A \u0627\u062E\u062A\u0631\u062A\u0647 \u0645\u062D\u0641\u0648\u0638 \u0641\u064A \u0627\u0644\u062E\u0632\u0646\u0629. \u0644\u0648 \u0646\u0633\u064A\u062A\u0647 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u063A\u064A\u0651\u0631\u0647 (\u0628\u064A\u062A\u063A\u064A\u0651\u0631 \u0639\u0646 \u0637\u0631\u064A\u0642 \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629\u060C \u0645\u0634 \u0628\u0627\u0644\u0634\u0627\u062A).</p>\n<p><strong>\u0645\u0644\u062D\u0648\u0638\u0629 \u0645\u0647\u0645\u0629:</strong> \u0623\u0646\u0627 \u0645\u0627 \u062C\u0631\u0651\u0628\u062A\u0634 \u062A\u0633\u062C\u064A\u0644 \u062F\u062E\u0648\u0644 \u062D\u0642\u064A\u0642\u064A \u0644\u0644\u0648\u062D\u0629 \u0628\u0628\u0627\u0633\u0648\u0631\u062F\u0643 (\u062C\u0631\u0651\u0628\u062A \u0627\u0644\u0635\u0641\u062D\u0627\u062A \u0648\u0627\u0644\u0632\u0631\u0627\u0631 \u0645\u0646 \u063A\u064A\u0631 \u062F\u062E\u0648\u0644). \u0623\u064A \u062D\u0627\u062C\u0629 \u062A\u062D\u062A \u0645\u0628\u0646\u064A\u0629 \u0639\u0644\u0649 \u0627\u0644\u0644\u064A \u0627\u0644\u0635\u0641\u062D\u0629 \u0628\u062A\u0639\u0631\u0636\u0647\u060C \u0641\u0644\u0648 \u0632\u0631\u0627\u0631 \u0645\u0634\u062A\u063A\u0644\u0634 \u0642\u0648\u0644\u0651\u064A \u0628\u0627\u0644\u0638\u0628\u0637 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0644\u064A \u0638\u0647\u0631\u062A\u0644\u0643.</p>\n<p>\u0627\u0644\u0623\u0642\u0633\u0627\u0645 \u0627\u0644\u0645\u0648\u062C\u0648\u062F\u0629 \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629 (\u0628\u0646\u0641\u0633 \u0639\u0646\u0627\u0648\u064A\u0646\u0647\u0627):</p>\n<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u0642\u0633\u0645</th>\n<th>\u0628\u064A\u0639\u0645\u0644 \u0625\u064A\u0647</th>\n<th>\u062A\u0633\u062A\u062E\u062F\u0645\u0647 \u0625\u0645\u062A\u0649</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u{1F465} \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646 \u0641\u064A \u0627\u0644\u0628\u0648\u062A</td>\n<td>\u0639\u062F\u062F \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646</td>\n<td>\u062A\u062A\u0627\u0628\u0639 \u0627\u0644\u0646\u0645\u0648</td>\n</tr>\n<tr>\n<td>\u{1F517} \u0631\u0648\u0627\u0628\u0637 \u0627\u0644\u062A\u062D\u0645\u064A\u0644</td>\n<td>\u0644\u064A\u0646\u0643\u0627\u062A \u062A\u0646\u0632\u064A\u0644 \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0648\u064A\u0646\u062F\u0648\u0632 \u0627\u0644\u0644\u064A \u0628\u062A\u0638\u0647\u0631 \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>\u0628\u0639\u062F \u0643\u0644 \u0625\u0635\u062F\u0627\u0631 \u062C\u062F\u064A\u062F</td>\n</tr>\n<tr>\n<td>\u{1F4E2} \u0634\u0631\u064A\u0637 \u0627\u0644\u0625\u0639\u0644\u0627\u0646 \u0641\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642</td>\n<td>\u0631\u0633\u0627\u0644\u0629 \u062A\u0638\u0647\u0631 \u0644\u0643\u0644 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646 \u0641\u0648\u0642</td>\n<td>\u062E\u0628\u0631 \u0645\u0647\u0645 \u0623\u0648 \u0635\u064A\u0627\u0646\u0629</td>\n</tr>\n<tr>\n<td>\u{1F9E9} \u0625\u0638\u0647\u0627\u0631 \u0627\u0644\u0623\u0642\u0633\u0627\u0645 / \u0623\u0642\u0633\u0627\u0645 \u0625\u0636\u0627\u0641\u064A\u0629</td>\n<td>\u0625\u062E\u0641\u0627\u0621 \u0648\u0625\u0638\u0647\u0627\u0631 \u0623\u0642\u0633\u0627\u0645 \u0645\u0646 \u0627\u0644\u062A\u0637\u0628\u064A\u0642</td>\n<td>\u0642\u0633\u0645 \u0644\u0633\u0647 \u0645\u0634 \u062C\u0627\u0647\u0632</td>\n</tr>\n<tr>\n<td>\u{1F916} \u0627\u0644\u0628\u0648\u062A + \u0625\u064A\u0642\u0627\u0641 \u0623\u0648\u0627\u0645\u0631 \u0627\u0644\u0628\u0648\u062A \u0645\u0624\u0642\u062A\u064B\u0627</td>\n<td>\u062A\u062D\u0643\u0645 \u0641\u064A \u0627\u0644\u0628\u0648\u062A</td>\n<td>\u0644\u0648 \u0623\u0645\u0631 \u0628\u064A\u0639\u0645\u0644 \u0645\u0634\u0643\u0644\u0629</td>\n</tr>\n<tr>\n<td>\u{1F4E3} \u0625\u0631\u0633\u0627\u0644 \u0625\u0634\u0639\u0627\u0631 \u0644\u0644\u0643\u0644</td>\n<td>\u0631\u0633\u0627\u0644\u0629 \u0644\u0643\u0644 \u0645\u0634\u062A\u0631\u0643\u064A \u0627\u0644\u0628\u0648\u062A</td>\n<td>\u0625\u0639\u0644\u0627\u0646 \u062A\u062D\u062F\u064A\u062B</td>\n</tr>\n<tr>\n<td>\u{1F5C2} \u0625\u062F\u0627\u0631\u0629 \u0627\u0644\u0645\u062D\u062A\u0648\u0649: \u0625\u062E\u0641\u0627\u0621 / \u062A\u0631\u062A\u064A\u0628 / \u0625\u0639\u0627\u062F\u0629 \u062A\u0633\u0645\u064A\u0629</td>\n<td>\u064A\u062A\u062D\u0643\u0645 \u0641\u064A \u0638\u0647\u0648\u0631 \u0648\u062A\u0631\u062A\u064A\u0628 \u0648\u0623\u0633\u0645\u0627\u0621 \u0627\u0644\u0645\u0648\u0627\u062F \u0648\u0627\u0644\u0623\u062C\u0632\u0627\u0621</td>\n<td>\u062A\u062E\u0641\u064A \u062C\u0632\u0621 \u0641\u064A\u0647 \u0645\u0634\u0643\u0644\u0629 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u0645\u0633\u062D\u0647</td>\n</tr>\n<tr>\n<td>\u{1F6E0} \u0648\u0636\u0639 \u0627\u0644\u0635\u064A\u0627\u0646\u0629</td>\n<td>\u064A\u0642\u0641\u0644 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0628\u0631\u0633\u0627\u0644\u0629</td>\n<td>\u0648\u0642\u062A \u0646\u0634\u0631 \u0643\u0628\u064A\u0631</td>\n</tr>\n<tr>\n<td>\u2B06 \u0627\u0644\u062D\u062F \u0627\u0644\u0623\u062F\u0646\u0649 \u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 + \u0644\u064A\u0646\u0643 \u062A\u062D\u062F\u064A\u062B \u0644\u0643\u0644 \u0646\u0638\u0627\u0645</td>\n<td>\u064A\u062C\u0628\u0631 \u0627\u0644\u0646\u0633\u062E \u0627\u0644\u0642\u062F\u064A\u0645\u0629 \u062A\u062D\u062F\u0651\u062B</td>\n<td>\u0628\u0639\u062F \u0625\u0635\u062F\u0627\u0631 \u0641\u064A\u0647 \u0625\u0635\u0644\u0627\u062D \u0645\u0647\u0645</td>\n</tr>\n<tr>\n<td>\u{1F4CC} \u0643\u0627\u0631\u062A \u0645\u0645\u064A\u0632 \u0641\u064A \u0627\u0644\u0635\u0641\u062D\u0629 \u0627\u0644\u0631\u0626\u064A\u0633\u064A\u0629</td>\n<td>\u064A\u0628\u0631\u0632 \u062D\u0627\u062C\u0629 \u062C\u062F\u064A\u062F\u0629</td>\n<td>\u0625\u0637\u0644\u0627\u0642 \u0642\u0633\u0645 \u062C\u062F\u064A\u062F</td>\n</tr>\n<tr>\n<td>\u{1F5D3} \u0625\u0639\u0644\u0627\u0646\u0627\u062A \u0645\u062C\u062F\u0648\u0644\u0629</td>\n<td>\u0625\u0639\u0644\u0627\u0646\u0627\u062A \u0628\u0645\u064A\u0639\u0627\u062F</td>\n<td>\u062D\u0645\u0644\u0629</td>\n</tr>\n<tr>\n<td>\u{1F393} \u0625\u062E\u0641\u0627\u0621 \u0623\u062C\u0632\u0627\u0621 \u0627\u0644\u062F\u0631\u0627\u0633\u0627\u062A \u0627\u0644\u0639\u0644\u064A\u0627</td>\n<td>\u064A\u062E\u0641\u064A \u0623\u062C\u0632\u0627\u0621 PG</td>\n<td>\u062C\u0632\u0621 \u0645\u062D\u062A\u0627\u062C \u0645\u0631\u0627\u062C\u0639\u0629</td>\n</tr>\n<tr>\n<td>\u{1F916} \u062A\u062D\u062F\u064A\u062B \u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0628\u0648\u062A \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>\u064A\u062E\u0644\u064A \u0627\u0644\u0628\u0648\u062A \u064A\u062A\u0639\u0644\u0645 \u0627\u0644\u0634\u0628\u0627\u062A\u0631 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>\u0628\u0639\u062F \u0643\u0644 \u062F\u0641\u0639\u0629 \u0645\u062D\u062A\u0648\u0649</td>\n</tr>\n<tr>\n<td>\u{1FA7A} \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629 (\u0642\u0631\u0627\u0621\u0629 \u0641\u0642\u0637)</td>\n<td>\u064A\u0641\u062D\u0635 \u0625\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0633\u0644\u064A\u0645</td>\n<td>\u0628\u0639\u062F \u0623\u064A \u0646\u0634\u0631</td>\n</tr>\n<tr>\n<td>\u{1F4CA} \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646 \u0648\u0627\u0644\u0625\u062D\u0635\u0627\u0626\u064A\u0627\u062A</td>\n<td>\u0623\u0631\u0642\u0627\u0645 \u0627\u0633\u062A\u062E\u062F\u0627\u0645</td>\n<td>\u0645\u062A\u0627\u0628\u0639\u0629</td>\n</tr>\n<tr>\n<td>\u0623\u0633\u0639\u0627\u0631 \u0627\u0644\u0623\u062F\u0648\u064A\u0629: \u0628\u0644\u0627\u063A\u0627\u062A \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646</td>\n<td>\u0628\u0644\u0627\u063A\u0627\u062A \u0623\u0633\u0639\u0627\u0631 \u0645\u0646 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646\u060C \u062A\u0642\u0628\u0644 \u0623\u0648 \u062A\u0631\u0641\u0636</td>\n<td>\u0645\u0631\u0627\u062C\u0639\u0629</td>\n</tr>\n<tr>\n<td>\u{1F4DC} \u0622\u062E\u0631 \u0627\u0644\u062A\u063A\u064A\u064A\u0631\u0627\u062A</td>\n<td>\u0633\u062C\u0644 \u0628\u0627\u0644\u062A\u063A\u064A\u064A\u0631\u0627\u062A</td>\n<td>\u062A\u0639\u0631\u0641 \u0625\u064A\u0647 \u0627\u062A\u063A\u064A\u0651\u0631</td>\n</tr>\n</tbody>\n</table>\n<p><strong>\u0642\u0627\u0639\u062F\u0629:</strong> \u0643\u0644 \u062D\u0627\u062C\u0629 \u0628\u062A\u0639\u0645\u0644\u0647\u0627 \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629 (\u0625\u062E\u0641\u0627\u0621\u060C \u062A\u0631\u062A\u064A\u0628\u060C \u0635\u064A\u0627\u0646\u0629) <strong>\u0628\u062A\u062A\u062D\u0641\u0638 \u0641\u064A \u0625\u0639\u062F\u0627\u062F\u0627\u062A\u060C \u0645\u0634 \u0628\u062A\u0645\u0633\u062D \u0645\u0644\u0641\u0627\u062A</strong>. \u064A\u0639\u0646\u064A \u062A\u0631\u062C\u0639 \u0641\u064A\u0647\u0627 \u0628\u0633\u0647\u0648\u0644\u0629. \u062F\u064A \u0623\u0623\u0645\u0646 \u0637\u0631\u064A\u0642\u0629 \u062A\u062A\u062D\u0643\u0645 \u0628\u064A\u0647\u0627 \u0645\u0646 \u063A\u064A\u0631 \u0623\u0648\u0627\u0645\u0631.</p>" }, { "id": "A5", "part": "A", "title": "4. \u0645\u0647\u0627\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649: \u0625\u0632\u0627\u064A \u062A\u0636\u064A\u0641 \u0623\u064A \u062D\u0627\u062C\u0629", "html": '<h3>4.1 \u0641\u0647\u0645 \u0627\u0644\u0628\u0646\u064A\u0629 (3 \u062F\u0642\u0627\u064A\u0642\u060C \u0636\u0631\u0648\u0631\u064A)</h3>\n<ul>\n<li><strong>\u0645\u0627\u062F\u0629 (Subject):</strong> \u0645\u062B\u0644 \u0627\u0644\u0628\u0627\u062B\u0648\u0644\u0648\u062C\u064A. \u0644\u064A\u0647\u0627 id \u0642\u0635\u064A\u0631 (<code>pat</code> \u0645\u062B\u0644\u064B\u0627) \u0648\u0627\u0633\u0645 \u0639\u0631\u0628\u064A \u0648\u0625\u0646\u062C\u0644\u064A\u0632\u064A.</li>\n<li><strong>\u0641\u0635\u0644 (Chapter):</strong> \u062C\u0648\u0647 \u0627\u0644\u0645\u0627\u062F\u0629\u060C \u0628\u0631\u0642\u0645 (1\u060C 2\u060C 3...). \u0623\u0633\u0645\u0627\u0621 \u0627\u0644\u0641\u0635\u0648\u0644 \u0645\u0643\u062A\u0648\u0628\u0629 \u0641\u064A <code>index.html</code> \u0641\u064A \u0642\u0648\u0627\u064A\u0645 \u0627\u0633\u0645\u0647\u0627 <code>CH_...</code> (\u0643\u0644 \u0639\u0646\u0635\u0631: [\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0625\u0646\u062C\u0644\u064A\u0632\u064A\u060C \u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0639\u0631\u0628\u064A]).</li>\n<li><strong>\u062C\u0632\u0621 (Part):</strong> \u062C\u0648\u0647 \u0627\u0644\u0641\u0635\u0644 (1\u060C 2\u060C 3). \u0643\u0644 \u062C\u0632\u0621 = \u0645\u0644\u0641 zip \u0627\u0633\u0645\u0647 <strong><code>\u0627\u0644\u0645\u0627\u062F\u0629-ch&lt;\u0631\u0642\u0645 \u0627\u0644\u0641\u0635\u0644&gt;-p&lt;\u0631\u0642\u0645 \u0627\u0644\u062C\u0632\u0621&gt;.zip</code></strong> (\u0645\u062B\u0644\u064B\u0627 <code>pgcard-ch1-p2.zip</code>).</li>\n<li><strong>\u062F\u0631\u0633 (Lesson):</strong> \u0627\u0644\u0634\u0643\u0644 \u0627\u0644\u062C\u062F\u064A\u062F: \u0643\u0644 \u062C\u0632\u0621 \u0641\u064A\u0647 6 \u062F\u0631\u0648\u0633\u060C \u0643\u0644 \u062F\u0631\u0633 PDF (\u0635\u0641\u062D\u062A\u064A\u0646) + \u0641\u064A\u062F\u064A\u0648 \u0645\u0624\u0643\u064E\u0651\u062F \u0623\u0648 "no video yet".</li>\n<li><strong>\u0645\u0644\u0641 <code>content-index.json</code>:</strong> \u0627\u0644\u0641\u0647\u0631\u0633. \u0628\u064A\u0642\u0648\u0644 \u0644\u0644\u062A\u0637\u0628\u064A\u0642 \u0625\u064A\u0647 \u0627\u0644\u0623\u062C\u0632\u0627\u0621 \u0627\u0644\u0645\u0648\u062C\u0648\u062F\u0629 \u0648\u0641\u064A\u0647\u0627 \u0625\u064A\u0647. \u0645\u0646 \u063A\u064A\u0631\u0647 \u0627\u0644\u062C\u0632\u0621 \u0645\u0634 \u0628\u064A\u0638\u0647\u0631.</li>\n<li><strong>\u0645\u0633\u0627\u0631 \u0627\u0644\u0645\u0627\u062F\u0629 \u0648\u0627\u0644\u0641\u0635\u0644 \u0648\u0627\u0644\u062C\u0632\u0621:</strong> <code>\u0627\u0644\u0645\u0627\u062F\u0629/\u0627\u0644\u0641\u0635\u0644/\u0627\u0644\u062C\u0632\u0621</code>\u060C \u0648\u0645\u0648\u0627\u062F \u0627\u0644\u062F\u0631\u0627\u0633\u0627\u062A \u0627\u0644\u0639\u0644\u064A\u0627 \u0644\u064A\u0647\u0627 id \u0628\u064A\u0628\u062F\u0623 \u0628\u0640 <code>pg</code> (\u0645\u062B\u0644\u064B\u0627 <code>pgcard</code>). \u0633\u0644\u0633\u0644\u0629 \u0627\u0644\u0637\u0648\u0627\u0631\u0626 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0627\u0633\u0645\u0647\u0627 <code>pger</code>\u060C \u0648\u0627\u0644\u0642\u062F\u064A\u0645\u0629 <code>pgemer</code> (\u0627\u0644\u0642\u062F\u064A\u0645\u0629 \u0645\u062A\u062A\u0644\u0645\u0633\u0634).</li>\n</ul>\n<h3>4.2 \u0625\u0636\u0627\u0641\u0629 \u062C\u0632\u0621 \u062C\u062F\u064A\u062F (\u0634\u0628\u062A\u0631 / \u062F\u0631\u0633)</h3>\n<p>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] <strong>\u0644\u062F\u0631\u0648\u0633 \u0627\u0644\u0634\u0643\u0644 \u0627\u0644\u062C\u062F\u064A\u062F:</strong> \u0627\u0628\u0639\u062A \u0644\u0640 Instinct \u0627\u0644\u0640 zip \u0627\u0644\u0644\u064A \u0637\u0644\u0639 \u0645\u0646 \u0641\u0631\u064A\u0642 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 (Builder) \u0648\u0645\u0639\u0627\u0647 \u0631\u0648\u0627\u0628\u0637 \u0627\u0644\u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A. \u0628\u064A\u062A\u0639\u0645\u0644: \u0641\u062D\u0635 (\u0625\u0646\u062C\u0644\u064A\u0632\u064A \u0628\u0633\u060C \u0645\u0641\u064A\u0634 StatPearls\u060C \u0627\u0644\u0641\u064A\u062F\u064A\u0648 \u0645\u0624\u0643\u0651\u062F)\u060C \u062F\u0645\u062C \u0641\u064A \u0627\u0644\u0641\u0647\u0631\u0633\u060C \u0646\u0634\u0631 \u0639\u0644\u0649 \u0645\u0639\u0627\u064A\u0646\u0629\u060C \u062A\u062C\u0631\u0628\u0629\u060C \u0646\u0634\u0631 \u0646\u0647\u0627\u0626\u064A\u060C \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629\u060C \u0648\u062A\u0642\u0631\u064A\u0631 \u0641\u064A\u0647 \u0631\u0642\u0645 \u0627\u0644\u0646\u0634\u0631 \u0648\u0631\u0642\u0645 \u0627\u0644\u0631\u062C\u0648\u0639.\n[\u0644\u0627\u0628\u062A\u0648\u0628] <strong>\u0644\u0644\u0634\u0643\u0644 \u0627\u0644\u0642\u062F\u064A\u0645 (\u0623\u0633\u0626\u0644\u0629 \u0648\u0634\u0631\u062D):</strong> <code>tools/pharm_add.py</code> \u0648 <code>hist_add3.py</code> \u0628\u064A\u0636\u064A\u0641\u0648\u0627 \u0623\u0633\u0626\u0644\u0629 \u0644\u062C\u0632\u0621 \u0645\u0648\u062C\u0648\u062F. \u0627\u0644\u0623\u0648\u0627\u0645\u0631 \u0641\u064A \u0627\u0644\u0645\u0644\u062D\u0642 (\u0627\u0644\u062C\u0632\u0621 5).\n<strong>\u0645\u0644\u062D\u0648\u0638\u0629 \u0635\u0631\u064A\u062D\u0629:</strong> \u0623\u062F\u0627\u0629 \u0628\u0646\u0627\u0621 \u062D\u0632\u0645 \u0627\u0644\u0634\u0643\u0644 \u0627\u0644\u062C\u062F\u064A\u062F (<code>batch.py</code>) \u0645\u0648\u062C\u0648\u062F\u0629 \u0641\u064A \u0628\u064A\u0626\u0629 Instinct \u0645\u0634 \u0641\u064A \u0627\u0644\u0645\u0633\u062A\u0648\u062F\u0639. \u0644\u0648 \u0639\u0627\u064A\u0632 \u062A\u0634\u063A\u0651\u0644\u0647\u0627 \u0628\u0646\u0641\u0633\u0643 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u0636\u064A\u0641\u0647\u0627 \u0644\u0644\u0645\u0633\u062A\u0648\u062F\u0639\u060C \u0628\u0633 \u0645\u0634 \u0645\u062C\u0631\u0651\u0628 \u062A\u0634\u063A\u064A\u0644\u0647\u0627 \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632.</p>\n<h3>4.3 \u0625\u0636\u0627\u0641\u0629 \u0641\u0635\u0644 \u062C\u062F\u064A\u062F \u0644\u0645\u0627\u062F\u0629 \u0645\u0648\u062C\u0648\u062F\u0629</h3>\n<ol>\n<li>\u0623\u0636\u0641 \u0639\u0646\u0635\u0631 \u0641\u064A \u0622\u062E\u0631 \u0642\u0627\u0626\u0645\u0629 <code>CH_...</code> \u0628\u062A\u0627\u0639\u0629 \u0627\u0644\u0645\u0627\u062F\u0629: <code>["Chapter Name","\u0627\u0633\u0645 \u0627\u0644\u0641\u0635\u0644"]</code> (\u0622\u062E\u0631 \u0639\u0646\u0635\u0631 = \u0631\u0642\u0645 \u0627\u0644\u0641\u0635\u0644 \u0627\u0644\u062A\u0627\u0644\u064A).</li>\n<li>\u0627\u0631\u0641\u0639 \u0623\u062C\u0632\u0627\u0621 \u0627\u0644\u0641\u0635\u0644 \u0628\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0635\u062D\u064A\u062D (<code>\u0627\u0644\u0645\u0627\u062F\u0629-chN-pM.zip</code>) \u0648\u062D\u062F\u0651\u062B <code>content-index.json</code>.</li>\n<li>\u0627\u0646\u0634\u0631 \u0645\u0639\u0627\u064A\u0646\u0629 \u0648\u0627\u0641\u062A\u062D \u0627\u0644\u0645\u0627\u062F\u0629 \u0648\u062A\u0623\u0643\u062F \u0625\u0646 \u0627\u0644\u0641\u0635\u0644 \u0638\u0627\u0647\u0631 \u0648\u0639\u062F\u0651\u0627\u062F\u0647 \u0635\u062D.\n<strong>\u062D\u0627\u062C\u0629 \u0627\u062A\u0639\u0645\u0644\u062A \u0627\u0644\u0646\u0647\u0627\u0631\u062F\u0647:</strong> 19 \u0641\u0635\u0644 \u0643\u0627\u0646\u062A \u0645\u0648\u062C\u0648\u062F\u0629 \u0641\u064A \u0627\u0644\u0628\u064A\u0627\u0646\u0627\u062A \u0648\u0645\u0634 \u0645\u0639\u0644\u0646\u0629 \u0641\u064A \u0627\u0644\u0642\u0648\u0627\u0626\u0645\u060C \u0627\u062A\u0636\u0627\u0641\u062A \u0628\u0623\u0633\u0645\u0627\u0621 \u0645\u0624\u0642\u062A\u0629 "Chapter N / \u0627\u0644\u0641\u0635\u0644 N" (\u0645\u0641\u064A\u0634 \u0623\u0633\u0645\u0627\u0621 \u062D\u0642\u064A\u0642\u064A\u0629 \u0641\u064A \u0627\u0644\u0628\u064A\u0627\u0646\u0627\u062A). \u062A\u0642\u062F\u0631 \u062A\u0628\u0639\u062A\u0644\u064A \u0627\u0644\u0623\u0633\u0645\u0627\u0621 \u0627\u0644\u062D\u0642\u064A\u0642\u064A\u0629 \u0648\u0647\u062A\u062A\u0628\u062F\u0651\u0644.</li>\n</ol>\n<h3>4.4 \u0625\u0636\u0627\u0641\u0629 \u0645\u0627\u062F\u0629 \u062C\u062F\u064A\u062F\u0629</h3>\n<ol>\n<li>\u0623\u0636\u0641 \u0633\u0637\u0631 \u0641\u064A <code>DATA</code> (\u0623\u0648 \u0642\u0627\u064A\u0645\u0629 <code>PG</code> \u0644\u0644\u062F\u0631\u0627\u0633\u0627\u062A \u0627\u0644\u0639\u0644\u064A\u0627) \u0641\u064A <code>site/index.html</code>: <code>{id:"xyz",n:{ar:"\u0627\u0644\u0627\u0633\u0645",en:"Name"},c:CH_XYZ}</code> \u0648\u0639\u0631\u0651\u0641 <code>const CH_XYZ=[...]</code>.</li>\n<li>\u0644\u0648 \u062F\u0631\u0627\u0633\u0627\u062A \u0639\u0644\u064A\u0627\u060C \u0623\u0636\u0641 \u0643\u0645\u0627\u0646 \u0641\u064A <code>PGLINK</code> \u0644\u0648 \u0644\u064A\u0647\u0627 \u0631\u0628\u0637.</li>\n<li>\u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0628\u0623\u0633\u0645\u0627\u0621 <code>xyz-chN-pM.zip</code> + \u0627\u0644\u0641\u0647\u0631\u0633.</li>\n<li>\u0645\u0639\u0627\u064A\u0646\u0629\u060C \u0627\u062E\u062A\u0628\u0627\u0631\u060C \u0646\u0634\u0631. \u0644\u0648 \u0627\u0644\u0645\u0627\u062F\u0629 \u0647\u062A\u062A\u0639\u0645\u0644 \u0641\u064A \u0627\u0644\u0628\u0648\u062A: \u0632\u0631 "\u062A\u062D\u062F\u064A\u062B \u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0628\u0648\u062A" \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629.\n[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0648 \u0627\u0644\u062D\u0627\u062C\u0629 \u062F\u064A \u0627\u062A\u0639\u0645\u0644\u062A \u063A\u0644\u0637\u060C \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0645\u0643\u0646 \u064A\u0628\u0648\u0651\u0638 \u0643\u0644\u0647 (\u0645\u0644\u0641 \u0648\u0627\u062D\u062F \u0643\u0628\u064A\u0631)\u060C \u0641\u0627\u0644\u0623\u0641\u0636\u0644 \u062A\u0637\u0644\u0628\u0647\u0627 \u0645\u0646\u064A\u060C \u062E\u0635\u0648\u0635\u064B\u0627 \u0625\u0646\u064A \u0628\u0639\u0645\u0644 \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0648\u0645\u0639\u0627\u064A\u0646\u0629 \u0642\u0628\u0644 \u0623\u064A \u0646\u0634\u0631.</li>\n</ol>\n<h3>4.5 \u0625\u0636\u0627\u0641\u0629 \u0641\u064A\u062F\u064A\u0648</h3>\n<ul>\n<li><strong>\u0641\u064A\u062F\u064A\u0648 \u0644\u062F\u0631\u0633 (\u064A\u0648\u062A\u064A\u0648\u0628):</strong> \u0628\u064A\u062A\u0643\u062A\u0628 \u0641\u064A \u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u062C\u0632\u0621 (<code>lesson_videos</code>: \u0631\u0642\u0645 \u0627\u0644\u062F\u0631\u0633\u060C \u0627\u0644\u0631\u0627\u0628\u0637\u060C \u0627\u0644\u0639\u0646\u0648\u0627\u0646). \u0634\u0631\u0637: \u0627\u0644\u0631\u0627\u0628\u0637 <strong>\u0645\u062A\u0623\u0643\u062F</strong> \u0625\u0646\u0647 \u0634\u063A\u0627\u0644 \u0648\u064A\u062E\u0635 \u0627\u0644\u062F\u0631\u0633. <strong>\u0645\u0645\u0646\u0648\u0639 \u0623\u062E\u062A\u0631\u0639 \u0644\u064A\u0646\u0643.</strong> \u0644\u0648 \u0645\u0641\u064A\u0634: "no video yet".</li>\n<li><strong>\u0641\u064A\u062F\u064A\u0648 \u0631\u0639\u0628 / \u062A\u062C\u0648\u064A\u062F / \u0633\u0643\u064A\u0646\u0629 / \u0623\u0646\u0628\u064A\u0627\u0621:</strong> \u0627\u0644\u0641\u064A\u062F\u064A\u0648 (mp4) \u0648\u0627\u0644\u0635\u0648\u0631\u0629 (jpg) \u0628\u064A\u062A\u0631\u0641\u0639\u0648\u0627 \u0639\u0644\u0649 GitHub \u0641\u064A release \u0645\u062E\u0635\u0648\u0635 (<code>horror-v1</code>\u060C <code>tajweed-v1</code>\u060C <code>sakina-v1</code>\u060C <code>prophets-v1</code>) \u0628\u0627\u0633\u0645 \u062B\u0627\u0628\u062A\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0628\u062A\u062A\u0636\u0627\u0641 <strong>\u0633\u0637\u0631</strong> \u0641\u064A \u0645\u0644\u0641 \u0627\u0644\u0628\u064A\u0627\u0646\u0627\u062A (<code>data/horror-videos.json</code> \u0648\u0647\u0643\u0630\u0627) \u0641\u064A\u0647 \u0627\u0644\u0639\u0646\u0648\u0627\u0646 \u0648\u0627\u0644\u0645\u062F\u0629 \u0648\u0627\u0644\u0645\u0635\u0627\u062F\u0631. \u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u0631\u0639\u0628 \u0644\u0627\u0632\u0645 \u064A\u0628\u0642\u0649 \u0639\u0644\u064A\u0647\u0627 \u0639\u0644\u0627\u0645\u0629 "\u0630\u0643\u0627\u0621 \u0627\u0635\u0637\u0646\u0627\u0639\u064A"\u060C \u0648\u0627\u0644\u0645\u0635\u0627\u062F\u0631 \u0638\u0627\u0647\u0631\u0629\u060C \u0648\u0639\u0628\u0627\u0631\u0629 "\u0644\u0645 \u062A\u062A\u0645 \u0645\u0631\u0627\u062C\u0639\u0629 \u0627\u0644\u0641\u064A\u062F\u064A\u0648 \u0628\u0627\u0644\u0627\u0633\u062A\u0645\u0627\u0639 \u0627\u0644\u0643\u0627\u0645\u0644 \u0645\u0646 \u0634\u062E\u0635". \u0645\u0641\u064A\u0634 \u0627\u062F\u0651\u0639\u0627\u0621 \u062E\u0627\u0631\u0642.</li>\n<li>[\u0644\u0648\u062D\u062F\u0643] \u0644\u0648 \u0627\u0644\u0641\u064A\u062F\u064A\u0648 \u0645\u062C\u0631\u062F \u0644\u064A\u0646\u0643 \u064A\u0648\u062A\u064A\u0648\u0628 \u0648\u0645\u062D\u062A\u0627\u062C \u062A\u0636\u064A\u0641\u0647 \u0641\u064A \u0645\u0643\u0627\u0646 \u0645\u0639\u064A\u0646\u060C \u0627\u0628\u0639\u062A\u0644\u064A \u0627\u0644\u0644\u064A\u0646\u0643 \u0648\u0627\u0644\u0645\u0643\u0627\u0646.</li>\n<li><strong>\u062D\u0627\u062C\u0629 \u062A\u0639\u0645\u0644\u0647\u0627 \u0628\u0625\u064A\u062F\u0643:</strong> \u0631\u0641\u0639 \u0645\u0644\u0641 \u0639\u0644\u0649 GitHub \u0645\u0646 \u0627\u0644\u0645\u062A\u0635\u0641\u062D (\u0642\u0633\u0645 7.2).</li>\n</ul>\n<h3>4.6 \u0625\u0636\u0627\u0641\u0629 \u0623\u0648 \u062A\u0639\u062F\u064A\u0644 \u0628\u0646\u0643 \u0623\u0633\u0626\u0644\u0629</h3>\n<ul>\n<li>[\u0644\u0627\u0628\u062A\u0648\u0628] \u0623\u0633\u0626\u0644\u0629 \u0625\u0636\u0627\u0641\u064A\u0629 \u0644\u062C\u0632\u0621 \u0642\u062F\u064A\u0645: <code>pharm_add.py</code> / <code>hist_add3.py</code> (\u0627\u0644\u0645\u0644\u062D\u0642). \u0628\u064A\u062F\u0645\u062C \u0627\u0644\u0623\u0633\u0626\u0644\u0629 \u0648\u064A\u0628\u0644\u0651\u063A \u0639\u0646 \u0627\u0644\u0645\u0643\u0631\u0631 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u064A\u0645\u0633\u062D.</li>\n<li>\u0623\u0633\u0626\u0644\u0629 \u0627\u0644\u062F\u0631\u0648\u0633 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 (\u0627\u0645\u062A\u062D\u0627\u0646\u064A\u0646 + \u0634\u0631\u062D \u0644\u0643\u0644 \u062F\u0631\u0633) \u0628\u062A\u064A\u062C\u064A \u062C\u0627\u0647\u0632\u0629 \u0641\u064A \u0627\u0644\u0640 zip \u0645\u0646 Builder.</li>\n<li>\u0628\u0639\u062F \u0627\u0644\u0625\u0636\u0627\u0641\u0629: <code>content-index.json</code> \u0644\u0627\u0632\u0645 \u064A\u062A\u062D\u062F\u0651\u062B (\u0639\u062F\u062F \u0627\u0644\u0623\u0633\u0626\u0644\u0629 \u0648\u0627\u0644\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A)\u060C \u0648\u0625\u0644\u0627 \u0645\u0634 \u0647\u062A\u0638\u0647\u0631.</li>\n</ul>\n<h3>4.7 \u0625\u0636\u0627\u0641\u0629 \u0642\u0633\u0645 \u062C\u062F\u064A\u062F \u0628\u0627\u0644\u0643\u0627\u0645\u0644 (\u0632\u064A \u0642\u0633\u0645 \u0627\u0644\u0631\u0639\u0628 \u0623\u0648 \u0627\u0644\u062A\u062C\u0648\u064A\u062F)</h3>\n<p>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u062F\u0647 \u0645\u062D\u062A\u0627\u062C \u0643\u0648\u062F \u0641\u064A <code>index.html</code> (\u0634\u0627\u0634\u0629 \u0648\u0632\u0631\u0627\u064A\u0631 \u0648\u062A\u062D\u0645\u064A\u0644 \u0628\u064A\u0627\u0646\u0627\u062A). \u0627\u0644\u062E\u0637\u0648\u0627\u062A \u0627\u0644\u0644\u064A \u0628\u0646\u0645\u0634\u064A \u0639\u0644\u064A\u0647\u0627: \u0628\u064A\u0627\u0646\u0627\u062A \u0641\u064A <code>data/</code> \u0623\u0648 \u0641\u064A release\u060C \u0634\u0627\u0634\u0629 \u062C\u062F\u064A\u062F\u0629\u060C \u0632\u0631\u0627\u0631 \u0641\u064A \u0627\u0644\u0635\u0641\u062D\u0629 \u0627\u0644\u0631\u0626\u064A\u0633\u064A\u0629 (\u0648\u0645\u0645\u0643\u0646 \u062A\u062E\u0641\u064A\u0647 \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629)\u060C \u0645\u0639\u0627\u064A\u0646\u0629\u060C \u0627\u062E\u062A\u0628\u0627\u0631\u060C \u0646\u0634\u0631. \u0627\u0628\u0639\u062A\u0644\u064A \u0648\u0635\u0641 \u0627\u0644\u0642\u0633\u0645 \u0648\u0627\u0644\u0645\u0635\u0627\u062F\u0631 \u0648\u0623\u0646\u0627 \u0623\u0639\u0645\u0644\u0647. \u0644\u0648 \u0627\u0644\u0642\u0633\u0645 \u0641\u064A\u0647 \u0645\u0635\u0627\u062F\u0631 (\u0645\u0642\u0627\u0644\u0627\u062A\u060C \u0641\u064A\u062F\u064A\u0648) \u0644\u0627\u0632\u0645 \u062A\u062A\u0623\u0643\u062F \u0625\u0646\u0647\u0627 \u0645\u0631\u062E\u0651\u0635\u0629.</p>\n<h3>4.8 \u062A\u0639\u062F\u064A\u0644 \u0646\u0635 \u0623\u0648 \u0627\u0633\u0645 \u0623\u0648 \u062A\u0631\u062A\u064A\u0628</h3>\n<ul>\n<li>[\u0644\u0648\u062D\u062F\u0643] \u0627\u0644\u0625\u062E\u0641\u0627\u0621 \u0648\u0627\u0644\u062A\u0631\u062A\u064A\u0628 \u0648\u0625\u0639\u0627\u062F\u0629 \u0627\u0644\u062A\u0633\u0645\u064A\u0629 \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 (\u0642\u0633\u0645 \u{1F5C2}).</li>\n<li>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u062A\u0639\u062F\u064A\u0644 \u0646\u0635 \u062C\u0648\u0647 <code>index.html</code>: \u0627\u0637\u0644\u0628\u0647 \u0645\u0646\u064A.</li>\n</ul>\n<h3>4.9 \u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0628\u0648\u062A \u0628\u0627\u0644\u0645\u062D\u062A\u0648\u0649</h3>\n<p>\u0632\u0631 <strong>"\u062A\u062D\u062F\u064A\u062B \u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0628\u0648\u062A \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639"</strong> \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629 \u0628\u064A\u0636\u064A\u0641 \u0627\u0644\u0634\u0628\u0627\u062A\u0631 \u0627\u0644\u062C\u062F\u064A\u062F\u0629. \u062F\u0647 \u0645\u063A\u0637\u0651\u064A \u0648\u062D\u062F\u0627\u062A \u0627\u0644\u062F\u0631\u0627\u0633\u0627\u062A \u0627\u0644\u0639\u0644\u064A\u0627. \u0623\u064A \u062A\u063A\u064A\u064A\u0631 \u062A\u0627\u0646\u064A (\u0623\u0645\u0631 \u062C\u062F\u064A\u062F\u060C \u0634\u0643\u0644 \u0631\u062F) \u0645\u062D\u062A\u0627\u062C \u0631\u0641\u0639 \u0643\u0648\u062F \u0627\u0644\u0628\u0648\u062A: [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A].</p>' }, { "id": "A6", "part": "A", "title": "5. \u0646\u0634\u0631 \u0627\u0644\u0645\u0648\u0642\u0639\u060C \u0627\u0644\u0646\u0633\u062E \u0627\u0644\u062A\u062C\u0631\u064A\u0628\u064A\u0629\u060C \u0627\u0644\u0631\u062C\u0648\u0639 (\u0628\u0627\u062E\u062A\u0635\u0627\u0631\u060C \u0627\u0644\u062A\u0641\u0627\u0635\u064A\u0644 \u0641\u064A \u0627\u0644\u0645\u0644\u062D\u0642)", "html": "<ol>\n<li><strong>\u0645\u0639\u0627\u064A\u0646\u0629:</strong> <code>wrangler pages deploy . --project-name=mye-med --branch=pgq</code> (\u0623\u0648 \u0623\u064A branch \u063A\u064A\u0631 main) \u0628\u064A\u062F\u0651\u064A\u0643 \u0644\u064A\u0646\u0643 \u062A\u062C\u0631\u064A\u0628\u064A. \u062C\u0631\u0651\u0628 \u0639\u0644\u064A\u0647.</li>\n<li><strong>\u0646\u0634\u0631 \u0646\u0647\u0627\u0626\u064A:</strong> \u0646\u0641\u0633 \u0627\u0644\u0623\u0645\u0631 <code>--branch=main</code>. \u0644\u0627\u0632\u0645 \u062A\u0646\u0634\u0631 <code>site/</code> \u0643\u0644\u0647 (\u0645\u0646 \u062C\u0648\u0647 \u0627\u0644\u0641\u0648\u0644\u062F\u0631).</li>\n<li><strong>\u062A\u0623\u0643\u062F:</strong> <code>node DH.js</code> = 559 / 0.</li>\n<li><strong>\u0631\u062C\u0648\u0639:</strong> Cloudflare\u060C Workers &amp; Pages\u060C mye-med\u060C Deployments\u060C \u0627\u062E\u062A\u0627\u0631 \u0646\u0634\u0631\u0629 \u0642\u062F\u064A\u0645\u0629\u060C Rollback. \u0643\u0644 \u0646\u0634\u0631 \u0628\u064A\u0627\u062E\u062F \u0631\u0642\u0645 (\u0645\u062B\u0644\u064B\u0627 <code>3c551112</code>)\u060C \u0648\u0631\u0642\u0645 \u0627\u0644\u0631\u062C\u0648\u0639 \u0628\u064A\u0643\u0648\u0646 \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u0644\u064A \u0642\u0628\u0644\u0647. \u0623\u0646\u0627 \u0628\u0642\u0648\u0644\u0651\u0643 \u0627\u0644\u0627\u062A\u0646\u064A\u0646 \u0641\u064A \u0643\u0644 \u062A\u0642\u0631\u064A\u0631.</li>\n<li><strong>\u0646\u0633\u062E\u0629 \u0642\u0628\u0644 \u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0643\u0628\u064A\u0631:</strong> \u0627\u0646\u0633\u062E <code>index.html</code> \u0628\u0627\u0633\u0645 <code>index_BACKUP_\u062A\u0627\u0631\u064A\u062E.html</code>.</li>\n</ol>" }, { "id": "A7", "part": "A", "title": '6. \u0642\u0627\u0639\u062F\u0629 "\u0645\u062A\u0645\u0633\u062D\u0634 \u0627\u0644\u0642\u062F\u064A\u0645": \u0625\u064A\u0647 \u0627\u0644\u0644\u064A \u062D\u0635\u0644 \u0648\u0625\u064A\u0647 \u0627\u0644\u0644\u064A \u0647\u064A\u062A\u0639\u0645\u0644', "html": "<ul>\n<li>\u0627\u0644\u062F\u0631\u0648\u0633 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 (\u0627\u0644\u0634\u0643\u0644 \u0627\u0644\u062C\u062F\u064A\u062F) \u0627\u062A\u0646\u0634\u0631\u062A \u0644\u062D\u062F \u062F\u0644\u0648\u0642\u062A\u064A \u0639\u0644\u0649 <strong>\u0646\u0641\u0633 \u0645\u0641\u062A\u0627\u062D</strong> \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0642\u062F\u064A\u0645\u060C \u064A\u0639\u0646\u064A <strong>\u0627\u0633\u062A\u0628\u062F\u0644\u062A</strong> \u0627\u0644\u0642\u062F\u064A\u0645 \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 (125 \u062C\u0632\u0621 \u0645\u0646 \u062F\u0631\u0627\u0633\u0627\u062A \u0639\u0644\u064A\u0627). \u0645\u0641\u064A\u0634 \u062D\u0627\u062C\u0629 \u0627\u062A\u0645\u0633\u062D\u062A \u0645\u0646 GitHub\u060C \u0648\u0627\u0644\u0642\u062F\u064A\u0645 \u0644\u0633\u0647 \u0645\u0648\u062C\u0648\u062F \u0641\u064A \u0646\u0633\u062E \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0648\u0641\u064A content-v1 (\u0644\u0640 54 \u062C\u0632\u0621 \u0645\u0646\u0647\u0645 \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644).</li>\n<li>\u0628\u0639\u062F \u0643\u0644\u0627\u0645\u0643 \u0627\u0644\u0623\u062E\u064A\u0631 (18:24) \u0627\u0644\u062A\u0646\u0641\u064A\u0630 \u0627\u0644\u0645\u062A\u0641\u0642 \u0639\u0644\u064A\u0647 \u0645\u0627\u0634\u064A \u0625\u0632\u0627\u064A: <strong>\u0627\u0644\u0642\u062F\u064A\u0645 \u0628\u064A\u0641\u0636\u0644\u060C \u0648\u0627\u0644\u062C\u062F\u064A\u062F \u0628\u064A\u062A\u0636\u0627\u0641 \u062C\u0646\u0628\u0647</strong>. \u0627\u0644\u0637\u0631\u064A\u0642\u0629 \u0627\u0644\u0644\u064A \u0628\u062A\u062A\u062D\u062F\u062F \u0645\u0639 Instinct (\u062C\u0632\u0621 \u062C\u062F\u064A\u062F \u0645\u0646\u0641\u0635\u0644 \u062C\u0646\u0628 \u0627\u0644\u0642\u062F\u064A\u0645). \u0644\u062D\u062F \u0645\u0627 \u062A\u062A\u0623\u0643\u062F\u060C \u0623\u064A \u0625\u0639\u0627\u062F\u0629 \u0635\u064A\u0627\u063A\u0629 PG \u0647\u062A\u062A\u0648\u0642\u0641 \u0642\u0628\u0644 \u0627\u0644\u0646\u0634\u0631.</li>\n<li>\u0627\u0644\u0645\u0648\u0627\u062F \u0627\u0644\u0623\u0633\u0627\u0633\u064A\u0629 \u0648\u0627\u0644\u0645\u0648\u062F\u064A\u0648\u0644\u0627\u062A \u0648\u0627\u0644\u0631\u0627\u0648\u0646\u062F\u0627\u062A: \u0627\u0644\u0634\u0643\u0644 \u0627\u0644\u0642\u062F\u064A\u0645 \u0632\u064A \u0645\u0627 \u0647\u0648 \u0648\u0645\u062A\u0645\u0633\u062D\u0634.</li>\n</ul>" }, { "id": "A8", "part": "A", "title": "7. \u0645\u0647\u0627\u0645 GitHub", "html": '<h3>7.1 \u0645\u0639\u0646\u0649 \u0627\u0644\u0640 releases</h3>\n<table>\n<thead>\n<tr>\n<th>Release</th>\n<th>\u0641\u064A\u0647 \u0625\u064A\u0647</th>\n<th>\u0645\u0644\u062D\u0648\u0638\u0627\u062A</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td><code>content-v1</code></td>\n<td>\u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0642\u062F\u064A\u0645\u0629</td>\n<td><strong>\u0645\u0645\u0646\u0648\u0639 \u0627\u0644\u0645\u0633\u062D</strong>\u060C \u0645\u0645\u062A\u0644\u064A (\u0648\u0635\u0644 \u0644\u062D\u062F \u0627\u0644\u0640 1000 \u0645\u0644\u0641 \u0627\u0644\u0644\u064A GitHub \u0628\u064A\u0633\u0645\u062D \u0628\u064A\u0647\u060C \u0645\u0641\u064A\u0634 \u0645\u0643\u0627\u0646 \u0644\u062C\u062F\u064A\u062F)</td>\n</tr>\n<tr>\n<td><code>content-v2</code></td>\n<td>\u062D\u0632\u0645 \u0623\u062D\u062F\u062B</td>\n<td>pre-release</td>\n</tr>\n<tr>\n<td><code>prophets-v1</code></td>\n<td>\u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u0623\u0646\u0628\u064A\u0627\u0621</td>\n<td></td>\n</tr>\n<tr>\n<td><code>horror-v1</code></td>\n<td>\u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u0631\u0639\u0628 (\u0628\u062A\u0632\u064A\u062F \u0643\u0644 \u064A\u0648\u0645)</td>\n<td></td>\n</tr>\n<tr>\n<td><code>sakina-v1</code></td>\n<td>\u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0633\u0643\u064A\u0646\u0629</td>\n<td></td>\n</tr>\n<tr>\n<td><code>tajweed-v1</code></td>\n<td>\u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u062A\u062C\u0648\u064A\u062F</td>\n<td>pre-release</td>\n</tr>\n<tr>\n<td><code>atlas-data-v1</code></td>\n<td>\u0646\u0645\u0627\u0630\u062C \u0627\u0644\u062A\u0634\u0631\u064A\u062D \u062B\u0644\u0627\u062B\u064A\u0629 \u0627\u0644\u0623\u0628\u0639\u0627\u062F</td>\n<td></td>\n</tr>\n<tr>\n<td><code>v9.0.xx</code></td>\n<td>\u0645\u0644\u0641\u0627\u062A \u0623\u0646\u062F\u0631\u0648\u064A\u062F APK \u0648\u0648\u064A\u0646\u062F\u0648\u0632 exe</td>\n<td>\u0643\u0644 \u0625\u0635\u062F\u0627\u0631 \u0644\u064A\u0647 tag</td>\n</tr>\n<tr>\n<td><code>win-latest</code></td>\n<td>\u0622\u062E\u0631 \u0646\u0633\u062E\u0629 \u0648\u064A\u0646\u062F\u0648\u0632</td>\n<td></td>\n</tr>\n</tbody>\n</table>\n<h3>7.2 \u0631\u0641\u0639 \u0645\u0644\u0641 \u0645\u0646 \u0627\u0644\u0645\u062A\u0635\u0641\u062D ([\u0644\u0648\u062D\u062F\u0643])</h3>\n<ol>\n<li>github.com/mye-svg/mye-med/releases \u0648\u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u0640 release \u0627\u0644\u0645\u0646\u0627\u0633\u0628\u060C \u062B\u0645 Edit.</li>\n<li>\u0627\u0633\u062D\u0628 \u0627\u0644\u0645\u0644\u0641 \u0641\u064A "Attach binaries". <strong>\u0627\u0631\u0641\u0639 \u0627\u0644\u062C\u062F\u064A\u062F \u0627\u0644\u0623\u0648\u0644.</strong></li>\n<li>\u0644\u0648 \u0641\u064A\u0647 \u0645\u0644\u0641 \u0628\u0646\u0641\u0633 \u0627\u0644\u0627\u0633\u0645: \u0627\u0631\u0641\u0639 \u0627\u0644\u062C\u062F\u064A\u062F \u0628\u0627\u0633\u0645 \u0645\u0624\u0642\u062A\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u063A\u064A\u0651\u0631 \u0627\u0633\u0645 \u0627\u0644\u0642\u062F\u064A\u0645 \u0644\u0640 <code>old-vN-\u0627\u0644\u0627\u0633\u0645</code>. <strong>\u0645\u062A\u0645\u0633\u062D\u0634.</strong></li>\n<li>Update release. \u062C\u0631\u0651\u0628 \u0641\u062A\u062D \u0644\u064A\u0646\u0643 \u0627\u0644\u0645\u0644\u0641 \u0628\u0627\u0644\u0645\u062A\u0635\u0641\u062D (\u0644\u0627\u0632\u0645 \u064A\u062D\u0645\u0651\u0644).</li>\n</ol>\n<h3>7.3 \u0627\u0644\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062E\u0627\u0635 (\u0646\u0633\u062E\u0629 \u0627\u0644\u0643\u0648\u062F)</h3>\n<p><code>mye-svg/mye-med-source</code> (\u062E\u0627\u0635). \u0641\u064A\u0647 <code>site/</code> \u0648 <code>bot/</code> \u0648 <code>android/</code> \u0648 <code>tools/</code> \u0648\u0647\u0630\u0627 \u0627\u0644\u062F\u0644\u064A\u0644. \u0628\u0639\u062F \u0623\u064A \u062A\u063A\u064A\u064A\u0631 \u0643\u0628\u064A\u0631 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u0631\u0641\u0639 \u0646\u0633\u062E\u0629 \u0645\u062D\u062F\u0651\u062B\u0629. <strong>\u062F\u0647 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0644\u0644\u0643\u0648\u062F</strong> \u0644\u0648 \u062D\u0627\u062C\u0629 \u062D\u0635\u0644\u062A.</p>\n<h3>7.4 \u062A\u0648\u0643\u0646 GitHub</h3>\n<p>\u0628\u062A\u0646\u062A\u0647\u064A <strong>25 \u062F\u064A\u0633\u0645\u0628\u0631 2026</strong>. \u062C\u062F\u0651\u062F \u0642\u0628\u0644\u0647\u0627 (\u0627\u0644\u062E\u0637\u0648\u0627\u062A \u0641\u064A \u0627\u0644\u0645\u0644\u062D\u0642\u060C \u062C\u0632\u0621 10) \u0623\u0648 \u0627\u0628\u0639\u062A\u0644\u064A \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 \u0648\u0623\u0646\u0627 \u0623\u062D\u0637\u0647.</p>' }, { "id": "A9", "part": "A", "title": "8. \u0623\u0646\u062F\u0631\u0648\u064A\u062F", "html": "<p><strong>\u0627\u0644\u0645\u0639\u0644\u0648\u0645\u0627\u062A:</strong> \u0645\u0641\u064A\u0634 \u0645\u0634\u0631\u0648\u0639 Gradle. \u0628\u0646\u0627\u062E\u062F APK \u062C\u0627\u0647\u0632 (\u0627\u0644\u063A\u0644\u0627\u0641)\u060C \u0628\u0646\u0633\u062A\u0628\u062F\u0644 \u0635\u0641\u062D\u0629 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0627\u0644\u0644\u064A \u062C\u0648\u0627\u0647 \u0628\u0646\u0633\u062E\u0629 \u0643\u0627\u0645\u0644\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 (<code>build.py</code>)\u060C \u0628\u0646\u063A\u064A\u0651\u0631 \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631 (<code>prep.py</code>)\u060C \u0648\u0628\u0646\u0648\u0642\u0651\u0639 \u0628\u0645\u0641\u062A\u0627\u062D\u0643. \u0627\u0644\u062A\u0641\u0627\u0635\u064A\u0644 \u0648\u0627\u0644\u0623\u0648\u0627\u0645\u0631 \u0641\u064A \u0627\u0644\u0645\u0644\u062D\u0642 \u062C\u0632\u0621 6.</p>\n<p><strong>\u0627\u0644\u062E\u0637\u0648\u0627\u062A \u0627\u0644\u0645\u062E\u062A\u0635\u0631\u0629:</strong>\n1. \u062A\u0623\u0643\u0651\u062F \u0627\u0644\u0645\u0648\u0642\u0639 \u0633\u0644\u064A\u0645 (\u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629 559/0).\n2. <code>build.py</code> \u062B\u0645 <code>prep.py</code> (\u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631 \u0627\u0644\u062C\u062F\u064A\u062F\u060C versionCode \u0644\u0627\u0632\u0645 \u064A\u0632\u064A\u062F).\n3. <code>zipalign</code> \u062B\u0645 <code>apksigner sign</code> \u0628\u0645\u0641\u062A\u0627\u062D\u0643 (\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0628\u064A\u062A\u0643\u062A\u0628 \u0641\u064A \u0627\u0644\u0623\u0645\u0631 \u0648\u0644\u0627 \u064A\u062A\u062D\u0641\u0638).\n4. \u062C\u0631\u0651\u0628 \u0639\u0644\u0649 \u0645\u0648\u0628\u0627\u064A\u0644.\n5. Release \u062C\u062F\u064A\u062F \u0639\u0644\u0649 GitHub \u0628\u0627\u0633\u0645 \u0641\u064A\u0647 \u0627\u0644\u0631\u0642\u0645 (<code>MYE_N-android-9.0.16.apk</code>).\n6. <code>version.json</code> + \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 (\u0644\u064A\u0646\u0643 \u0627\u0644\u062A\u062D\u0645\u064A\u0644).\n<strong>\u0645\u0645\u0646\u0648\u0639 \u062A\u0628\u0646\u064A\u0647 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0648\u0627\u0641\u0642\u062A\u0643 \u0627\u0644\u0635\u0631\u064A\u062D\u0629.</strong> \u0627\u0644\u062F\u0641\u0639\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629 (9.0.16) \u0645\u062A\u0623\u062C\u0651\u0644\u0629 \u0644\u062D\u062F \u0645\u0627 \u062A\u0642\u0648\u0644.</p>\n<p><strong>\u0645\u0641\u062A\u0627\u062D \u0627\u0644\u062A\u0648\u0642\u064A\u0639 (\u0645\u0647\u0645 \u062C\u062F\u064B\u0627):</strong>\n- \u0627\u0644\u0645\u0641\u062A\u0627\u062D \u0628\u062A\u0627\u0639\u0643\u060C \u0648\u0645\u062D\u0641\u0648\u0638 \u0641\u064A \u0627\u0644\u062E\u0632\u0646\u0629. <strong>\u0644\u0648 \u0636\u0627\u0639: \u0643\u0644 \u0645\u0633\u062A\u062E\u062F\u0645 \u0647\u064A\u0645\u0633\u062D \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0648\u064A\u062B\u0628\u0651\u062A\u0647 \u0645\u0646 \u0627\u0644\u0623\u0648\u0644</strong>.\n- \u0627\u062D\u062A\u0641\u0638 \u0628\u0646\u0633\u062E\u0629 \u0641\u064A \u0645\u0643\u0627\u0646\u064A\u0646. \u0645\u062A\u0628\u0639\u062A\u0647\u0648\u0634 \u0648\u0644\u0627 \u062A\u062D\u0637\u0647 \u0641\u064A \u0627\u0644\u062F\u0644\u064A\u0644 \u0648\u0644\u0627 \u0641\u064A GitHub.\n- \u0643\u0644 \u0627\u0644\u062A\u062D\u062F\u064A\u062B\u0627\u062A \u0644\u0627\u0632\u0645 \u0628\u0646\u0641\u0633 \u0627\u0644\u0645\u0641\u062A\u0627\u062D.</p>" }, { "id": "A10", "part": "A", "title": "9. \u0648\u064A\u0646\u062F\u0648\u0632", "html": '<ul>\n<li>\u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u062D\u0627\u0644\u064A\u0629: v9.0.15 (exe). \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A\u060C \u0641\u062A\u062D\u062F\u064A\u062B\u0627\u062A \u0627\u0644\u0645\u0648\u0642\u0639 \u0628\u062A\u0648\u0635\u0644 \u0645\u0646 \u063A\u064A\u0631 \u0625\u0639\u0627\u062F\u0629 \u0628\u0646\u0627\u0621.</li>\n<li><strong>\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 \u0628\u062C\u0648\u062C\u0644 \u0641\u064A \u0648\u064A\u0646\u062F\u0648\u0632:</strong> \u0627\u062A\u0639\u062F\u0651\u0644 \u0627\u0644\u0646\u0647\u0627\u0631\u062F\u0647 \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 (\u0632\u0631\u0627\u0631 "Sign in with Google (opens your browser)" \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u062A\u0635\u0641\u062D). <strong>\u0645\u0627 \u0627\u062A\u062C\u0631\u0651\u0628\u0634 \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632 \u062D\u0642\u064A\u0642\u064A</strong>\u060C \u0648\u0644\u0627 \u0628\u062A\u0633\u062C\u064A\u0644 \u062C\u0648\u062C\u0644 \u062D\u0642\u064A\u0642\u064A. \u0644\u0648 \u0638\u0647\u0631\u0644\u0643 \u062E\u0637\u0623 \u0627\u0628\u0639\u062A\u0644\u064A \u0646\u0635\u0647.</li>\n<li>\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 \u0628\u0643\u0648\u062F \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0634\u063A\u0627\u0644.</li>\n<li>\u0625\u0639\u0627\u062F\u0629 \u0628\u0646\u0627\u0621 exe \u0645\u062D\u062A\u0627\u062C\u0629 \u062A\u063A\u064A\u064A\u0631 \u0641\u064A \u0627\u0644\u063A\u0644\u0627\u0641 (\u0644\u0648 \u063A\u064A\u0651\u0631\u0646\u0627 \u0633\u0644\u0648\u0643 \u0627\u0644\u0646\u0627\u0641\u0630\u0629). \u0645\u0624\u062C\u0651\u0644\u0629 \u0644\u0644\u062F\u0641\u0639\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629 (\u0642\u0631\u0627\u0631\u0643: \u0646\u0641\u0633 \u0631\u0642\u0645 \u0623\u0646\u062F\u0631\u0648\u064A\u062F).</li>\n<li>\u0627\u0644\u0640 exe \u063A\u064A\u0631 \u0645\u0648\u0642\u0651\u0639 \u062A\u062C\u0627\u0631\u064A\u064B\u0627\u060C \u0641\u0628\u062A\u0638\u0647\u0631 \u0634\u0627\u0634\u0629 SmartScreen (\u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u0628\u064A\u0636\u063A\u0637 More info \u062B\u0645 Run anyway). \u062A\u0648\u0642\u064A\u0639 \u062A\u062C\u0627\u0631\u064A = \u062A\u0643\u0644\u0641\u0629 (\u0642\u0633\u0645 12).</li>\n</ul>' }, { "id": "A11", "part": "A", "title": "10. \u0627\u0644\u0628\u0648\u062A (Telegram)", "html": "<ul>\n<li>\u0627\u0633\u0645\u0647 @MohammedYoussefHelper_bot\u060C \u0634\u063A\u0627\u0644 \u0639\u0644\u0649 Worker \u0627\u0633\u0645\u0647 <code>medmaster-bot</code>.</li>\n<li><strong>\u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0645\u062D\u062A\u0648\u0649:</strong> \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 (\u0642\u0633\u0645 4.9). [\u0644\u0648\u062D\u062F\u0643]</li>\n<li><strong>\u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0643\u0648\u062F:</strong> <code>bot/worker.js</code> \u0648\u0631\u0641\u0639\u0647 \u0628\u0640 wrangler. <strong>\u062E\u0637\u0631:</strong> \u0627\u0644\u0628\u0648\u062A \u0644\u064A\u0647 \u0625\u0639\u062F\u0627\u062F\u0627\u062A (\u0623\u0633\u0631\u0627\u0631\u060C \u0645\u062E\u0627\u0632\u0646) \u0641\u064A Cloudflare. \u0631\u0641\u0639 \u063A\u0644\u0637 \u0645\u0645\u0643\u0646 \u064A\u0634\u064A\u0644\u0647\u0627. [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0627\u0637\u0644\u0628 \u0645\u0646\u064A.</li>\n<li>\u062A\u0648\u0643\u0646 \u0627\u0644\u0628\u0648\u062A: \u0644\u0648 \u0627\u062A\u0633\u0631\u0651\u0628: @BotFather\u060C /mybots\u060C \u0627\u0644\u0628\u0648\u062A\u060C API Token\u060C Revoke\u060C \u062B\u0645 \u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0633\u0631 \u0641\u064A \u0625\u0639\u062F\u0627\u062F\u0627\u062A \u0627\u0644\u0640 Worker.</li>\n<li>\u062D\u062F\u0648\u062F \u0627\u0644\u0645\u062C\u0627\u0646\u064A: \u0627\u0644\u0640 Workers Free \u0628\u064A\u0633\u0645\u062D \u0628\u0640 <strong>100,000 \u0637\u0644\u0628 \u0641\u064A \u0627\u0644\u064A\u0648\u0645</strong> (\u0645\u0646 \u0648\u062B\u0627\u0626\u0642 Cloudflare). \u0644\u0648 \u0627\u0644\u0628\u0648\u062A \u0639\u062F\u0651\u0649 \u062F\u0647\u060C \u0627\u0644\u0628\u0648\u062A \u0647\u064A\u0648\u0642\u0641 \u0644\u062D\u062F \u0627\u0644\u064A\u0648\u0645 \u0627\u0644\u062A\u0627\u0646\u064A (\u0628\u062A\u062A\u0635\u0641\u0651\u0631 \u0639\u0644\u0649 \u0627\u0644\u0633\u0627\u0639\u0629 00:00 UTC).</li>\n</ul>" }, { "id": "A12", "part": "A", "title": "11. \u0627\u0644\u0646\u0633\u062E \u0627\u0644\u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0648\u0627\u0644\u0631\u062C\u0648\u0639 (\u062C\u062F\u0648\u0644 \u0648\u0627\u062D\u062F)", "html": '<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u062D\u0627\u062C\u0629</th>\n<th>\u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629</th>\n<th>\u0627\u0644\u0631\u062C\u0648\u0639</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>\u0643\u0644 \u0646\u0634\u0631 \u0645\u062D\u0641\u0648\u0638 \u0641\u064A Cloudflare Deployments + <code>index_BACKUP</code></td>\n<td>Rollback \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629\u060C \u0623\u0648 \u0646\u0634\u0631 \u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629</td>\n</tr>\n<tr>\n<td>\u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649</td>\n<td>Releases (\u0627\u0644\u0642\u062F\u064A\u0645 \u0645\u062A\u0645\u0633\u062D\u0634) + \u0627\u0644\u0646\u0633\u062E \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>\u0631\u0641\u0639 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0642\u062F\u064A\u0645\u0629</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0641\u0647\u0631\u0633</td>\n<td>\u0646\u0633\u062E\u0629 <code>content-index</code> \u0642\u0628\u0644 \u0643\u0644 \u062A\u0639\u062F\u064A\u0644</td>\n<td>\u0646\u0633\u062E\u0647 \u062A\u0627\u0646\u064A \u0648\u0646\u0634\u0631</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0643\u0648\u062F</td>\n<td>\u0627\u0644\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062E\u0627\u0635</td>\n<td>\u0627\u0644\u0631\u062C\u0648\u0639 \u0644\u0640 commit</td>\n</tr>\n<tr>\n<td>\u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646 (\u062D\u0633\u0627\u0628\u0627\u062A)</td>\n<td>\u0642\u0627\u0639\u062F\u0629 D1 (\u0639\u0644\u0649 Cloudflare)</td>\n<td>\u062A\u0635\u062F\u064A\u0631 \u0645\u0646 \u0644\u0648\u062D\u0629 Cloudflare \u0623\u0648 <code>wrangler d1 export</code> (<strong>\u0645\u062C\u0631\u0651\u0628 \u062C\u0632\u0626\u064A\u064B\u0627: \u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u062A\u0627\u0639\u064A \u0645\u0634 \u0628\u064A\u0643\u062A\u0628 \u0641\u064A D1</strong>)</td>\n</tr>\n<tr>\n<td>\u062A\u0642\u062F\u0651\u0645 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645</td>\n<td>\u0632\u0631 "\u062A\u0635\u062F\u064A\u0631 \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629" \u062C\u0648\u0647 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 (\u0643\u0644 \u0645\u0633\u062A\u062E\u062F\u0645)</td>\n<td>\u0632\u0631 "\u0627\u0633\u062A\u064A\u0631\u0627\u062F \u0646\u0633\u062E\u0629"</td>\n</tr>\n<tr>\n<td>\u0645\u0641\u062A\u0627\u062D \u0627\u0644\u062A\u0648\u0642\u064A\u0639</td>\n<td>\u0646\u0633\u062E\u062A\u064A\u0646 (\u0641\u0644\u0627\u0634\u0629 + \u0633\u062D\u0627\u0628\u0629)</td>\n<td>\u2014</td>\n</tr>\n<tr>\n<td>\u0623\u0646\u062F\u0631\u0648\u064A\u062F</td>\n<td>\u0627\u0644\u0640 APK \u0627\u0644\u0642\u062F\u064A\u0645 \u0639\u0644\u0649 Release \u0642\u062F\u064A\u0645</td>\n<td>\u062A\u062B\u0628\u064A\u062A \u0627\u0644\u0642\u062F\u064A\u0645 <strong>\u0645\u0645\u0643\u0646 \u064A\u062A\u0637\u0644\u0628 \u0645\u0633\u062D</strong> (\u0627\u0644\u0646\u0633\u062E \u0627\u0644\u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0627\u0644\u0623\u0648\u0644)</td>\n</tr>\n</tbody>\n</table>' }, { "id": "A13", "part": "A", "title": "12. \u0627\u0644\u062F\u0648\u0645\u064A\u0646 \u0648\u0627\u0644\u0627\u0633\u062A\u0636\u0627\u0641\u0629 \u0648\u0627\u0644\u0645\u062A\u0627\u062C\u0631 \u0648\u0627\u0644\u0625\u062D\u0635\u0627\u0626\u064A\u0627\u062A \u0648\u0627\u0644\u062F\u0639\u0645", "html": '<h3>12.1 \u0627\u0644\u062F\u0648\u0645\u064A\u0646 (\u0627\u0633\u0645 \u0645\u0648\u0642\u0639 \u062E\u0627\u0635)</h3>\n<ul>\n<li>\u062D\u0627\u0644\u064A\u064B\u0627: <code>mye-med.pages.dev</code> (\u0645\u062C\u0627\u0646\u064A). <strong>\u0645\u0641\u064A\u0634 \u062F\u0648\u0645\u064A\u0646 \u062E\u0627\u0635</strong> (\u0642\u0631\u0627\u0631\u0643 \u0645\u0624\u062C\u0651\u0644).</li>\n<li>\u0644\u0648 \u0639\u0627\u064A\u0632: \u062A\u0633\u062C\u0651\u0644 \u062F\u0648\u0645\u064A\u0646 \u0645\u0646 Cloudflare Registrar (\u0628\u064A\u0628\u064A\u0639 \u0628\u0633\u0639\u0631 \u0627\u0644\u062C\u0645\u0644\u0629 \u0645\u0646 \u063A\u064A\u0631 \u0631\u0628\u062D\u060C \u0648\u0627\u0644\u0633\u0639\u0631 \u0627\u0644\u0633\u0646\u0648\u064A \u0628\u062A\u0634\u0648\u0641\u0647 \u0648\u0642\u062A \u0627\u0644\u0634\u0631\u0627\u0621\u060C \u062A\u0642\u0631\u064A\u0628\u064B\u0627 10 \u0625\u0644\u0649 15 \u062F\u0648\u0644\u0627\u0631 \u0641\u064A \u0627\u0644\u0633\u0646\u0629 \u0644\u0644\u0640 .com\u060C <strong>\u062A\u0643\u0644\u0641\u0629</strong>). \u0628\u0639\u062F\u064A\u0646 \u0641\u064A Pages: Custom domains. \u0648\u0628\u0639\u062F\u0647\u0627 \u0644\u0627\u0632\u0645 \u062A\u062D\u062F\u0651\u062B: \u0625\u0639\u062F\u0627\u062F\u0627\u062A \u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 \u0628\u062C\u0648\u062C\u0644 (\u0627\u0644\u0623\u0635\u0644 \u0627\u0644\u0645\u0633\u0645\u0648\u062D)\u060C \u0644\u064A\u0646\u0643\u0627\u062A \u0627\u0644\u0645\u0648\u0642\u0639 \u0641\u064A \u0627\u0644\u0628\u0648\u062A \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642\u060C \u0648Search Console.</li>\n<li>\u0628\u062F\u0644 \u0645\u0627 \u062A\u062F\u0641\u0639: \u0643\u0645\u0651\u0644 \u0628\u0640 <code>pages.dev</code>.</li>\n</ul>\n<h3>12.2 \u0627\u0644\u0627\u0633\u062A\u0636\u0627\u0641\u0629 \u0648\u062D\u062F\u0648\u062F\u0647\u0627 \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629 (\u0645\u0646 \u0648\u062B\u0627\u0626\u0642 Cloudflare)</h3>\n<ul>\n<li>Workers (\u0627\u0644\u0628\u0648\u062A \u0648\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644): 100,000 \u0637\u0644\u0628/\u064A\u0648\u0645.</li>\n<li>D1 (\u062D\u0633\u0627\u0628\u0627\u062A): \u0642\u0631\u0627\u0621\u0629 5 \u0645\u0644\u064A\u0648\u0646 \u0635\u0641/\u064A\u0648\u0645\u060C \u0643\u062A\u0627\u0628\u0629 100,000 \u0635\u0641/\u064A\u0648\u0645\u060C \u062A\u062E\u0632\u064A\u0646 5 \u062C\u064A\u062C\u0627.</li>\n<li>\u0644\u0648 \u0639\u062F\u0651\u064A\u062A \u0627\u0644\u062D\u062F\u0648\u062F: \u0627\u0644\u062E\u062F\u0645\u0629 \u0628\u062A\u0642\u0641 \u0644\u062D\u062F \u0627\u0644\u064A\u0648\u0645 \u0627\u0644\u062A\u0627\u0646\u064A\u060C \u0623\u0648 \u062A\u062D\u062A\u0627\u062C Workers Paid (\u0628\u064A\u0628\u062F\u0623 \u0628\u062D\u062F \u0623\u062F\u0646\u0649 \u0634\u0647\u0631\u064A\u060C <strong>\u062A\u0643\u0644\u0641\u0629</strong>\u060C \u0634\u0648\u0641 \u0627\u0644\u0633\u0639\u0631 \u0627\u0644\u062D\u0627\u0644\u064A \u0641\u064A \u0648\u062B\u0627\u0626\u0642 Cloudflare).</li>\n<li>Pages: \u0645\u062C\u0627\u0646\u064A \u0644\u0644\u0645\u0648\u0627\u0642\u0639 \u0627\u0644\u062B\u0627\u0628\u062A\u0629. \u0634\u0648\u0641 \u062D\u062F\u0648\u062F \u0627\u0644\u0627\u0633\u062A\u062E\u062F\u0627\u0645 \u0627\u0644\u062D\u0627\u0644\u064A\u0629 \u0641\u064A \u0644\u0648\u062D\u0629 Cloudflare.</li>\n<li>GitHub Releases: \u0645\u062C\u0627\u0646\u064A\u060C \u0648\u0643\u0644 release \u0628\u062D\u062F 1000 \u0645\u0644\u0641 (\u0648\u0635\u0644\u0646\u0627 \u0644\u0647 \u0641\u064A content-v1).</li>\n</ul>\n<h3>12.3 \u0646\u0634\u0631 \u0639\u0644\u0649 \u0627\u0644\u0645\u062A\u0627\u062C\u0631</h3>\n<ul>\n<li><strong>Google Play:</strong> \u0631\u0633\u0648\u0645 \u062A\u0633\u062C\u064A\u0644 \u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629 <strong>25 \u062F\u0648\u0644\u0627\u0631</strong> (<strong>\u062A\u0643\u0644\u0641\u0629</strong>). \u0644\u062D\u0633\u0627\u0628 \u0634\u062E\u0635\u064A \u062C\u062F\u064A\u062F \u0644\u0627\u0632\u0645 <strong>\u0627\u062E\u062A\u0628\u0627\u0631 \u0645\u063A\u0644\u0642 \u0628\u0640 12 \u0645\u062E\u062A\u0628\u0631 \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644 \u0644\u0645\u062F\u0629 14 \u064A\u0648\u0645 \u0645\u062A\u0648\u0627\u0635\u0644</strong> \u0642\u0628\u0644 \u0645\u0627 \u062A\u0642\u062F\u0651\u0645 \u0639\u0644\u0649 \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u0639\u0627\u0645 (\u0645\u0646 \u0635\u0641\u062D\u0629 Google \u0627\u0644\u0631\u0633\u0645\u064A\u0629). \u0643\u0645\u0627\u0646 \u0644\u0627\u0632\u0645 \u0633\u064A\u0627\u0633\u0629 \u062E\u0635\u0648\u0635\u064A\u0629\u060C \u0648\u062A\u0635\u0646\u064A\u0641 \u0627\u0644\u0645\u062D\u062A\u0648\u0649\u060C \u0648\u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u0623\u0645\u0627\u0646.</li>\n<li><strong>App Store (iPhone):</strong> \u0645\u062D\u062A\u0627\u062C \u062D\u0633\u0627\u0628 \u0645\u0637\u0648\u0651\u0631 \u0645\u062F\u0641\u0648\u0639 \u0633\u0646\u0648\u064A \u0648\u062C\u0647\u0627\u0632 Mac \u0644\u0644\u0628\u0646\u0627\u0621\u060C \u0648\u0645\u0641\u064A\u0634 iOS app \u062F\u0644\u0648\u0642\u062A\u064A. \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628 \u0648\u0645\u0634 \u0641\u064A \u062E\u0637\u062A\u0646\u0627.</li>\n<li><strong>Microsoft Store:</strong> \u0645\u0645\u0643\u0646\u060C \u0648\u0641\u064A\u0647 \u0631\u0633\u0648\u0645 \u062A\u0633\u062C\u064A\u0644 (<strong>\u062A\u0623\u0643\u062F \u0645\u0646 \u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u062D\u0627\u0644\u064A</strong>). \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628.</li>\n<li><strong>\u0628\u062F\u0648\u0646 \u0645\u062A\u062C\u0631 (\u0627\u0644\u062D\u0627\u0644\u064A):</strong> \u062A\u062D\u0645\u064A\u0644 \u0645\u0628\u0627\u0634\u0631 \u0645\u0646 GitHub. \u0645\u062C\u0627\u0646\u064A\u060C \u0628\u0633 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u0644\u0627\u0632\u0645 \u064A\u0633\u0645\u062D \u0628\u0640 "\u0645\u0635\u0627\u062F\u0631 \u063A\u064A\u0631 \u0645\u0639\u0631\u0648\u0641\u0629".</li>\n</ul>\n<h3>12.4 \u0627\u0644\u0625\u062D\u0635\u0627\u0626\u064A\u0627\u062A</h3>\n<ul>\n<li>[\u0644\u0648\u062D\u062F\u0643] \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645: \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646 \u0648\u0627\u0644\u0625\u062D\u0635\u0627\u0626\u064A\u0627\u062A.</li>\n<li>[\u0644\u0648\u062D\u062F\u0643] \u0639\u062F\u062F \u062A\u062D\u0645\u064A\u0644\u0627\u062A \u0643\u0644 \u0645\u0644\u0641 \u0639\u0644\u0649 GitHub Releases (\u0628\u064A\u0638\u0647\u0631 \u062C\u0646\u0628 \u0643\u0644 \u0645\u0644\u0641).</li>\n<li>[\u0644\u0627\u0628\u062A\u0648\u0628] Google Search Console \u0644\u0644\u0628\u062D\u062B (\u0645\u062D\u062A\u0627\u062C \u062A\u0648\u0643\u0646 \u0627\u0644\u062A\u062D\u0642\u0642\u060C \u0644\u0633\u0647 \u0645\u0633\u062A\u0646\u064A \u0645\u0646\u0643). \u0628\u064A\u0648\u0631\u064A\u0643 \u0627\u0644\u0632\u064A\u0627\u0631\u0627\u062A \u0645\u0646 \u062C\u0648\u062C\u0644.</li>\n<li><strong>\u062A\u062D\u0644\u064A\u0644\u0627\u062A \u0627\u0644\u0632\u064A\u0627\u0631\u0627\u062A:</strong> \u0645\u0634 \u0645\u062A\u0641\u0639\u0651\u0644\u0629 \u062D\u0627\u0644\u064A\u064B\u0627 \u0639\u0644\u0649 \u062D\u062F \u0639\u0644\u0645\u064A. \u0644\u0648 \u0639\u0627\u064A\u0632: Cloudflare Web Analytics (\u0645\u062C\u0627\u0646\u064A\u060C \u0645\u0646 \u063A\u064A\u0631 \u0643\u0648\u0643\u064A\u0632) \u0628\u064A\u062A\u0636\u0627\u0641 \u0628\u0633\u0637\u0631 \u0648\u0627\u062D\u062F \u0641\u064A <code>index.html</code>: [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0627\u0637\u0644\u0628\u0647 \u0645\u0646\u064A. \u0644\u0627\u0632\u0645 \u0646\u0630\u0643\u0631\u0647 \u0641\u064A \u0633\u064A\u0627\u0633\u0629 \u0627\u0644\u062E\u0635\u0648\u0635\u064A\u0629.</li>\n</ul>\n<h3>12.5 \u0627\u0644\u062F\u0639\u0645 \u0648\u0627\u0644\u062A\u0648\u0627\u0635\u0644 \u0645\u0639 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646</h3>\n<ul>\n<li>\u0642\u0646\u0648\u0627\u062A \u0627\u0644\u062A\u0648\u0627\u0635\u0644 \u0627\u0644\u0645\u0646\u0634\u0648\u0631\u0629 \u0641\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642: \u0623\u064A\u0642\u0648\u0646\u0629 \u0648\u0627\u062A\u0633\u0627\u0628 (\u0628\u062A\u0641\u062A\u062D \u0645\u062D\u0627\u062F\u062B\u062A\u0643 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u0627\u0644\u0631\u0642\u0645 \u064A\u0638\u0647\u0631)\u060C \u062A\u0644\u064A\u062C\u0631\u0627\u0645 @Elbarhomy0\u060C \u0635\u0641\u062D\u0629 \u0641\u064A\u0633\u0628\u0648\u0643.</li>\n<li>[\u0644\u0648\u062D\u062F\u0643] <strong>\u0625\u0639\u0644\u0627\u0646 \u0644\u0644\u0643\u0644:</strong> \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 (\u0634\u0631\u064A\u0637 \u0627\u0644\u0625\u0639\u0644\u0627\u0646) \u0623\u0648 \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0628\u0648\u062A \u0644\u0644\u0643\u0644.</li>\n<li>\u0628\u0644\u0627\u063A\u0627\u062A \u0623\u0633\u0639\u0627\u0631 \u0627\u0644\u0623\u062F\u0648\u064A\u0629: \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 \u062A\u0642\u0628\u0644 \u0623\u0648 \u062A\u0631\u0641\u0636.</li>\n<li>\u0644\u0648 \u0645\u0633\u062A\u062E\u062F\u0645 \u0628\u0644\u0651\u063A \u0639\u0646 \u0645\u0634\u0643\u0644\u0629: \u0627\u0637\u0644\u0628 \u0645\u0646\u0647 \u0627\u0633\u0645 \u0627\u0644\u062C\u0647\u0627\u0632\u060C \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631 (\u0623\u0633\u0641\u0644 \u0627\u0644\u0635\u0641\u062D\u0629 \u0627\u0644\u0631\u0626\u064A\u0633\u064A\u0629)\u060C \u0648\u0635\u0648\u0631\u0629 \u0634\u0627\u0634\u0629\u060C \u0648\u0627\u0628\u0639\u062A\u0647\u0627\u0644\u064A.</li>\n</ul>' }, { "id": "A14", "part": "A", "title": "13. \u0644\u0648 \u0639\u0627\u064A\u0632 \u062A\u062E\u0644\u0651\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u062F\u0641\u0648\u0639 (\u0625\u064A\u0647 \u0627\u0644\u0644\u0627\u0632\u0645 \u0648\u0628\u0643\u0627\u0645)", "html": '<p>\u0623\u0646\u062A \u0642\u0644\u062A \u0625\u0646\u0643 \u0645\u0634 \u0647\u062A\u062F\u0641\u0639 \u0641\u0644\u0648\u0633\u060C \u0641\u0647\u0646\u0627 \u0643\u0644 \u062D\u0627\u062C\u0629 \u0644\u064A\u0647\u0627 \u062A\u0643\u0644\u0641\u0629 \u0623\u0648 \u0634\u0631\u0637 \u0645\u0643\u062A\u0648\u0628\u0629 \u0628\u0648\u0636\u0648\u062D. <strong>\u062F\u0647 \u0634\u0631\u062D \u0645\u0634 \u0646\u0635\u064A\u062D\u0629 \u0628\u062A\u0646\u0641\u064A\u0630.</strong></p>\n<h3>13.1 \u0623\u0647\u0645 \u062A\u062D\u0630\u064A\u0631: \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0648\u0627\u0644\u062A\u0631\u0627\u062E\u064A\u0635</h3>\n<p>\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u062F\u0644\u0648\u0642\u062A\u064A <strong>\u063A\u064A\u0631 \u062A\u062C\u0627\u0631\u064A</strong> \u0648\u0639\u0644\u0649 \u062F\u0647 \u0628\u0646\u064A\u062A \u0642\u0648\u0627\u0639\u062F \u0627\u0644\u0645\u0635\u0627\u062F\u0631. \u0623\u0648\u0644 \u0645\u0627 \u062A\u0628\u064A\u0639 \u0627\u0634\u062A\u0631\u0627\u0643 \u0623\u0648 \u062A\u0641\u062A\u062D \u0628\u064A\u0639:\n- \u0627\u0644\u0645\u0648\u0627\u062F \u0627\u0644\u0645\u0631\u062E\u0651\u0635\u0629 <strong>NC</strong> (\u063A\u064A\u0631 \u062A\u062C\u0627\u0631\u064A) \u0645\u0634 \u0647\u062A\u0628\u0642\u0649 \u0645\u0633\u0645\u0648\u062D\u0629. \u062F\u0647 \u064A\u062E\u0635 \u0627\u0644\u0627\u0633\u062A\u062B\u0646\u0627\u0621\u0627\u062A \u0627\u0644\u0644\u064A \u0623\u0646\u062A \u0648\u0627\u0641\u0642\u062A \u0639\u0644\u064A\u0647\u0627 (UCT\u060C Primary Surgery\u060C Z-Anatomy \u0623\u0630\u0646 \u062F\u0627\u062E\u0644\u064A\u0629 \u0648\u0643\u0644\u0649). \u0644\u0627\u0632\u0645 \u062A\u062A\u0634\u0627\u0644 \u0623\u0648 \u062A\u0627\u062E\u062F \u0625\u0630\u0646 \u0643\u062A\u0627\u0628\u064A \u0645\u0646 \u0623\u0635\u062D\u0627\u0628\u0647\u0627 \u0642\u0628\u0644 \u0623\u064A \u0628\u064A\u0639.\n- \u0643\u0644 \u0645\u0635\u062F\u0631 \u0644\u0627\u0632\u0645 \u062A\u0631\u0627\u062C\u0639 \u0631\u062E\u0635\u062A\u0647 \u0645\u0646 \u062C\u062F\u064A\u062F \u0644\u0644\u0627\u0633\u062A\u062E\u062F\u0627\u0645 \u0627\u0644\u062A\u062C\u0627\u0631\u064A.\n- \u062F\u0647 \u0628\u064A\u062E\u0644\u0651\u064A \u0627\u0644\u0642\u0631\u0627\u0631 \u0627\u0644\u0623\u0643\u0628\u0631 \u0645\u0634 \u062A\u0642\u0646\u064A\u060C \u0644\u0643\u0646 \u0642\u0627\u0646\u0648\u0646\u064A.</p>\n<h3>13.2 \u062E\u064A\u0627\u0631\u0627\u062A \u0627\u0644\u0631\u0628\u062D (\u0645\u0646 \u0627\u0644\u0623\u0633\u0647\u0644 \u0644\u0644\u0623\u0635\u0639\u0628)</h3>\n<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u062E\u064A\u0627\u0631</th>\n<th>\u0628\u064A\u062A\u0639\u0645\u0644 \u0625\u0632\u0627\u064A</th>\n<th>\u0627\u0644\u062A\u0643\u0644\u0641\u0629 \u0648\u0627\u0644\u0634\u0631\u0648\u0637</th>\n<th>\u0627\u0644\u0643\u0648\u062F \u0627\u0644\u0645\u0637\u0644\u0648\u0628</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u062A\u0628\u0631\u0639\u0627\u062A (InstaPay / Ko-fi \u0648\u062E\u0644\u0627\u0641\u0647)</td>\n<td>\u0644\u064A\u0646\u0643 \u0623\u0648 QR \u0641\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642</td>\n<td>\u0645\u062C\u0627\u0646\u064A \u062A\u0642\u0631\u064A\u0628\u064B\u0627\u060C \u0628\u064A\u062A\u062D\u0633\u0628 \u062F\u062E\u0644</td>\n<td>\u0633\u0637\u0631 \u0648\u0627\u062D\u062F</td>\n</tr>\n<tr>\n<td>\u0627\u0634\u062A\u0631\u0627\u0643 \u0645\u062D\u0644\u064A \u0628\u0627\u0644\u062C\u0646\u064A\u0647 (Paymob \u0623\u0648 Kashier \u0623\u0648 Fawry)</td>\n<td>\u062D\u0633\u0627\u0628 \u062A\u0627\u062C\u0631\u060C \u0635\u0641\u062D\u0629 \u062F\u0641\u0639\u060C \u0648\u0631\u0628\u0637</td>\n<td>\u063A\u0627\u0644\u0628\u064B\u0627 \u0645\u062D\u062A\u0627\u062C \u0633\u062C\u0644 \u062A\u062C\u0627\u0631\u064A / \u062D\u0633\u0627\u0628 \u0628\u0646\u0643\u064A \u062A\u062C\u0627\u0631\u064A. \u0639\u0645\u0648\u0644\u0629 \u0639\u0644\u0649 \u0643\u0644 \u0639\u0645\u0644\u064A\u0629 (\u0634\u0648\u0641 \u0623\u0633\u0639\u0627\u0631\u0647\u0645)</td>\n<td>\u0643\u0648\u062F \u0641\u064A Worker + \u062C\u062F\u0648\u0644 \u0627\u0634\u062A\u0631\u0627\u0643\u0627\u062A \u0641\u064A D1</td>\n</tr>\n<tr>\n<td>\u0627\u0634\u062A\u0631\u0627\u0643 \u0639\u0627\u0644\u0645\u064A \u0639\u0646 \u0637\u0631\u064A\u0642 Paddle \u0623\u0648 Lemon Squeezy \u0623\u0648 Polar</td>\n<td>\u0628\u064A\u0634\u062A\u063A\u0644\u0648\u0627 \u0643\u0640 "\u062A\u0627\u062C\u0631 \u0645\u0633\u062C\u0651\u0644" \u0648\u0628\u064A\u062D\u0633\u0628\u0648\u0627 \u0627\u0644\u0636\u0631\u0627\u064A\u0628</td>\n<td>\u0639\u0645\u0648\u0644\u0629 (\u0646\u0633\u0628\u0629 \u0645\u0646 \u0643\u0644 \u0639\u0645\u0644\u064A\u0629)\u060C \u0648\u0628\u062A\u062F\u0641\u0639 \u0644\u0645\u0637\u0648\u0631\u064A\u0646 \u0641\u064A \u0645\u0635\u0631 \u062D\u0633\u0628 \u0645\u0635\u0627\u062F\u0631 \u0642\u0631\u0623\u062A\u0647\u0627 (\u0645\u0634 \u0645\u062C\u0631\u0651\u0628)</td>\n<td>\u0643\u0648\u062F</td>\n</tr>\n<tr>\n<td>Google Play Billing</td>\n<td>\u062F\u0627\u062E\u0644 \u062A\u0637\u0628\u064A\u0642 \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u0646 \u0627\u0644\u0645\u062A\u062C\u0631</td>\n<td>\u062D\u0633\u0627\u0628 Play (25 \u062F\u0648\u0644\u0627\u0631) + \u0646\u0633\u0628\u0629 \u0644\u0640 Google (\u063A\u0627\u0644\u0628\u064B\u0627 15% \u0644\u0644\u0627\u0634\u062A\u0631\u0627\u0643\u0627\u062A\u060C <strong>\u0634\u0648\u0641 \u0627\u0644\u0635\u0641\u062D\u0629 \u0627\u0644\u0631\u0633\u0645\u064A\u0629</strong>)</td>\n<td>\u0643\u0648\u062F \u0623\u0646\u062F\u0631\u0648\u064A\u062F\u060C \u0648\u0628\u0646\u0627\u0621 \u0645\u062E\u062A\u0644\u0641 (\u0645\u0646 \u0627\u0644\u0645\u062A\u062C\u0631 \u0645\u0634 \u0645\u0646 APK)</td>\n</tr>\n<tr>\n<td>\u0625\u0639\u0644\u0627\u0646\u0627\u062A (AdMob \u0648\u062E\u0644\u0627\u0641\u0647)</td>\n<td></td>\n<td>\u062A\u0636\u0631 \u0627\u0644\u062A\u062C\u0631\u0628\u0629\u060C \u0648\u0645\u062D\u062A\u0627\u062C \u0645\u0648\u0627\u0641\u0642\u0629 \u0627\u0644\u0645\u062A\u0627\u062C\u0631</td>\n<td>\u0643\u0648\u062F</td>\n</tr>\n</tbody>\n</table>\n<p><strong>Stripe \u0645\u0634 \u0645\u062A\u0627\u062D \u0644\u0623\u0639\u0645\u0627\u0644 \u0641\u064A \u0645\u0635\u0631</strong> (\u0645\u0635\u062F\u0631\u064A\u0646 \u0627\u062A\u0623\u0643\u062F\u062A \u0645\u0646\u0647\u0645). \u0645\u062A\u062D\u0627\u0648\u0644\u0634 \u062A\u0639\u062A\u0645\u062F \u0639\u0644\u064A\u0647.</p>\n<h3>13.3 \u0627\u0644\u0644\u064A \u0644\u0627\u0632\u0645 \u064A\u062A\u0628\u0646\u0649</h3>\n<ol>\n<li><strong>\u062D\u0633\u0627\u0628\u0627\u062A:</strong> \u0645\u0648\u062C\u0648\u062F (\u062C\u0648\u062C\u0644 / \u0643\u0648\u062F \u0625\u064A\u0645\u064A\u0644 \u0639\u0644\u0649 D1).</li>\n<li><strong>\u062C\u062F\u0648\u0644 \u0627\u0634\u062A\u0631\u0627\u0643\u0627\u062A</strong> \u0641\u064A D1: \u0645\u064A\u0646 \u062F\u0627\u0641\u0639 \u0644\u062D\u062F \u0625\u0645\u062A\u0649.</li>\n<li><strong>\u062A\u062D\u0642\u0642 \u0645\u0646 \u0627\u0644\u062F\u0641\u0639 \u0641\u064A \u0627\u0644\u0640 Worker</strong> (\u0633\u064A\u0631\u0641\u0631)\u060C \u0645\u0634 \u0641\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642.</li>\n<li><strong>\u0642\u0641\u0644 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0645\u062F\u0641\u0648\u0639:</strong> \u0623\u064A \u062D\u0627\u062C\u0629 \u0645\u062F\u0641\u0648\u0639\u0629 \u0644\u0627\u0632\u0645 \u0627\u0644\u0641\u062D\u0635 \u064A\u0643\u0648\u0646 \u0639\u0644\u0649 \u0627\u0644\u0633\u064A\u0631\u0641\u0631\u060C \u0644\u0623\u0646 \u0627\u0644\u062D\u0632\u0645 \u062F\u0644\u0648\u0642\u062A\u064A \u0639\u0627\u0645\u0629 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639.</li>\n<li><strong>\u0646\u0635\u0648\u0635 \u0642\u0627\u0646\u0648\u0646\u064A\u0629:</strong> \u0634\u0631\u0648\u0637 \u0627\u0633\u062A\u062E\u062F\u0627\u0645\u060C \u0633\u064A\u0627\u0633\u0629 \u062E\u0635\u0648\u0635\u064A\u0629\u060C \u0633\u064A\u0627\u0633\u0629 \u0627\u0633\u062A\u0631\u062F\u0627\u062F.</li>\n<li><strong>\u0636\u0631\u0627\u0626\u0628 \u0648\u062A\u0633\u062C\u064A\u0644 \u0646\u0634\u0627\u0637</strong> \u0641\u064A \u0645\u0635\u0631.</li>\n<li><strong>\u0627\u0644\u062F\u0639\u0645:</strong> \u0645\u064A\u0646 \u0647\u064A\u0631\u062F \u0639\u0644\u0649 \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646.</li>\n</ol>\n<h3>13.4 \u0627\u0644\u062A\u0643\u0627\u0644\u064A\u0641 \u0627\u0644\u0644\u064A \u0645\u0645\u0643\u0646 \u062A\u0638\u0647\u0631 \u0644\u0645\u0627 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u064A\u0643\u0628\u0631</h3>\n<ul>\n<li>\u062A\u062E\u0637\u0651\u064A \u062D\u062F\u0648\u062F Cloudflare \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629 (\u0642\u0633\u0645 12.2): Workers Paid\u060C <strong>\u062A\u0643\u0644\u0641\u0629</strong> (\u0634\u0648\u0641 \u0627\u0644\u0633\u0639\u0631 \u0627\u0644\u062D\u0627\u0644\u064A).</li>\n<li>\u062F\u0648\u0645\u064A\u0646: \u062A\u0643\u0644\u0641\u0629 \u0633\u0646\u0648\u064A\u0629.</li>\n<li>Google Play: 25 \u062F\u0648\u0644\u0627\u0631 \u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629.</li>\n<li>\u0639\u0645\u0648\u0644\u0627\u062A \u0627\u0644\u062F\u0641\u0639 \u0639\u0644\u0649 \u0643\u0644 \u0639\u0645\u0644\u064A\u0629.</li>\n<li>\u0636\u0645\u0627\u0646 \u0648\u062A\u0623\u0645\u064A\u0646 \u0642\u0627\u0646\u0648\u0646\u064A \u0648\u0645\u062D\u0627\u0633\u0628 (\u062A\u0643\u0644\u0641\u0629 \u062E\u0627\u0631\u062C\u064A\u0629).</li>\n<li>\u0644\u0648 \u0648\u0642\u0641\u062A \u0639\u0644\u0649 \u0627\u0644\u0645\u062C\u0627\u0646\u064A \u0628\u0627\u0644\u0643\u0627\u0645\u0644: \u062A\u0628\u0631\u0639\u0627\u062A \u0627\u062E\u062A\u064A\u0627\u0631\u064A\u0629 \u0628\u0633.</li>\n</ul>\n<h3>13.5 \u0631\u0623\u064A\u064A (\u0648\u0627\u0642\u0639\u064A)</h3>\n<p>\u0627\u0628\u062F\u0623 \u0628\u062A\u0628\u0631\u0639 \u0627\u062E\u062A\u064A\u0627\u0631\u064A \u0645\u0639 \u0627\u0644\u0627\u0633\u062A\u0645\u0631\u0627\u0631 \u0641\u064A \u0627\u0644\u062E\u0637\u0629 \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629. \u0627\u0644\u0627\u0634\u062A\u0631\u0627\u0643 \u0627\u0644\u062D\u0642\u064A\u0642\u064A \u064A\u062A\u0623\u062C\u0644 \u0644\u062D\u062F \u0645\u0627 \u062A\u062D\u0633\u0645 \u0645\u0648\u0636\u0648\u0639 \u062A\u0631\u0627\u062E\u064A\u0635 \u0627\u0644\u0645\u062D\u062A\u0648\u0649\u060C \u0648\u0628\u0639\u062F\u0647\u0627 \u062A\u0628\u062F\u0623 \u0628\u062D\u0632\u0645\u0629 \u0645\u062F\u0641\u0648\u0639\u0629 \u0635\u063A\u064A\u0631\u0629 \u0645\u0646 \u0645\u062D\u062A\u0648\u0649 \u0623\u0646\u062A \u0645\u0627\u0644\u0643\u0647 \u0623\u0648 \u0645\u0631\u062E\u0651\u0635 \u062A\u062C\u0627\u0631\u064A\u064B\u0627.</p>' }, { "id": "A15", "part": "A", "title": "14. \u0644\u0648 \u062D\u0627\u062C\u0629 \u0628\u0648\u0651\u0638\u062A", "html": "<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u0639\u064E\u0631\u064E\u0636</th>\n<th>\u0627\u0639\u0645\u0644 \u0625\u064A\u0647</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639 \u0646\u0627\u0642\u0635 \u0623\u0648 \u0641\u0627\u0636\u064A</td>\n<td>Rollback \u0645\u0646 Cloudflare (\u0642\u0633\u0645 5)</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0623\u0632\u0631\u0627\u0631 \u0623\u0648 \u0627\u0644\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A \u0645\u0634 \u0638\u0627\u0647\u0631\u0629 \u0628\u0639\u062F \u0625\u0636\u0627\u0641\u0629 \u062C\u0632\u0621</td>\n<td><code>content-index.json</code> \u0642\u062F\u064A\u0645. \u0627\u0631\u0641\u0639 \u0627\u0644\u062C\u062F\u064A\u062F \u0648\u0627\u0646\u0634\u0631</td>\n</tr>\n<tr>\n<td>\u0641\u064A\u062F\u064A\u0648 \u0645\u0634 \u0634\u063A\u0627\u0644</td>\n<td>\u0627\u0644\u0644\u064A\u0646\u0643 \u0623\u0648 \u0627\u0633\u0645 \u0627\u0644\u0645\u0644\u0641 \u0639\u0644\u0649 release \u063A\u0644\u0637\u060C \u0623\u0648 \u0627\u0644\u0645\u0644\u0641 \u0627\u062A\u063A\u064A\u0651\u0631. \u0627\u0628\u0639\u062A\u0644\u064A \u0631\u0642\u0645 \u0627\u0644\u0641\u064A\u062F\u064A\u0648</td>\n</tr>\n<tr>\n<td>\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 \u0628\u062C\u0648\u062C\u0644 \u0628\u064A\u0636\u0631\u0628</td>\n<td>\u0627\u0628\u0639\u062A\u0644\u064A \u0646\u0635 \u0627\u0644\u062E\u0637\u0623 \u0628\u0627\u0644\u0638\u0628\u0637. \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0628\u0643\u0648\u062F \u0634\u063A\u0627\u0644 \u0643\u0628\u062F\u064A\u0644</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0628\u0648\u062A \u0648\u0642\u0641</td>\n<td>\u0627\u0641\u062A\u062D /health \u0641\u064A \u0627\u0644\u0640 Worker \u0644\u0648 \u0639\u0646\u062F\u0643\u060C \u0623\u0648 \u0627\u0628\u0639\u062A\u0644\u064A. \u063A\u0627\u0644\u0628\u064B\u0627 \u062D\u062F \u0627\u0644\u0640 100 \u0623\u0644\u0641 \u0637\u0644\u0628</td>\n</tr>\n<tr>\n<td>APK \u0645\u0634 \u0628\u064A\u062A\u062B\u0628\u0651\u062A</td>\n<td>\u063A\u0627\u0644\u0628\u064B\u0627 \u0645\u0641\u062A\u0627\u062D \u0627\u0644\u062A\u0648\u0642\u064A\u0639 \u0623\u0648 versionCode. \u0645\u062A\u0645\u0633\u062D\u0634 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0646 \u063A\u064A\u0631 \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629</td>\n</tr>\n<tr>\n<td>\u0645\u0634 \u0639\u0627\u0631\u0641 \u0623\u0639\u0645\u0644 \u0625\u064A\u0647</td>\n<td>\u0627\u0628\u0639\u062A\u0644\u064A \u0627\u0644\u062E\u0637\u0648\u0629 \u0627\u0644\u0644\u064A \u0648\u0627\u0642\u0641 \u0639\u0646\u062F\u0647\u0627 + \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0643\u0627\u0645\u0644\u0629 (\u0645\u0646 \u063A\u064A\u0631 \u062A\u0648\u0643\u0646). \u0623\u0646\u0627 \u0647\u0635\u0644\u0651\u062D\u0647\u0627</td>\n</tr>\n</tbody>\n</table>\n<hr />\n<h1>\u0627\u0644\u0645\u0644\u062D\u0642: \u0627\u0644\u0623\u0648\u0627\u0645\u0631 \u0627\u0644\u0643\u0627\u0645\u0644\u0629 \u062E\u0637\u0648\u0629 \u0628\u062E\u0637\u0648\u0629 (\u0645\u0646 \u0627\u0644\u062F\u0644\u064A\u0644 \u0627\u0644\u0623\u0635\u0644\u064A\u060C \u0627\u062A\u062D\u062F\u0651\u062B)</h1>\n<blockquote>\n<p>\u0627\u0644\u0623\u0648\u0627\u0645\u0631 \u062F\u064A \u0644\u0640 PowerShell \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632. \u0627\u0644\u0623\u0642\u0633\u0627\u0645 1 \u0625\u0644\u0649 5 \u06486 \u06488 \u064810 \u0645\u0646 \u0627\u0644\u062F\u0644\u064A\u0644 \u0627\u0644\u0642\u062F\u064A\u0645 \u0645\u0643\u062A\u0648\u0628\u0629 \u062A\u062D\u062A \u0628\u0646\u0641\u0633 \u062A\u0631\u062A\u064A\u0628\u0647\u0627. <strong>\u0627\u0644\u062E\u0637\u0648\u0627\u062A \u062F\u064A \u0645\u0627 \u0627\u062A\u062C\u0631\u0651\u0628\u062A\u0634 \u0643\u0627\u0645\u0644\u0629 \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632.</strong></p>\n</blockquote>" }, { "id": "B0", "part": "B", "title": "\u0645\u0642\u062F\u0645\u0629 \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u062B\u0627\u0646\u064A", "html": '<blockquote>\n<p>\u0645\u0641\u064A\u0634 \u0641\u064A \u0627\u0644\u0645\u0644\u0641 \u062F\u0647 \u0623\u064A \u0643\u0644\u0645\u0629 \u0633\u0631 \u0623\u0648 \u062A\u0648\u0643\u0646. \u0623\u064A \u062D\u0627\u062C\u0629 "\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u0629" \u0645\u0643\u062A\u0648\u0628\u0629 \u0643\u062F\u0647. \u062A\u0646\u0628\u064A\u0647 \u0637\u0628\u064A \u062B\u0627\u0628\u062A: \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0645\u0633\u0648\u062F\u0627\u062A \u0645\u0631\u0627\u062C\u0639\u0629 \u0645\u062D\u0627\u0636\u0631\u0627\u062A \u062A\u0639\u0644\u064A\u0645\u064A\u0629\u060C \u0645\u0634 \u0628\u0631\u0648\u062A\u0648\u0643\u0648\u0644\u0627\u062A \u0639\u0644\u0627\u062C\u060C \u0648\u063A\u064A\u0631 \u0645\u0648\u062B\u0651\u0642 \u0625\u0643\u0644\u064A\u0646\u064A\u0643\u064A\u064B\u0627.\n\u0627\u0644\u062A\u0643\u0644\u0641\u0629: \u0643\u0644 \u062D\u0627\u062C\u0629 \u0647\u0646\u0627 \u0645\u062C\u0627\u0646\u064A\u0629 \u0625\u0644\u0627 \u0644\u0648 \u0645\u0643\u062A\u0648\u0628 \u062C\u0646\u0628\u0647\u0627 <strong>(\u062A\u0643\u0644\u0641\u0629)</strong>.</p>\n</blockquote>' }, { "id": "B1", "part": "B", "title": "\u06281. \u0627\u0633\u062A\u0631\u062C\u0627\u0639 \u0623\u064A \u062D\u0633\u0627\u0628 \u0623\u0648 \u0628\u0627\u0633\u0648\u0631\u062F \u0623\u0648 \u0645\u0641\u062A\u0627\u062D (\u0623\u0647\u0645 \u0642\u0633\u0645)", "html": "<p><strong>\u0642\u0628\u0644 \u0645\u0627 \u062A\u0628\u062F\u0623:</strong> \u0627\u0641\u062A\u062D \u0625\u064A\u0645\u064A\u0644\u0643 \u0627\u0644\u0623\u0633\u0627\u0633\u064A \u0648\u062A\u0623\u0643\u062F \u0625\u0646\u0643 \u062F\u0627\u062E\u0644 \u0639\u0644\u064A\u0647 \u0648\u0645\u0639\u0627\u0643 \u0645\u0648\u0628\u0627\u064A\u0644\u0643. \u0623\u063A\u0644\u0628 \u0627\u0644\u0627\u0633\u062A\u0631\u062C\u0627\u0639 \u0628\u064A\u0639\u062F\u0651\u064A \u0639\u0644\u0649 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0648\u0631\u0642\u0645 \u0627\u0644\u0645\u0648\u0628\u0627\u064A\u0644.</p>\n<h3>\u06281.1 GitHub (\u062D\u0633\u0627\u0628 mye-svg)</h3>\n<ol>\n<li>\u0627\u0641\u062A\u062D https://github.com/login \u0648\u0627\u0636\u063A\u0637 <strong>Forgot password?</strong></li>\n<li>\u0627\u0643\u062A\u0628 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0627\u0644\u0645\u0633\u062C\u0651\u0644 \u0648\u0627\u0636\u063A\u0637 Send. \u0627\u0641\u062A\u062D \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0648\u0627\u0636\u063A\u0637 \u0627\u0644\u0644\u064A\u0646\u0643.</li>\n<li>\u0627\u062E\u062A\u0627\u0631 \u0628\u0627\u0633\u0648\u0631\u062F \u062C\u062F\u064A\u062F \u0637\u0648\u064A\u0644 (\u0645\u0646 \u0645\u062F\u064A\u0631 \u0643\u0644\u0645\u0627\u062A \u0627\u0644\u0633\u0631\u060C \u0645\u0634 \u0645\u0646 \u062F\u0645\u0627\u063A\u0643).</li>\n<li><strong>\u0627\u0644\u0645\u062A\u0648\u0642\u0639:</strong> \u062A\u062F\u062E\u0644 \u0639\u0644\u0649 \u0627\u0644\u062D\u0633\u0627\u0628.</li>\n<li><strong>\u0644\u0648 \u0641\u0634\u0644:</strong> \u0644\u0648 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0645\u0628\u0642\u0627\u0634 \u0639\u0646\u062F\u0643\u060C \u0627\u0641\u062A\u062D https://github.com/login/recovery \u0648\u062C\u0631\u0651\u0628 \u0643\u0648\u062F \u0627\u0644\u0627\u0633\u062A\u0631\u062C\u0627\u0639 (Recovery codes) \u0627\u0644\u0644\u064A \u0627\u0644\u0645\u0641\u0631\u0648\u0636 \u0645\u062D\u0641\u0648\u0638\u064A\u0646 \u0639\u0646\u062F\u0643. \u0644\u0648 \u0645\u0641\u064A\u0634\u060C \u0627\u0628\u0639\u062A \u0637\u0644\u0628 \u0644\u062F\u0639\u0645 GitHub (https://support.github.com/) \u0628\u0625\u062B\u0628\u0627\u062A \u0625\u0646\u0643 \u0635\u0627\u062D\u0628 \u0627\u0644\u062D\u0633\u0627\u0628. <em>\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628 \u0645\u0646 \u062C\u0647\u062A\u064A.</em></li>\n<li><strong>\u062A\u0648\u0643\u0646 \u0627\u0644\u0631\u0641\u0639 (token) \u0627\u0646\u062A\u0647\u0649 \u0623\u0648 \u0627\u062A\u0633\u0631\u0651\u0628:</strong> \u0627\u0644\u062F\u062E\u0648\u0644 https://github.com/settings/tokens \u060C \u0627\u0636\u063A\u0637 \u0627\u0644\u0627\u0633\u0645\u060C <strong>Regenerate</strong> \u0623\u0648 <strong>Delete</strong>\u060C \u0648\u0628\u0639\u062F\u0647\u0627 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 \u0623\u062D\u0641\u0638 \u0627\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u062C\u062F\u064A\u062F. \u0627\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u062D\u0627\u0644\u064A \u0628\u064A\u0646\u062A\u0647\u064A <strong>25 \u062F\u064A\u0633\u0645\u0628\u0631 2026</strong>.</li>\n<li><strong>\u0627\u062D\u062A\u064A\u0627\u0637:</strong> \u0645\u0646 Settings &gt; Password and authentication &gt; <strong>Recovery codes</strong> \u0646\u0632\u0651\u0644 \u0627\u0644\u0623\u0643\u0648\u0627\u062F \u0648\u0627\u062D\u0641\u0638\u0647\u0627 \u0641\u064A \u0645\u0643\u0627\u0646\u064A\u0646 (\u0645\u062F\u064A\u0631 \u0643\u0644\u0645\u0627\u062A \u0627\u0644\u0633\u0631 + \u0648\u0631\u0642\u0629).</li>\n</ol>\n<h3>\u06281.2 Cloudflare (\u0627\u0644\u0645\u0648\u0642\u0639\u060C \u0627\u0644\u0644\u0648\u062D\u0629\u060C \u0627\u0644\u0628\u0648\u062A\u060C \u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644)</h3>\n<ol>\n<li>\u0627\u0641\u062A\u062D https://dash.cloudflare.com/forgot-password</li>\n<li>\u0627\u0643\u062A\u0628 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0648\u0627\u0636\u063A\u0637. \u0627\u0641\u062A\u062D \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0648\u0627\u062A\u0628\u0639 \u0627\u0644\u0644\u064A\u0646\u0643.</li>\n<li><strong>\u0644\u0648 \u0639\u0627\u0645\u0644 2FA \u0648\u0645\u0639\u062F\u062A\u0634 \u0645\u0639\u0627\u0643 \u0627\u0644\u0623\u0643\u0648\u0627\u062F:</strong> \u0627\u0633\u062A\u062E\u062F\u0645 Recovery codes \u0628\u062A\u0648\u0639 Cloudflare (\u0644\u0648 \u0645\u062D\u0641\u0648\u0638\u064A\u0646). \u0644\u0648 \u0645\u0641\u064A\u0634\u060C \u0644\u0627\u0632\u0645 \u062F\u0639\u0645 Cloudflare: https://support.cloudflare.com . <em>\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628.</em></li>\n<li><strong>API token \u0627\u062A\u0633\u0631\u0651\u0628:</strong> My Profile &gt; API Tokens &gt; \u0627\u0644\u0640 token &gt; <strong>Roll</strong> \u0623\u0648 <strong>Delete</strong>. \u0628\u0639\u062F\u0647\u0627 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 \u0644\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u062C\u062F\u064A\u062F (\u0623\u0646\u0627 \u0628\u062D\u062F\u0651\u062B\u0647 \u0641\u064A \u0627\u0644\u0623\u062F\u0648\u0627\u062A).</li>\n<li>\u0645\u0639\u0631\u0651\u0641 \u0627\u0644\u062D\u0633\u0627\u0628 (Account ID) \u0645\u0634 \u0633\u0631\u0651 \u0644\u0643\u0646 \u0645\u062A\u0646\u0634\u0631\u0647\u0648\u0634 \u0645\u0646 \u063A\u064A\u0631 \u062F\u0627\u0639\u064A.</li>\n</ol>\n<h3>\u06281.3 \u062A\u0648\u0643\u0646 \u0628\u0648\u062A \u062A\u0644\u064A\u062C\u0631\u0627\u0645 (BotFather)</h3>\n<ol>\n<li>\u0627\u0641\u062A\u062D \u062A\u0644\u064A\u062C\u0631\u0627\u0645 \u0648\u0643\u0644\u0651\u0645 <strong>@BotFather</strong>.</li>\n<li>\u0627\u0628\u0639\u062A <code>/mybots</code> \u0648\u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u0628\u0648\u062A.</li>\n<li>\u0627\u0636\u063A\u0637 <strong>API Token</strong>. \u0647\u064A\u0639\u0631\u0636\u0647 (\u062F\u0647 \u0628\u064A\u062A\u0639\u0631\u0636 \u0641\u064A \u0627\u0644\u0645\u062D\u0627\u062F\u062B\u0629\u060C \u0645\u062A\u0635\u0648\u0631\u0647\u0648\u0634).</li>\n<li>\u0644\u0648 \u0627\u062A\u0633\u0631\u0651\u0628: <strong>API Token &gt; Revoke current token</strong>. \u0627\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u0642\u062F\u064A\u0645 \u064A\u0645\u0648\u062A \u0641\u0648\u0631\u064B\u0627.</li>\n<li>\u062D\u062F\u0651\u062B \u0627\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u062C\u062F\u064A\u062F \u0641\u064A Cloudflare: Workers &amp; Pages &gt; <code>medmaster-bot</code> &gt; Settings &gt; Variables and Secrets &gt; \u0639\u062F\u0651\u0644 \u0627\u0644\u0633\u0631 (\u0627\u0633\u0645\u0647 \u0645\u0648\u062C\u0648\u062F \u0647\u0646\u0627\u0643) &gt; Deploy. \u0623\u0648 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 \u0648\u0623\u0646\u0627 \u0623\u062D\u062F\u0651\u062B\u0647.</li>\n<li><strong>\u0627\u0644\u0645\u062A\u0648\u0642\u0639:</strong> \u0627\u0628\u0639\u062A <code>/start</code> \u0644\u0644\u0628\u0648\u062A \u0648\u062A\u0644\u0627\u0642\u064A\u0647 \u0628\u064A\u0631\u062F.</li>\n<li><strong>\u0644\u0648 \u0641\u0634\u0644:</strong> \u062A\u0623\u0643\u062F \u0625\u0646 \u0645\u0641\u064A\u0634 \u0645\u0633\u0627\u0641\u0629 \u0632\u064A\u0627\u062F\u0629 \u0641\u064A \u0623\u0648\u0644 \u0623\u0648 \u0622\u062E\u0631 \u0627\u0644\u062A\u0648\u0643\u0646.</li>\n</ol>\n<h3>\u06281.4 \u062D\u0633\u0627\u0628 \u062C\u0648\u062C\u0644 (\u0644\u0644\u062A\u0633\u062C\u064A\u0644 \u0641\u064A Play Console \u0648\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 \u0628\u062C\u0648\u062C\u0644)</h3>\n<ol>\n<li>https://accounts.google.com/signin/recovery</li>\n<li>\u0627\u0643\u062A\u0628 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0648\u0627\u062A\u0628\u0639 \u0627\u0644\u0623\u0633\u0626\u0644\u0629 (\u0622\u062E\u0631 \u0628\u0627\u0633\u0648\u0631\u062F \u062A\u0641\u062A\u0643\u0631\u0647\u060C \u0645\u0648\u0628\u0627\u064A\u0644 \u0627\u0644\u0627\u0633\u062A\u0631\u062C\u0627\u0639\u060C \u0625\u064A\u0645\u064A\u0644 \u0627\u0644\u0627\u0633\u062A\u0631\u062C\u0627\u0639).</li>\n<li>\u062C\u0631\u0651\u0628 \u0645\u0646 \u0646\u0641\u0633 \u0627\u0644\u0645\u0648\u0628\u0627\u064A\u0644 \u0648\u0627\u0644\u0644\u0627\u0628\u062A\u0648\u0628 \u0627\u0644\u0644\u064A \u0643\u0646\u062A \u062F\u0627\u064A\u0645\u064B\u0627 \u0628\u062A\u062F\u062E\u0644 \u0645\u0646\u0647\u0645\u060C \u0644\u0623\u0646 \u062C\u0648\u062C\u0644 \u0628\u062A\u062B\u0642 \u0641\u064A\u0647\u0645 \u0623\u0643\u062A\u0631.</li>\n<li><strong>\u0644\u0648 \u0641\u0634\u0644:</strong> \u0627\u0633\u062A\u0646\u0649 \u064A\u0648\u0645 \u0648\u062C\u0631\u0651\u0628 \u062A\u0627\u0646\u064A. \u062C\u0648\u062C\u0644 \u0645\u0641\u064A\u0634 \u062F\u0639\u0645 \u0628\u0634\u0631\u064A \u0644\u0644\u062D\u0633\u0627\u0628\u0627\u062A \u0627\u0644\u0639\u0627\u062F\u064A\u0629. \u0639\u0634\u0627\u0646 \u0643\u062F\u0647 \u0641\u0639\u0651\u0644 <strong>Recovery phone + Recovery email</strong> \u0645\u0646 \u062F\u0644\u0648\u0642\u062A\u064A.</li>\n<li>\u0641\u0639\u0651\u0644 \u0627\u0644\u062A\u062D\u0642\u0642 \u0628\u062E\u0637\u0648\u062A\u064A\u0646 \u0648\u062E\u0632\u0651\u0646 Backup codes.</li>\n</ol>\n<h3>\u06281.5 \u0645\u0641\u062A\u0627\u062D \u062A\u0648\u0642\u064A\u0639 \u0623\u0646\u062F\u0631\u0648\u064A\u062F (keystore): \u063A\u064A\u0631 \u0642\u0627\u0628\u0644 \u0644\u0644\u0627\u0633\u062A\u0631\u062C\u0627\u0639</h3>\n<ul>\n<li><strong>\u062F\u0647 \u0623\u062E\u0637\u0631 \u0645\u0644\u0641.</strong> \u0644\u0648 \u0636\u0627\u0639\u060C \u0645\u0634 \u0647\u062A\u0642\u062F\u0631 \u062A\u0646\u0632\u0651\u0644 \u062A\u062D\u062F\u064A\u062B\u0627\u062A \u0644\u0646\u0641\u0633 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0639\u0644\u0649 \u0646\u0641\u0633 \u0627\u0644\u062A\u0648\u0642\u064A\u0639 (\u0639\u0644\u0649 Google Play \u0645\u0645\u0643\u0646 \u062A\u0637\u0644\u0628 Upload key reset \u0644\u0648 \u0645\u0641\u0639\u0651\u0644 Play App Signing\u060C \u0628\u0633 \u062F\u0647 \u0645\u0634 \u062D\u0627\u0644\u0629 \u0627\u0644\u0640 APK \u0627\u0644\u0645\u0628\u0627\u0634\u0631).</li>\n<li><strong>\u0627\u0644\u0648\u0642\u0627\u064A\u0629 (\u0627\u0639\u0645\u0644\u0647\u0627 \u0627\u0644\u0646\u0647\u0627\u0631\u062F\u0629):</strong></li>\n<li>\u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0646\u0633\u062E\u0629 \u0627\u0644\u0640 keystore \u0628\u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629 (\u0645\u0634 \u0641\u064A \u0627\u0644\u0634\u0627\u062A).</li>\n<li>\u0627\u0646\u0633\u062E\u0647 \u0641\u064A 3 \u0623\u0645\u0627\u0643\u0646: \u0641\u0644\u0627\u0634\u0629\u060C \u062D\u0633\u0627\u0628 \u062A\u062E\u0632\u064A\u0646 \u062A\u0627\u0646\u064A\u060C \u0648\u0645\u062F\u064A\u0631 \u0643\u0644\u0645\u0627\u062A \u0627\u0644\u0633\u0631 (\u0643\u0645\u0631\u0641\u0642 \u0645\u0634\u0641\u0651\u0631).</li>\n<li>\u0633\u062C\u0651\u0644 \u0627\u0633\u0645 \u0627\u0644\u0640 alias \u0648\u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0641\u064A \u0645\u062F\u064A\u0631 \u0643\u0644\u0645\u0627\u062A \u0627\u0644\u0633\u0631 (\u0645\u0634 \u0641\u064A \u0645\u0644\u0641 \u0646\u0635\u064A).</li>\n<li><strong>\u0644\u0648 \u0636\u0627\u0639 \u0641\u0639\u0644\u064B\u0627:</strong> \u0627\u0644\u062D\u0644 \u0627\u0644\u0648\u062D\u064A\u062F \u062A\u0637\u0628\u064A\u0642 \u062C\u062F\u064A\u062F \u0628\u0627\u0633\u0645 \u062D\u0632\u0645\u0629 (package name) \u062C\u062F\u064A\u062F\u060C \u0648\u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646 \u064A\u062D\u0645\u0651\u0644\u0648\u0647 \u0645\u0646 \u062C\u062F\u064A\u062F. \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u062C\u0647\u0651\u0632\u0647.</li>\n</ul>\n<h3>\u06281.6 \u062D\u0633\u0627\u0628 Google Play Console</h3>\n<ol>\n<li>\u0646\u0641\u0633 \u0627\u0633\u062A\u0631\u062C\u0627\u0639 \u062D\u0633\u0627\u0628 \u062C\u0648\u062C\u0644 (\u06281.4).</li>\n<li>\u0631\u0633\u0648\u0645 \u0627\u0644\u062A\u0633\u062C\u064A\u0644 \u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629 <strong>25 \u062F\u0648\u0644\u0627\u0631 (\u062A\u0643\u0644\u0641\u0629)</strong> (https://support.google.com/googleplay/android-developer/answer/6112435).</li>\n<li>\u0627\u0644\u062D\u0633\u0627\u0628\u0627\u062A \u0627\u0644\u0634\u062E\u0635\u064A\u0629 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0645\u062D\u062A\u0627\u062C\u0629 \u0627\u062E\u062A\u0628\u0627\u0631 \u0645\u063A\u0644\u0642 \u0628\u0640 <strong>12 \u0645\u062E\u062A\u0628\u0631 \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644 \u0644\u0645\u062F\u0629 14 \u064A\u0648\u0645</strong> \u0642\u0628\u0644 \u0627\u0644\u0646\u0634\u0631 (https://support.google.com/googleplay/android-developer/answer/14151465). \u062A\u062D\u0642\u0642 \u0645\u0646 \u0627\u0644\u0635\u0641\u062D\u0629 \u0648\u0642\u062A \u0627\u0644\u062A\u0633\u062C\u064A\u0644 \u0644\u0623\u0646 \u0627\u0644\u0634\u0631\u0648\u0637 \u0628\u062A\u062A\u063A\u064A\u0631.</li>\n</ol>\n<h3>\u06281.7 \u0625\u064A\u0645\u064A\u0644 \u0627\u0644\u0623\u062F\u0645\u0646</h3>\n<p>\u0644\u0648 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0627\u0644\u0623\u0633\u0627\u0633\u064A \u0646\u0641\u0633\u0647 \u0636\u0627\u0639\u060C \u0643\u0644 \u0627\u0644\u0644\u064A \u0641\u0648\u0642 \u0628\u064A\u0642\u0639. \u0641\u0639\u0651\u0644 \u0627\u0633\u062A\u0631\u062C\u0627\u0639 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0623\u0648\u0644\u064B\u0627.</p>" }, { "id": "B2", "part": "B", "title": "\u06282. \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645: \u0627\u0644\u0627\u0633\u062A\u062E\u062F\u0627\u0645 \u0627\u0644\u064A\u0648\u0645\u064A", "html": "<p>\u0644\u064A\u0646\u0643 \u0627\u0644\u0644\u0648\u062D\u0629 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644 (\u0642\u0633\u0645 3). <strong>\u0645\u062A\u0646\u0634\u0631\u0647\u0648\u0634.</strong></p>\n<p><strong>\u0643\u0644 \u064A\u0648\u0645 (\u062F\u0642\u064A\u0642\u062A\u064A\u0646):</strong>\n1. \u0627\u0641\u062A\u062D \u0627\u0644\u0644\u0648\u062D\u0629 \u0648\u0633\u062C\u0651\u0644 \u062F\u062E\u0648\u0644.\n2. \u0627\u0641\u062A\u062D <strong>\u{1FA7A} \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629</strong>. \u0627\u0644\u0645\u062A\u0648\u0642\u0639: \u0627\u0644\u0645\u0648\u0642\u0639 \u0633\u0644\u064A\u0645.\n3. \u0634\u0648\u0641 <strong>\u{1F4CA} \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646 \u0648\u0627\u0644\u0625\u062D\u0635\u0627\u0626\u064A\u0627\u062A</strong>.\n4. \u0634\u0648\u0641 <strong>\u0628\u0644\u0627\u063A\u0627\u062A \u0623\u0633\u0639\u0627\u0631 \u0627\u0644\u0623\u062F\u0648\u064A\u0629</strong> \u0648\u0627\u0642\u0628\u0644 \u0623\u0648 \u0627\u0631\u0641\u0636.</p>\n<p><strong>\u0644\u0648 \u0639\u0627\u064A\u0632 \u062A\u062E\u0641\u064A \u062C\u0632\u0621 \u0641\u064A\u0647 \u063A\u0644\u0637\u0629:</strong> \u{1F5C2} \u0625\u062F\u0627\u0631\u0629 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 &gt; \u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u062C\u0632\u0621 &gt; \u0625\u062E\u0641\u0627\u0621 &gt; \u062D\u0641\u0638. \u0627\u0644\u062C\u0632\u0621 \u0628\u064A\u062E\u062A\u0641\u064A \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 (\u0627\u0644\u0645\u0644\u0641\u0627\u062A \u0645\u062A\u062A\u0645\u0633\u062D\u0634). \u0644\u0644\u0631\u062C\u0648\u0639: \u0625\u0638\u0647\u0627\u0631.</p>\n<p><strong>\u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0623\u062E\u0637\u0627\u0621 (Logs):</strong>\n1. https://dash.cloudflare.com &gt; Workers &amp; Pages.\n2. \u0627\u062E\u062A\u0627\u0631 <code>medmaster-bot</code> (\u0644\u0644\u0628\u0648\u062A) \u0623\u0648 <code>mye-med-auth</code> (\u0644\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644).\n3. \u062A\u0628\u0648\u064A\u0628 <strong>Logs</strong> &gt; Begin log stream.\n4. \u0627\u0639\u0645\u0644 \u0627\u0644\u062D\u0627\u062C\u0629 \u0627\u0644\u0644\u064A \u0628\u062A\u0636\u0631\u0628 (\u0645\u062B\u0644\u064B\u0627 \u0627\u0628\u0639\u062A \u0623\u0645\u0631 \u0644\u0644\u0628\u0648\u062A) \u0648\u0634\u0648\u0641 \u0627\u0644\u0633\u0637\u0631 \u0627\u0644\u0623\u062D\u0645\u0631.\n5. \u0635\u0648\u0651\u0631 \u0627\u0644\u0634\u0627\u0634\u0629 \u0648\u0627\u0628\u0639\u062A\u0647\u0627 \u0644\u064A \u0645\u0646 \u063A\u064A\u0631 \u0623\u064A \u062A\u0648\u0643\u0646.</p>\n<p><strong>\u062A\u062F\u0648\u064A\u0631 (Rotate) \u062A\u0648\u0643\u0646 \u0627\u062A\u0633\u0631\u0651\u0628:</strong> \u0627\u062A\u0628\u0639 \u0627\u0644\u0642\u0633\u0645 \u0627\u0644\u0645\u0646\u0627\u0633\u0628 \u0641\u064A \u06281 (GitHub / Cloudflare / BotFather) \u062B\u0645 \u0627\u0637\u0644\u0628 \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629.</p>\n<p><strong>\u062A\u063A\u064A\u064A\u0631 \u0628\u0627\u0633\u0648\u0631\u062F \u0627\u0644\u0644\u0648\u062D\u0629:</strong> \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629.</p>" }, { "id": "B3", "part": "B", "title": "\u06283. \u0625\u062F\u0627\u0631\u0629 \u0627\u0644\u0623\u0631\u0628\u0639 \u0648\u0627\u062C\u0647\u0627\u062A \u0645\u0646 \u0645\u0643\u0627\u0646 \u0648\u0627\u062D\u062F (\u0627\u0644\u0645\u0648\u0642\u0639\u060C \u0623\u0646\u062F\u0631\u0648\u064A\u062F\u060C \u0648\u064A\u0646\u062F\u0648\u0632\u060C \u0627\u0644\u0628\u0648\u062A)", "html": "<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u0648\u0627\u062C\u0647\u0629</th>\n<th>\u0627\u0644\u0644\u064A \u0628\u062A\u062A\u062D\u0643\u0645 \u0641\u064A\u0647 \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629</th>\n<th>\u0627\u0644\u0644\u064A \u0645\u062D\u062A\u0627\u062C \u0628\u0646\u0627\u0621</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639 + \u0648\u064A\u0646\u062F\u0648\u0632</td>\n<td>\u0625\u062E\u0641\u0627\u0621/\u062A\u0631\u062A\u064A\u0628/\u0627\u0633\u0645\u060C \u0625\u0639\u0644\u0627\u0646\u060C \u0635\u064A\u0627\u0646\u0629\u060C \u0643\u0627\u0631\u062A \u0645\u0645\u064A\u0632</td>\n<td>\u0645\u062D\u062A\u0648\u0649 \u062C\u062F\u064A\u062F: \u064A\u062A\u0646\u0634\u0631 \u0645\u0646 \u0627\u0644\u0623\u062F\u0648\u0627\u062A</td>\n</tr>\n<tr>\n<td>\u0623\u0646\u062F\u0631\u0648\u064A\u062F</td>\n<td>\u0627\u0644\u062D\u062F \u0627\u0644\u0623\u062F\u0646\u0649 \u0644\u0644\u0646\u0633\u062E\u0629\u060C \u0644\u064A\u0646\u0643 \u0627\u0644\u062A\u062D\u062F\u064A\u062B\u060C \u0627\u0644\u0625\u0639\u0644\u0627\u0646</td>\n<td>\u0623\u064A \u062A\u063A\u064A\u064A\u0631 \u0641\u064A \u0627\u0644\u0643\u0648\u062F \u0623\u0648 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0645\u062F\u0645\u062C\u0629: APK \u062C\u062F\u064A\u062F \u0628\u0643\u0644\u0645\u062A\u0643</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0628\u0648\u062A</td>\n<td>\u0625\u064A\u0642\u0627\u0641 \u0623\u0648\u0627\u0645\u0631\u060C \u0628\u062B \u0631\u0633\u0627\u0644\u0629\u060C \u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0645\u062D\u062A\u0648\u0649</td>\n<td>\u0643\u0648\u062F \u062C\u062F\u064A\u062F: \u06285</td>\n</tr>\n</tbody>\n</table>\n<p><strong>\u0642\u0627\u0639\u062F\u0629:</strong> \u0623\u064A \u062D\u0627\u062C\u0629 \u0628\u062A\u062A\u063A\u064A\u0651\u0631 \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 \u0628\u062A\u062A\u062E\u0632\u0651\u0646 \u0643\u0625\u0639\u062F\u0627\u062F. \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0628\u064A\u0642\u0631\u0627\u0647\u0627 \u0644\u0645\u0627 \u064A\u0641\u062A\u062D \u0648\u0645\u0639\u0627\u0647 \u0646\u062A.</p>" }, { "id": "B4", "part": "B", "title": "\u06284. \u062A\u0633\u0644\u064A\u0645 \u0627\u0644\u0645\u0634\u0631\u0648\u0639 \u0643\u0644\u0647 \u0644\u062D\u062F \u062A\u0627\u0646\u064A (Handover)", "html": "<ol>\n<li>\u0627\u0639\u0645\u0644 \u062D\u0633\u0627\u0628 \u0625\u064A\u0645\u064A\u0644 \u062E\u0627\u0635 \u0628\u0627\u0644\u0645\u0634\u0631\u0648\u0639 \u0644\u0648 \u0645\u0641\u064A\u0634.</li>\n<li>GitHub: Settings &gt; Collaborators \u0644\u0644\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062E\u0627\u0635 <code>mye-svg/mye-med-source</code> \u0648\u0623\u0636\u0641 \u0627\u0644\u0634\u062E\u0635 (Role: Write). \u0644\u0646\u0642\u0644 \u0627\u0644\u0645\u0644\u0643\u064A\u0629 \u0643\u0627\u0645\u0644\u0629: Settings &gt; Danger zone &gt; Transfer.</li>\n<li>Cloudflare: Manage Account &gt; Members &gt; Invite (\u0635\u0644\u0627\u062D\u064A\u0629 Administrator).</li>\n<li>BotFather: \u0645\u0641\u064A\u0634 \u0645\u0634\u0627\u0631\u0643\u0629\u060C \u0627\u0644\u0634\u062E\u0635 \u0628\u064A\u0627\u062E\u062F \u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629. \u0628\u0639\u062F\u0647\u0627 \u0627\u0639\u0645\u0644 Revoke \u0644\u0648 \u0645\u0634 \u0648\u0627\u062B\u0642.</li>\n<li>keystore: \u0633\u0644\u0651\u0645\u0647 \u0628\u0646\u0641\u0633 \u0637\u0631\u064A\u0642\u0629 \u0627\u0644\u062E\u0632\u0646\u0629.</li>\n<li>\u0623\u0639\u0637\u064A\u0647 \u0627\u0644\u062F\u0644\u064A\u0644 \u062F\u0647 + \u0645\u0644\u0641 \u0627\u0644\u0623\u0642\u0633\u0627\u0645 (\u0627\u0644\u0623\u0648\u0644).</li>\n<li>\u063A\u064A\u0651\u0631 \u0643\u0644 \u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F\u0627\u062A \u0628\u0639\u062F \u0627\u0644\u062A\u0633\u0644\u064A\u0645 \u0644\u0648 \u0633\u0644\u0651\u0645\u062A\u0647\u0627.</li>\n</ol>" }, { "id": "B5", "part": "B", "title": "\u06285. \u0623\u0648\u0644 7 \u0623\u064A\u0627\u0645 \u0628\u0639\u062F \u0627\u0644\u0625\u0637\u0644\u0627\u0642", "html": "<ul>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 1:</strong> \u0627\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0645\u0646 \u0645\u0648\u0628\u0627\u064A\u0644\u064A\u0646 \u0645\u062E\u062A\u0644\u0641\u064A\u0646 \u0648\u0628\u0631\u0627\u0648\u0632\u0631\u064A\u0646. \u062C\u0631\u0651\u0628 \u0627\u0644\u062F\u062E\u0648\u0644\u060C \u0641\u062A\u062D \u0645\u0627\u062F\u0629\u060C \u0641\u064A\u062F\u064A\u0648\u060C \u0627\u0645\u062A\u062D\u0627\u0646. \u0634\u063A\u0651\u0644 \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 2:</strong> \u0627\u0637\u0644\u0628 \u0645\u0646 5 \u0623\u0635\u062D\u0627\u0628 \u064A\u062C\u0631\u0651\u0628\u0648\u0627 \u0648\u064A\u0628\u0639\u062A\u0648\u0644\u0643 \u0643\u0644 \u062D\u0627\u062C\u0629 \u0645\u0634 \u0645\u0641\u0647\u0648\u0645\u0629.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 3:</strong> \u0631\u0627\u062C\u0639 \u0627\u0644\u0623\u062E\u0637\u0627\u0621 \u0641\u064A Logs (\u06282). \u0635\u0644\u0651\u062D \u0627\u0644\u0623\u0647\u0645.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 4:</strong> \u0631\u0627\u062C\u0639 \u0628\u0644\u0627\u063A\u0627\u062A \u0627\u0644\u0623\u0633\u0639\u0627\u0631 \u0648\u0627\u0644\u0628\u0644\u0627\u063A\u0627\u062A \u0645\u0646 \u0627\u0644\u0628\u0648\u062A.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 5:</strong> \u0627\u0646\u0634\u0631 \u0625\u0639\u0644\u0627\u0646 \u0642\u0635\u064A\u0631 \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629 \u064A\u0634\u0643\u0631 \u0648\u064A\u0637\u0644\u0628 \u0645\u0644\u0627\u062D\u0638\u0627\u062A.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 6:</strong> \u0631\u0627\u062C\u0639 \u062D\u062F\u0648\u062F \u0627\u0644\u0645\u062C\u0627\u0646\u064A (Workers Free: 100,000 \u0637\u0644\u0628/\u064A\u0648\u0645\u060C D1 Free: 5 \u0645\u0644\u064A\u0648\u0646 \u0642\u0631\u0627\u0621\u0629 \u0635\u0641/\u064A\u0648\u0645 \u0648100 \u0623\u0644\u0641 \u0643\u062A\u0627\u0628\u0629/\u064A\u0648\u0645\u060C 5 \u062C\u064A\u062C\u0627 \u062A\u062E\u0632\u064A\u0646). \u0644\u0648 \u0642\u0631\u0628\u062A\u060C \u0642\u0648\u0644\u064A.</li>\n<li><strong>\u0627\u0644\u064A\u0648\u0645 7:</strong> \u062E\u064F\u062F \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0643\u0627\u0645\u0644\u0629 (\u0642\u0633\u0645 11 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644) \u0648\u0642\u0631\u0631 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u062C\u0627\u064A.</li>\n</ul>" }, { "id": "B6", "part": "B", "title": "\u06286. \u0623\u062F\u0648\u0627\u062A \u0627\u0644\u0623\u062F\u0645\u0646 \u0641\u064A \u0627\u0644\u0628\u0648\u062A (\u0625\u0632\u0627\u064A \u062A\u062A\u0628\u0646\u064A)", "html": '<p>\u0627\u0644\u0628\u0648\u062A \u062F\u0647 Worker (<code>bot/worker.js</code>). \u0627\u0644\u0623\u062F\u0648\u0627\u062A \u062F\u064A <strong>\u0627\u0642\u062A\u0631\u0627\u062D \u062A\u0635\u0645\u064A\u0645\u060C \u0644\u0633\u0647 \u0645\u062A\u0628\u0646\u062A\u0634</strong> (\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628):\n1. <strong>\u0623\u0648\u0627\u0645\u0631 \u0627\u0644\u0623\u062F\u0645\u0646:</strong> <code>/admin</code> \u0628\u062A\u0634\u062A\u063A\u0644 \u0628\u0633 \u0644\u0648 \u0631\u0642\u0645 \u062A\u0644\u064A\u062C\u0631\u0627\u0645 \u0628\u062A\u0627\u0639\u0643 (user id) \u0636\u0645\u0646 \u0642\u0627\u0626\u0645\u0629 \u0627\u0644\u0623\u062F\u0645\u0646 \u0627\u0644\u0645\u062E\u0632\u0651\u0646\u0629 \u0643\u0633\u0631 \u0641\u064A Cloudflare.\n2. <strong>/stats:</strong> \u0639\u062F\u062F \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646 \u0648\u0622\u062E\u0631 \u0646\u0634\u0627\u0637.\n3. <strong>/broadcast \u0646\u0635:</strong> \u0628\u064A\u0628\u0639\u062A \u0644\u0643\u0644 \u0627\u0644\u0645\u0634\u062A\u0631\u0643\u064A\u0646. \u062D\u062F \u062A\u0644\u064A\u062C\u0631\u0627\u0645: \u062D\u0648\u0627\u0644\u064A 30 \u0631\u0633\u0627\u0644\u0629 \u0641\u064A \u0627\u0644\u062B\u0627\u0646\u064A\u0629\u060C \u0641\u0627\u0644\u0628\u062B \u0628\u064A\u062A\u0642\u0633\u0651\u0645 \u0639\u0644\u0649 \u062F\u0641\u0639\u0627\u062A.\n4. <strong>\u0631\u0641\u0639 \u0645\u062D\u062A\u0648\u0649 \u0645\u0646 \u062A\u0644\u064A\u062C\u0631\u0627\u0645:</strong> \u062A\u0628\u0639\u062A \u0645\u0644\u0641 PDF \u0623\u0648 \u0641\u064A\u062F\u064A\u0648 \u0644\u0644\u0628\u0648\u062A \u0648\u0647\u0648 \u064A\u0631\u0641\u0639\u0647 \u0644\u0644\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062E\u0627\u0635 (\u0627\u0644\u062A\u0648\u0643\u0646 \u0641\u064A \u0627\u0644\u062E\u0632\u0646\u0629) \u0648\u064A\u0636\u064A\u0641\u0647 \u0643\u0645\u0633\u0648\u062F\u0629\u060C \u0648\u0628\u0639\u062F\u0647\u0627 \u0632\u0631 "\u0646\u0634\u0631" \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629.\n5. <strong>\u0625\u062F\u0627\u0631\u0629 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646 (Moderation):</strong> <code>/ban id</code> \u0648<code>/unban id</code> \u0648\u0642\u0627\u0626\u0645\u0629 \u0633\u0648\u062F\u0627 \u0645\u062D\u0641\u0648\u0638\u0629 \u0641\u064A KV.\n6. <strong>\u062A\u0643\u0644\u0641\u0629:</strong> \u0645\u062C\u0627\u0646\u064A \u0636\u0645\u0646 \u062D\u062F\u0648\u062F Workers Free. [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u0628\u0646\u064A\u0647\u0627 (\u0628\u0643\u0644\u0645\u062A\u0643).</p>' }, { "id": "B7", "part": "B", "title": "\u06287. \u0623\u0641\u0643\u0627\u0631 \u0630\u0643\u0627\u0621 \u0627\u0635\u0637\u0646\u0627\u0639\u064A \u0645\u062C\u0627\u0646\u064A\u0629", "html": '<ul>\n<li><strong>Cloudflare Workers AI:</strong> \u0641\u064A\u0647 \u062D\u062F \u0645\u062C\u0627\u0646\u064A \u064A\u0648\u0645\u064A (\u062A\u062D\u0642\u0642 \u0645\u0646 https://developers.cloudflare.com/workers-ai/platform/pricing/ \u0648\u0642\u062A \u0627\u0644\u0627\u0633\u062A\u062E\u062F\u0627\u0645). \u0645\u0646\u0627\u0633\u0628 \u0644\u0634\u0631\u062D \u0642\u0635\u064A\u0631 \u0648\u062A\u0644\u062E\u064A\u0635.</li>\n<li><strong>\u0648\u0627\u062C\u0647\u0627\u062A LLM \u0628\u062D\u0635\u0629 \u0645\u062C\u0627\u0646\u064A\u0629:</strong> (\u0645\u062B\u0644 Google AI Studio \u0648\u063A\u064A\u0631\u0647\u0627) \u0627\u0644\u062D\u062F\u0648\u062F \u0648\u0627\u0644\u0634\u0631\u0648\u0637 \u0628\u062A\u062A\u063A\u064A\u0631 \u0648\u0628\u062A\u062A\u063A\u064A\u0651\u0631 \u0627\u0644\u062E\u0635\u0648\u0635\u064A\u0629: <strong>\u0627\u0642\u0631\u0623 \u0627\u0644\u0634\u0631\u0648\u0637 \u0642\u0628\u0644 \u0645\u0627 \u062A\u0631\u0633\u0644 \u0623\u064A \u0628\u064A\u0627\u0646\u0627\u062A \u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646</strong>.</li>\n<li><strong>\u0627\u0644\u0623\u0645\u0627\u0646 \u0627\u0644\u0637\u0628\u064A (\u0625\u0644\u0632\u0627\u0645\u064A):</strong> \u0643\u0644 \u0631\u062F \u0644\u0627\u0632\u0645 \u064A\u062D\u0645\u0644: "\u0644\u0644\u062A\u0639\u0644\u0651\u0645 \u0641\u0642\u0637\u060C \u0645\u0634 \u0628\u062F\u064A\u0644 \u0644\u0644\u0637\u0628\u064A\u0628". \u0645\u0645\u0646\u0648\u0639 \u062C\u0631\u0639\u0627\u062A \u0623\u0648 \u062A\u0634\u062E\u064A\u0635 \u0644\u062D\u0627\u0644\u0629 \u0634\u062E\u0635. \u0627\u0631\u0628\u0637 \u0643\u0644 \u0625\u062C\u0627\u0628\u0629 \u0628\u0645\u0635\u062F\u0631 \u0645\u0646 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0645\u0648\u062C\u0648\u062F (RAG \u0628\u0633\u064A\u0637)\u060C \u0648\u0644\u0648 \u0645\u0641\u064A\u0634 \u0645\u0635\u062F\u0631 \u0642\u0648\u0644 "\u0645\u0634 \u0644\u0627\u0642\u064A".</li>\n<li><strong>\u0627\u0644\u062D\u062F\u0648\u062F:</strong> \u0637\u0644\u0628\u0627\u062A \u0641\u064A \u0627\u0644\u062F\u0642\u064A\u0642\u0629 \u0645\u062D\u062F\u0648\u062F\u0629. \u0627\u0633\u062A\u062E\u062F\u0645 \u0643\u0627\u0634 \u0644\u0644\u0623\u0633\u0626\u0644\u0629 \u0627\u0644\u0645\u062A\u0643\u0631\u0631\u0629.</li>\n</ul>' }, { "id": "B8", "part": "B", "title": "\u06288. \u0623\u0641\u0643\u0627\u0631 \u0645\u064A\u0632\u0627\u062A (\u0648\u0627\u0644\u062A\u0643\u0644\u0641\u0629 \u0628\u0635\u0631\u0627\u062D\u0629)", "html": "<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u0641\u0643\u0631\u0629</th>\n<th>\u0627\u0644\u0635\u0639\u0648\u0628\u0629</th>\n<th>\u0627\u0644\u062A\u0643\u0644\u0641\u0629</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0645\u062E\u0637\u0637 \u0645\u0630\u0627\u0643\u0631\u0629 \u064A\u0648\u0645\u064A</td>\n<td>\u0645\u062A\u0648\u0633\u0637</td>\n<td>\u0645\u062C\u0627\u0646\u064A</td>\n</tr>\n<tr>\n<td>\u062A\u0643\u0631\u0627\u0631 \u0645\u062A\u0628\u0627\u0639\u062F (Spaced repetition) \u0644\u0644\u0643\u0631\u0648\u062A</td>\n<td>\u0645\u062A\u0648\u0633\u0637</td>\n<td>\u0645\u062C\u0627\u0646\u064A\u060C \u0639\u0644\u0649 \u0627\u0644\u062C\u0647\u0627\u0632</td>\n</tr>\n<tr>\n<td>\u0641\u0644\u0627\u0634 \u0643\u0627\u0631\u062F\u0632 \u0645\u0646 \u0627\u0644\u0623\u0633\u0626\u0644\u0629 \u0627\u0644\u063A\u0644\u0637</td>\n<td>\u0633\u0647\u0644</td>\n<td>\u0645\u062C\u0627\u0646\u064A</td>\n</tr>\n<tr>\n<td>\u0633\u0624\u0627\u0644 \u0627\u0644\u064A\u0648\u0645 (MCQ) \u0639\u0628\u0631 \u0627\u0644\u0628\u0648\u062A</td>\n<td>\u0633\u0647\u0644</td>\n<td>\u0645\u062C\u0627\u0646\u064A</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0625\u062C\u0627\u0628\u0629 \u0639\u0644\u0649 \u0627\u0644\u0634\u0643\u0648\u0643 \u0628\u0645\u0635\u0627\u062F\u0631</td>\n<td>\u0635\u0639\u0628</td>\n<td>\u0645\u062C\u0627\u0646\u064A \u0636\u0645\u0646 \u062D\u062F\u0648\u062F</td>\n</tr>\n<tr>\n<td>\u0648\u0636\u0639 \u0623\u0648\u0641\u0644\u0627\u064A\u0646 \u0644\u0645\u0648\u0627\u062F \u0645\u062D\u062F\u062F\u0629</td>\n<td>\u0645\u062A\u0648\u0633\u0637</td>\n<td>\u0645\u062C\u0627\u0646\u064A</td>\n</tr>\n<tr>\n<td>\u0644\u0648\u062D\u0629 \u0645\u062A\u0635\u062F\u0631\u064A\u0646</td>\n<td>\u0645\u062A\u0648\u0633\u0637</td>\n<td>\u0645\u062D\u062A\u0627\u062C \u0642\u0627\u0639\u062F\u0629 \u0628\u064A\u0627\u0646\u0627\u062A\u060C \u062A\u062D\u0642\u0642 \u0645\u0646 \u062D\u062F\u0648\u062F D1</td>\n</tr>\n<tr>\n<td>\u0643\u0644 \u062F\u0647 \u0628\u064A\u062A\u0628\u0646\u064A \u0628\u0643\u0644\u0645\u062A\u0643: UI \u064A\u062A\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 preview \u0642\u0628\u0644 \u0627\u0644\u0625\u0646\u062A\u0627\u062C.</td>\n<td></td>\n<td></td>\n</tr>\n</tbody>\n</table>" }, { "id": "B9", "part": "B", "title": "\u06289. \u0623\u062F\u0627\u0629 \u0627\u0644\u0627\u0633\u062A\u064A\u0643\u0631\u0632 (\u062E\u0637\u0629)", "html": "<ul>\n<li><strong>\u062C\u0648\u0651\u0647 \u0627\u0644\u062A\u0637\u0628\u064A\u0642\u060C \u0645\u062C\u0627\u0646\u064A\u0629\u060C \u0639\u0644\u0649 \u0627\u0644\u062C\u0647\u0627\u0632 (\u0645\u0646 \u063A\u064A\u0631 \u0633\u064A\u0631\u0641\u0631).</strong></li>\n<li>\u0635\u0648\u0631\u0629 \u0644\u0627\u0633\u062A\u064A\u0643\u0631 \u0645\u0639 \u0625\u0632\u0627\u0644\u0629 \u0627\u0644\u062E\u0644\u0641\u064A\u0629\u060C \u0627\u0633\u062A\u064A\u0643\u0631 \u0646\u0635\u060C \u0625\u064A\u0645\u0648\u062C\u064A \u0648\u0623\u0634\u0643\u0627\u0644\u060C \u062A\u0635\u062F\u064A\u0631 WebP \u0628\u0645\u0642\u0627\u0633 512\xD7512.</li>\n<li>\u0627\u0633\u062A\u064A\u0643\u0631 \u0635\u0648\u062A: \u062A\u0633\u062C\u064A\u0644 \u0623\u0648 \u0627\u0633\u062A\u064A\u0631\u0627\u062F\u060C \u0642\u0635\u060C \u0645\u0634\u0627\u0631\u0643\u0629.</li>\n<li><strong>\u063A\u064A\u0631 \u0645\u0628\u0646\u064A\u0629 \u0644\u0633\u0647.</strong> \u0627\u0644\u0648\u0642\u062A \u0627\u0644\u0645\u062A\u0648\u0642\u0639: \u062D\u0648\u0627\u0644\u064A 3 \u0633\u0627\u0639\u0627\u062A \u0628\u0639\u062F \u0627\u0644\u062F\u0644\u064A\u0644. \u0647\u062A\u062A\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 preview \u0648\u0628\u0639\u062F\u0647\u0627 \u0625\u0646\u062A\u0627\u062C. \u0627\u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u0634 \u0647\u064A\u062A\u0628\u0646\u064A \u063A\u064A\u0631 \u0628\u0643\u0644\u0645\u062A\u0643.</li>\n</ul>" }, { "id": "B10", "part": "B", "title": "\u062810. \u0632\u0631\u0627\u0631 \u0631\u0641\u0639 \u0641\u064A\u062F\u064A\u0648 \u0648\u0635\u0648\u0631 \u0648\u0646\u0634\u0631 \u0644\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646 (\u062E\u0637\u0629)", "html": "<ul>\n<li>\u0632\u0631\u0627\u0631 <strong>\u0644\u064A\u0643 \u0625\u0646\u062A \u0628\u0633</strong>\u060C \u0634\u063A\u0627\u0644 \u0639\u0644\u0649 \u0645\u0648\u0628\u0627\u064A\u0644\u0643 \u0648\u0648\u064A\u0646\u062F\u0648\u0632 \u0648\u0627\u0644\u0645\u0648\u0642\u0639\u060C \u0645\u062C\u0627\u0646\u064A.</li>\n<li>\u0627\u0644\u062A\u062E\u0632\u064A\u0646: \u0645\u0633\u062A\u0648\u062F\u0639 GitHub \u062E\u0627\u0635. \u062A\u0648\u0643\u0646 \u0628\u0635\u0644\u0627\u062D\u064A\u0627\u062A \u0645\u062D\u062F\u0648\u062F\u0629 \u0628\u064A\u062A\u062D\u0641\u0638 \u0641\u064A \u0627\u0644\u062E\u0632\u0646\u0629\u060C \u0648\u0628\u064A\u062A\u0633\u062A\u062E\u062F\u0645 \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629 \u0628\u0633.</li>\n<li><strong>\u0646\u0634\u0631 \u0644\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u064A\u0646:</strong> \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 \u0628\u064A\u062A\u062D\u0648\u0651\u0644 \u0627\u0644\u0645\u0644\u0641 \u0644\u0640 release \u062C\u062F\u064A\u062F \u0627\u0633\u0645\u0647 <code>media-vN</code> + \u0645\u0644\u0641 <code>media-manifest.json</code>\u060C \u0645\u0639 \u0632\u0631\u0627\u0631 \u0625\u0644\u063A\u0627\u0621 \u0627\u0644\u0646\u0634\u0631/\u0627\u0644\u0631\u062C\u0648\u0639.</li>\n<li><strong>\u0627\u0644\u062D\u062F\u0648\u062F:</strong> 1000 \u0645\u0644\u0641 \u0641\u064A \u0627\u0644\u0640 release \u0627\u0644\u0648\u0627\u062D\u062F\u060C 2 \u062C\u064A\u062C\u0627 \u0644\u0644\u0645\u0644\u0641\u060C \u0648\u062D\u062F\u0648\u062F \u0645\u0639\u062F\u0644 \u0627\u0644\u0640 API.</li>\n<li><strong>\u063A\u064A\u0631 \u0645\u0628\u0646\u064A\u0629 \u0644\u0633\u0647.</strong> \u0647\u062A\u062A\u0628\u0646\u064A \u0628\u0639\u062F \u0627\u0644\u062F\u0644\u064A\u0644 \u0648\u0627\u0644\u0627\u0633\u062A\u064A\u0643\u0631\u0632\u060C preview \u0627\u0644\u0623\u0648\u0644.</li>\n</ul>" }, { "id": "B11", "part": "B", "title": "\u062811. \u062D\u062F\u0648\u062F \u0627\u0644\u0640 GitHub: 1000 \u0645\u0644\u0641 \u0641\u064A \u0627\u0644\u0640 release", "html": "<ul>\n<li>\u0627\u0644\u0640 release \u0627\u0644\u0648\u0627\u062D\u062F \u0628\u064A\u0642\u0628\u0644 1000 \u0645\u0644\u0641 \u0643\u062D\u062F \u0623\u0642\u0635\u0649. <code>content-v1</code> \u0648\u0635\u0644 \u0644\u0644\u062D\u062F\u060C \u0641\u0645\u062A\u0636\u064A\u0641\u0634 \u0641\u064A\u0647.</li>\n<li>\u0627\u0644\u062D\u0644: release \u062C\u062F\u064A\u062F (\u0645\u062B\u0644\u064B\u0627 <code>content-v3</code>) \u0648\u0627\u0644\u0641\u0647\u0631\u0633 <code>content-index.json</code> \u0628\u064A\u0634\u0627\u0648\u0631 \u0639\u0644\u0649 \u0644\u064A\u0646\u0643\u0627\u062A \u0627\u0644\u0645\u0644\u0641\u0627\u062A \u0627\u0644\u062C\u062F\u064A\u062F\u0629.</li>\n<li>\u0645\u0645\u0646\u0648\u0639 \u062A\u0645\u0633\u062D \u0645\u0644\u0641\u0627\u062A \u0645\u0646 \u0627\u0644\u0640 releases \u0645\u0646 \u063A\u064A\u0631 \u0645\u0648\u0627\u0641\u0642\u062A\u0643 \u0627\u0644\u0635\u0631\u064A\u062D\u0629 (\u0627\u0644\u0642\u0627\u0639\u062F\u0629 5 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644).</li>\n</ul>" }, { "id": "B12", "part": "B", "title": "\u062812. \u0631\u0648\u0627\u0628\u0637 \u0645\u0647\u0645\u0629 (\u0642\u0627\u0626\u0645\u0629 \u0633\u0631\u064A\u0639\u0629)", "html": "<ul>\n<li>\u0627\u0644\u0645\u0648\u0642\u0639: https://mye-med.pages.dev</li>\n<li>Cloudflare: https://dash.cloudflare.com</li>\n<li>GitHub \u0627\u0644\u0639\u0627\u0645 (\u0627\u0644\u062A\u062D\u0645\u064A\u0644\u0627\u062A): https://github.com/mye-svg/mye-med/releases</li>\n<li>Google Play Console: https://play.google.com/console</li>\n<li>BotFather: https://t.me/BotFather</li>\n<li>\u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645: \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644 (\u0642\u0633\u0645 3)</li>\n</ul>" }, { "id": "B13", "part": "B", "title": "\u062813. \u0642\u0628\u0644 \u0623\u064A \u062D\u0627\u062C\u0629 \u0643\u0628\u064A\u0631\u0629 (Checklist)", "html": "<ol>\n<li>\u0627\u0639\u0645\u0644 \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 (\u0642\u0633\u0645 11 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644).</li>\n<li>\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 preview.</li>\n<li>\u0627\u0646\u0634\u0631\u060C \u0648\u0634\u063A\u0651\u0644 \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629 (cards 559 / open fails 0).</li>\n<li>\u062C\u0631\u0651\u0628 \u0645\u0646 \u0645\u0648\u0628\u0627\u064A\u0644 \u062D\u0642\u064A\u0642\u064A.</li>\n<li>\u0644\u0648 \u0628\u0648\u0651\u0638\u062A: Rollback \u0645\u0646 Cloudflare (\u0642\u0633\u0645 5 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644).</li>\n</ol>" }, { "id": "B14", "part": "B", "title": "\u062814. \u0623\u0633\u0626\u0644\u0629 \u0634\u0627\u0626\u0639\u0629", "html": "<ul>\n<li><strong>\u0644\u064A\u0647 \u0645\u0648\u0628\u0627\u064A\u0644\u064A \u0644\u0633\u0647 \u0642\u062F\u064A\u0645\u061F</strong> \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0628\u064A\u0634\u064A\u0644 \u0646\u0633\u062E\u062A\u0647. \u0647\u064A\u062A\u062D\u062F\u0651\u062B \u0641\u064A \u0627\u0644\u062F\u0641\u0639\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629 9.0.16 \u0628\u0643\u0644\u0645\u062A\u0643.</li>\n<li><strong>\u0647\u0644 \u0623\u0642\u062F\u0631 \u0623\u0645\u0633\u062D \u0645\u0644\u0641 \u0645\u0646 GitHub\u061F</strong> \u0645\u0634 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0648\u0627\u0641\u0642\u062A\u0643 \u0627\u0644\u0635\u0631\u064A\u062D\u0629. \u0627\u0633\u062A\u0634\u0631\u0646\u064A.</li>\n<li><strong>\u0647\u0644 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0645\u0648\u062B\u0651\u0642 \u0625\u0643\u0644\u064A\u0646\u064A\u0643\u064A\u064B\u0627\u061F</strong> \u0644\u0623. \u0645\u0633\u0648\u062F\u0627\u062A \u062A\u0639\u0644\u064A\u0645\u064A\u0629.</li>\n<li><strong>\u0639\u0627\u064A\u0632 \u0623\u0628\u064A\u0639 \u0627\u0644\u062A\u0637\u0628\u064A\u0642\u061F</strong> \u0634\u0648\u0641 \u0642\u0633\u0645 13 \u0641\u064A \u0627\u0644\u062C\u0632\u0621 \u0627\u0644\u0623\u0648\u0644 (\u0627\u0644\u062A\u0631\u0627\u062E\u064A\u0635 \u0623\u0648\u0644\u064B\u0627\u060C Stripe \u0645\u0634 \u0645\u062A\u0627\u062D \u0641\u064A \u0645\u0635\u0631\u060C Paymob \u0648Kashier \u0628\u064A\u062A\u0639\u0627\u0645\u0644\u0648\u0627 \u0628\u0627\u0644\u062C\u0646\u064A\u0647).</li>\n</ul>" }, { "id": "B15", "part": "B", "title": "\u062815. \u0645\u0633\u0631\u062F \u0642\u0635\u064A\u0631", "html": "<ul>\n<li><strong>Release:</strong> \u0645\u062C\u0645\u0648\u0639\u0629 \u0645\u0644\u0641\u0627\u062A \u0639\u0644\u0649 GitHub.</li>\n<li><strong>Rollback:</strong> \u0627\u0644\u0631\u062C\u0648\u0639 \u0644\u0646\u0633\u062E\u0629 \u0646\u0634\u0631 \u0633\u0627\u0628\u0642\u0629.</li>\n<li><strong>Preview:</strong> \u0646\u0633\u062E\u0629 \u062A\u062C\u0631\u064A\u0628\u064A\u0629 \u0642\u0628\u0644 \u0627\u0644\u0625\u0646\u062A\u0627\u062C.</li>\n<li><strong>Worker:</strong> \u0643\u0648\u062F \u0628\u064A\u0634\u062A\u063A\u0644 \u0639\u0644\u0649 Cloudflare (\u0632\u064A \u0627\u0644\u0628\u0648\u062A).</li>\n<li><strong>Token:</strong> \u0645\u0641\u062A\u0627\u062D \u0648\u0635\u0648\u0644\u060C \u0633\u0631\u0651\u064A.</li>\n<li><strong>Keystore:</strong> \u0645\u0644\u0641 \u062A\u0648\u0642\u064A\u0639 \u0627\u0644\u062A\u0637\u0628\u064A\u0642.</li>\n</ul>" }, { "id": "C0", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: \u0645\u0642\u062F\u0645\u0629 \u062F\u0644\u064A\u0644 \u0627\u0644\u0623\u0648\u0627\u0645\u0631 (\u0648\u064A\u0646\u062F\u0648\u0632)", "html": '<h1>\u062F\u0644\u064A\u0644 MYE MED \u0627\u0644\u0643\u0627\u0645\u0644: \u0625\u0632\u0627\u064A \u062A\u0634\u062A\u063A\u0644 \u0639\u0644\u0649 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0628\u0646\u0641\u0633\u0643 (\u0648\u064A\u0646\u062F\u0648\u0632\u060C \u062E\u0637\u0648\u0629 \u0628\u062E\u0637\u0648\u0629)</h1>\n<blockquote>\n<p>\u0627\u0644\u062F\u0644\u064A\u0644 \u062F\u0647 \u0645\u0643\u062A\u0648\u0628 \u0644\u0645\u0628\u062A\u062F\u0626. \u0643\u0644 \u0623\u0645\u0631 \u0645\u0646\u0633\u0648\u062E \u062C\u0627\u0647\u0632 \u0644\u0644\u0635\u0642 \u0641\u064A PowerShell. \u0645\u0641\u064A\u0634 \u0623\u064A \u0643\u0644\u0645\u0629 \u0633\u0631 \u0623\u0648 \u062A\u0648\u0643\u0646 \u0647\u0646\u0627\u060C \u0628\u0633 \u0623\u0633\u0645\u0627\u0621 \u0648\u0623\u0645\u0627\u0643\u0646 \u0627\u0644\u062D\u0635\u0648\u0644 \u0639\u0644\u064A\u0647\u0645. \u0623\u064A \u062D\u0627\u062C\u0629 \u0645\u0634 \u0645\u062A\u0623\u0643\u062F \u0645\u0646\u0647\u0627 \u0647\u062A\u0644\u0627\u0642\u064A\u0647\u0627 \u0645\u0643\u062A\u0648\u0628\u0629 \u0635\u0631\u0627\u062D\u0629 "\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628".\n\u062A\u0646\u0628\u064A\u0647 \u0637\u0628\u064A \u062B\u0627\u0628\u062A: \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0645\u0633\u0648\u062F\u0627\u062A \u0645\u0631\u0627\u062C\u0639\u0629 \u0645\u062D\u0627\u0636\u0631\u0627\u062A \u062A\u0639\u0644\u064A\u0645\u064A\u0629\u060C \u0645\u0634 \u0628\u0631\u0648\u062A\u0648\u0643\u0648\u0644\u0627\u062A \u0639\u0644\u0627\u062C\u060C \u0648\u063A\u064A\u0631 \u0645\u0648\u062B\u0651\u0642 \u0625\u0643\u0644\u064A\u0646\u064A\u0643\u064A\u064B\u0627.</p>\n</blockquote>' }, { "id": "C1", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 0. \u0627\u0644\u0635\u0648\u0631\u0629 \u0627\u0644\u0643\u0628\u064A\u0631\u0629 (\u0627\u0642\u0631\u0623\u0647\u0627 \u0627\u0644\u0623\u0648\u0644)", "html": "<p>\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0646 5 \u062D\u062A\u062A:</p>\n<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u062D\u062A\u0629</th>\n<th>\u0641\u064A\u0646</th>\n<th>\u0628\u062A\u062A\u062D\u062F\u0651\u062B \u0625\u0632\u0627\u064A</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639</td>\n<td>Cloudflare Pages\u060C \u0645\u0634\u0631\u0648\u0639 \u0627\u0633\u0645\u0647 mye-med\u060C \u0627\u0644\u0639\u0646\u0648\u0627\u0646 https://mye-med.pages.dev</td>\n<td>\u0646\u0631\u0641\u0639 \u0641\u0648\u0644\u062F\u0631 <code>site/</code> \u0643\u0644\u0647 \u0628\u0623\u0645\u0631 wrangler</td>\n</tr>\n<tr>\n<td>\u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649</td>\n<td>\u0645\u0644\u0641\u0627\u062A zip \u0639\u0644\u0649 GitHub \u0641\u064A release \u0627\u0633\u0645\u0647 content-v1 (\u0648\u0643\u0645\u0627\u0646 \u0646\u0633\u062E\u0629 \u0641\u064A \u0641\u0648\u0644\u062F\u0631 <code>packs/</code> \u062C\u0648\u0651\u0647 \u0627\u0644\u0645\u0648\u0642\u0639)</td>\n<td>\u0646\u0631\u0641\u0639 \u0627\u0644\u0640 zip \u0648 content-index.json</td>\n</tr>\n<tr>\n<td>\u062A\u0637\u0628\u064A\u0642 \u0623\u0646\u062F\u0631\u0648\u064A\u062F</td>\n<td>\u0645\u0644\u0641 APK \u0639\u0644\u0649 release \u0627\u0633\u0645\u0647 v8.8.3 (\u0648\u0628\u0639\u062F\u0647 \u0627\u0644\u0625\u0635\u062F\u0627\u0631\u0627\u062A \u0627\u0644\u062C\u062F\u064A\u062F\u0629)</td>\n<td>\u0646\u0628\u0646\u064A\u0647 \u0648\u0646\u0648\u0642\u0651\u0639\u0647 \u0628\u0645\u0641\u062A\u0627\u062D\u0643 mye-med.jks</td>\n</tr>\n<tr>\n<td>\u062A\u0637\u0628\u064A\u0642 \u0648\u064A\u0646\u062F\u0648\u0632</td>\n<td>exe \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A (Electron \u0631\u0641\u064A\u0639)</td>\n<td>\u063A\u0627\u0644\u0628\u064B\u0627 \u0645\u0634 \u0645\u062D\u062A\u0627\u062C \u0625\u0639\u0627\u062F\u0629 \u0628\u0646\u0627\u0621\u060C \u0644\u0623\u0646\u0647 \u0628\u064A\u062D\u0645\u0651\u0644 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A</td>\n</tr>\n<tr>\n<td>\u0628\u0648\u062A \u062A\u0644\u064A\u062C\u0631\u0627\u0645</td>\n<td>Cloudflare Worker \u0627\u0633\u0645\u0647 medmaster-bot</td>\n<td>\u0646\u0631\u0641\u0639 \u0645\u0644\u0641 bot/worker.js</td>\n</tr>\n</tbody>\n</table>\n<p><strong>\u0623\u0647\u0645 \u0642\u0627\u0639\u062F\u0629:</strong> \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0628\u064A\u062A\u062D\u062F\u0651\u062B\u0648\u0627 \u0644\u0648\u062D\u062F\u0647\u0645 \u0639\u0646\u062F \u0627\u0644\u0646\u0627\u0633\u060C \u0644\u0623\u0646 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 (\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0648\u064A\u0646\u062F\u0648\u0632) \u0628\u064A\u0642\u0631\u0627 \u0627\u0644\u0645\u062D\u062A\u0648\u0649 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A. \u064A\u0639\u0646\u064A \u0645\u0639\u0638\u0645 \u0627\u0644\u0634\u063A\u0644 = \u062A\u0639\u062F\u064A\u0644 + \u0631\u0641\u0639 \u0644\u0644\u0645\u0648\u0642\u0639\u060C \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u0628\u0646\u064A APK \u062C\u062F\u064A\u062F.</p>\n<h3>\u0641\u064A\u0646 \u0643\u0644 \u0645\u0644\u0641 \u0641\u064A \u0627\u0644\u0640 source bundle</h3>\n<ul>\n<li><code>site/index.html</code>: \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0643\u0644\u0647 (\u0645\u0644\u0641 \u0648\u0627\u062D\u062F \u0643\u0628\u064A\u0631). <code>site/data/*.js</code>: \u0628\u064A\u0627\u0646\u0627\u062A \u0628\u062A\u062A\u062D\u0645\u0651\u0644 \u0639\u0646\u062F \u0627\u0644\u0637\u0644\u0628. <code>site/functions/pv.js</code>: \u0628\u0631\u0648\u0643\u0633\u064A \u0627\u0644\u0641\u064A\u062F\u064A\u0648. <code>site/version.json</code>: \u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u062A\u062D\u062F\u064A\u062B. <code>site/packs/</code>: \u062D\u0632\u0645 \u0627\u0644\u0645\u062D\u062A\u0648\u0649.</li>\n<li><code>tools/</code>: \u0633\u0643\u0631\u0628\u062A\u0627\u062A \u0627\u0644\u0645\u062D\u062A\u0648\u0649 (pharm_add.py \u0648\u063A\u064A\u0631\u0647) + DH.js \u0641\u062D\u0635 \u0627\u0644\u0635\u062D\u0629 + gen_publish.sh.</li>\n<li><code>android/</code>: build.py \u0648 prep.py (\u0628\u0646\u0627\u0621 \u0627\u0644\u0640 APK) \u0648 rel.py (\u0631\u0641\u0639 release).</li>\n<li><code>bot/worker.js</code>: \u0643\u0648\u062F \u0627\u0644\u0628\u0648\u062A.</li>\n<li><code>3d/</code>: \u0633\u0643\u0631\u0628\u062A\u0627\u062A \u0627\u0644\u062A\u0634\u0631\u064A\u062D \u062B\u0644\u0627\u062B\u064A \u0627\u0644\u0623\u0628\u0639\u0627\u062F.</li>\n</ul>" }, { "id": "C2", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 1. \u062C\u0647\u0651\u0632 \u0627\u0644\u0644\u0627\u0628\u062A\u0648\u0628 (\u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629)", "html": '<ol>\n<li>\u0646\u0632\u0651\u0644 <strong>Node.js LTS</strong> \u0645\u0646 nodejs.org \u0648\u062B\u0628\u0651\u062A\u0647 (Next, Next).</li>\n<li>\u0646\u0632\u0651\u0644 <strong>Python 3</strong> \u0645\u0646 python.org. \u0639\u0644\u0651\u0645 \u0639\u0644\u0649 "Add Python to PATH" \u0648\u0642\u062A \u0627\u0644\u062A\u062B\u0628\u064A\u062A.</li>\n<li>\u0646\u0632\u0651\u0644 <strong>Git</strong> \u0645\u0646 git-scm.com.</li>\n<li>\u0646\u0632\u0651\u0644 <strong>JDK 17</strong> (\u0645\u062B\u0644\u064B\u0627 Temurin \u0645\u0646 adoptium.net). \u062F\u0647 \u0627\u0644\u0644\u064A \u0641\u064A\u0647 <code>keytool</code>.</li>\n<li>\u0646\u0632\u0651\u0644 <strong>Android command-line tools</strong> \u0623\u0648 \u062B\u0628\u0651\u062A Android Studio\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0645\u0646 SDK Manager \u0646\u0632\u0651\u0644 <strong>Build-Tools</strong> (\u0641\u064A\u0647\u0627 <code>apksigner</code> \u0648 <code>zipalign</code>).</li>\n<li>\u0627\u0641\u062A\u062D PowerShell \u0648\u0627\u062A\u0623\u0643\u062F:</li>\n</ol>\n<pre><code>node -v\npython --version\ngit --version\nkeytool -help\n</code></pre>\n<ol>\n<li>\u062B\u0628\u0651\u062A wrangler (\u0623\u062F\u0627\u0629 Cloudflare):</li>\n</ol>\n<pre><code>npm install -g wrangler\n</code></pre>\n<ol>\n<li>\u0641\u0643 \u0636\u063A\u0637 \u0627\u0644\u0640 source bundle \u0641\u064A \u0641\u0648\u0644\u062F\u0631\u060C \u0645\u062B\u0644\u064B\u0627 <code>C:\\mye-med</code>.</li>\n</ol>' }, { "id": "C3", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 2. \u0627\u0644\u062A\u0648\u0643\u0646\u0627\u062A: \u0625\u0632\u0627\u064A \u062A\u062D\u0637\u0647\u0627 \u0641\u064A PowerShell \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u062A\u0633\u0631\u0651\u0628", "html": "<p>\u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u064A\u062A\u062D\u0637 \u0641\u064A \u0645\u062A\u063A\u064A\u0631 \u0645\u0624\u0642\u062A \u0641\u064A \u0646\u0641\u0633 \u0646\u0627\u0641\u0630\u0629 PowerShell\u060C \u0648\u0645\u0628\u064A\u062A\u0643\u062A\u0628\u0634 \u0641\u064A \u0623\u064A \u0645\u0644\u0641:</p>\n<pre><code>$env:CLOUDFLARE_API_TOKEN = &quot;\u0627\u0644\u0635\u0642_\u0627\u0644\u062A\u0648\u0643\u0646_\u0647\u0646\u0627&quot;\n$env:CLOUDFLARE_ACCOUNT_ID = &quot;bb4e7184eb527fd010fdcb596f4d23ff&quot;\n</code></pre>\n<p>(\u0627\u0644\u0640 account id \u0645\u0634 \u0633\u0631.) \u0628\u0639\u062F \u0645\u0627 \u062A\u0642\u0641\u0644 \u0627\u0644\u0646\u0627\u0641\u0630\u0629 \u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u064A\u062A\u0645\u0633\u062D.</p>" }, { "id": "C4", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 3. \u0639\u062F\u0651\u0644 \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0646\u0634\u0631\u0647 (Cloudflare Pages)", "html": "<h3>3.1 \u062C\u0631\u0651\u0628 \u0645\u062D\u0644\u064A\u064B\u0627</h3>\n<pre><code>cd C:\\mye-med\\site\npython -m http.server 8080\n</code></pre>\n<p>\u0627\u0641\u062A\u062D http://localhost:8080 \u0641\u064A \u0643\u0631\u0648\u0645. \u0627\u0642\u0641\u0644 \u0628\u0640 Ctrl+C.\n\u0645\u0644\u062D\u0648\u0638\u0629: \u0644\u0648 <code>packs/</code> \u0641\u0627\u0636\u064A\u060C \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0647\u064A\u0637\u0644\u0628 \u0627\u0644\u062D\u0632\u0645 \u0645\u0646 \u0627\u0644\u0625\u0646\u062A\u0631\u0646\u062A \u062D\u0633\u0628 \u0625\u0639\u062F\u0627\u062F \u0627\u0644\u062A\u0637\u0628\u064A\u0642. \u0644\u0644\u062A\u062C\u0631\u0628\u0629 \u0627\u0644\u0643\u0627\u0645\u0644\u0629 \u0646\u0632\u0651\u0644 \u0627\u0644\u062D\u0632\u0645 \u0645\u0646 release \u0627\u0633\u0645\u0647 content-v1 \u0648\u062D\u0637\u0647\u0627 \u0641\u064A <code>site/packs/</code>.</p>\n<h3>3.2 \u0627\u0646\u0634\u0631 \u0646\u0633\u062E\u0629 \u062A\u062C\u0631\u064A\u0628\u064A\u0629 (\u0622\u0645\u0646\u0629\u060C \u0645\u0634 \u0628\u062A\u0644\u0645\u0633 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u0642\u064A\u0642\u064A)</h3>\n<pre><code>cd C:\\mye-med\\site\nwrangler pages deploy . --project-name=mye-med --branch=test --commit-dirty=true\n</code></pre>\n<p>\u0647\u064A\u0637\u0628\u0639 \u0644\u064A\u0646\u0643 \u0632\u064A https://test.mye-med.pages.dev. \u062C\u0631\u0651\u0628 \u0639\u0644\u064A\u0647.</p>\n<h3>3.3 \u0627\u0646\u0634\u0631 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u0642\u064A\u0642\u064A</h3>\n<pre><code>cd C:\\mye-med\\site\nwrangler pages deploy . --project-name=mye-med --branch=main --commit-dirty=true\n</code></pre>\n<p><strong>\u0645\u0647\u0645 \u062C\u062F\u064B\u0627:</strong>\n- \u0644\u0627\u0632\u0645 \u062A\u0646\u0634\u0631 \u0641\u0648\u0644\u062F\u0631 <code>site</code> \u0643\u0644\u0647 (\u0627\u0644\u0646\u0642\u0637\u0629 <code>.</code>)\u060C \u0644\u0623\u0646 \u0627\u0644\u0623\u0645\u0631 \u0628\u064A\u0633\u062A\u0628\u062F\u0644 \u0627\u0644\u0645\u0648\u0642\u0639 \u0643\u0644\u0647. \u0644\u0648 \u0646\u0634\u0631\u062A \u062C\u0632\u0621 \u0628\u0633\u060C \u0627\u0644\u0628\u0627\u0642\u064A \u0647\u064A\u062E\u062A\u0641\u064A.\n- \u0644\u0627\u0632\u0645 \u0641\u0648\u0644\u062F\u0631 <code>functions</code> \u064A\u0643\u0648\u0646 \u062C\u0648\u0651\u0647 <code>site</code>\u060C \u0644\u0648 \u0627\u062A\u0634\u0627\u0644 \u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u0623\u0646\u0628\u064A\u0627\u0621 \u0647\u062A\u062A\u0623\u062B\u0631.\n- \u0628\u0639\u062F \u0627\u0644\u0646\u0634\u0631 \u0627\u0633\u062A\u0646\u0649 \u062F\u0642\u064A\u0642\u0629 \u0648\u0627\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0639\u0645\u0644 Ctrl+F5.</p>\n<h3>3.4 \u062A\u0623\u0643\u062F \u0625\u0646 \u0643\u0644 \u062D\u0627\u062C\u0629 \u0633\u0644\u064A\u0645\u0629</h3>\n<pre><code>cd C:\\mye-med\\tools\nnpm install puppeteer-core\nnode DH.js\n</code></pre>\n<p>\u0627\u0644\u0645\u0641\u0631\u0648\u0636 \u064A\u0637\u0644\u0639: cards 559\u060C open fails 0\u060C errs []. (\u0645\u062D\u062A\u0627\u062C \u0643\u0631\u0648\u0645 \u0645\u062A\u062B\u0628\u0651\u062A. \u0644\u0648 \u0627\u0644\u0623\u0645\u0631 \u0627\u0634\u062A\u0643\u0649 \u0645\u0646 \u0645\u0633\u0627\u0631 \u0643\u0631\u0648\u0645\u060C \u0639\u062F\u0651\u0644 <code>executablePath</code> \u0641\u064A \u0623\u0648\u0644 \u0627\u0644\u0645\u0644\u0641.)</p>" }, { "id": "C5", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 4. \u0627\u0631\u062C\u0639 \u0644\u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629 (Rollback) \u0644\u0648 \u0627\u0644\u0646\u0634\u0631 \u0628\u0648\u0651\u0638 \u062D\u0627\u062C\u0629", "html": "<p>\u0623\u0633\u0647\u0644 \u0637\u0631\u064A\u0642\u0629 \u0645\u0646 \u0627\u0644\u0645\u062A\u0635\u0641\u062D\u060C \u0645\u0646 \u063A\u064A\u0631 \u0623\u0648\u0627\u0645\u0631:\n1. \u0627\u062F\u062E\u0644 dash.cloudflare.com \u0628\u062D\u0633\u0627\u0628\u0643.\n2. Workers &amp; Pages\u060C \u062B\u0645 \u0645\u0634\u0631\u0648\u0639 <strong>mye-med</strong>.\n3. \u062A\u0628\u0648\u064A\u0628 <strong>Deployments</strong>. \u0647\u062A\u0644\u0627\u0642\u064A \u0643\u0644 \u0627\u0644\u0646\u0634\u0631\u0627\u062A \u0628\u062A\u0627\u0631\u064A\u062E\u0647\u0627.\n4. \u0627\u062E\u062A\u0627\u0631 \u0622\u062E\u0631 \u0646\u0634\u0631\u0629 \u0643\u0627\u0646\u062A \u0634\u063A\u0627\u0644\u0629\u060C \u0627\u0636\u063A\u0637 \u0627\u0644\u0646\u0642\u0637 \u0627\u0644\u062A\u0644\u0627\u062A\u0629\u060C \u062B\u0645 <strong>Rollback to this deployment</strong> (\u0644\u0648 \u0627\u0644\u062E\u064A\u0627\u0631 \u0645\u0634 \u0638\u0627\u0647\u0631 \u0641\u064A \u0646\u0634\u0631\u0629 \u0645\u0639\u064A\u0646\u0629\u060C \u0627\u0646\u0634\u0631 \u0627\u0644\u0641\u0648\u0644\u062F\u0631 \u0627\u0644\u0642\u062F\u064A\u0645 \u062A\u0627\u0646\u064A \u0628\u0627\u0644\u0623\u0645\u0631 \u0641\u064A 3.3).\n5. \u0627\u0633\u062A\u0646\u0649 \u062F\u0642\u064A\u0642\u0629 \u0648\u0627\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639.</p>\n<p>\u0627\u0644\u0625\u0635\u062F\u0627\u0631\u0627\u062A \u0627\u0644\u0642\u062F\u064A\u0645\u0629 \u0645\u0646 index.html \u0644\u0645\u0627 \u0628\u0646\u0639\u062F\u0644 \u0628\u0646\u062D\u062A\u0641\u0638 \u0628\u0646\u0633\u062E\u0629 \u0627\u0633\u0645\u0647\u0627 <code>index_ROLLBACK_...html</code>. \u0627\u0646\u0633\u062E \u0646\u0633\u062E\u0629 \u0642\u0628\u0644 \u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0643\u0628\u064A\u0631: <code>copy index.html index_BACKUP.html</code>.</p>" }, { "id": "C6", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 5. \u0623\u0636\u0641 \u062D\u0632\u0645\u0629 \u0645\u062D\u062A\u0648\u0649 (\u0623\u0633\u0626\u0644\u0629/\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A/\u0634\u0628\u062A\u0631) \u0648\u0627\u0646\u0634\u0631\u0647\u0627", "html": "<p><strong>\u0641\u0643\u0631\u0629 \u0627\u0644\u062D\u0632\u0645\u0629:</strong> \u0643\u0644 \u062C\u0632\u0621 \u0645\u0627\u062F\u0629 \u0644\u064A\u0647 \u0645\u0644\u0641 zip \u0627\u0633\u0645\u0647 \u0645\u062B\u0644 <code>pharm-ch5-p1.zip</code> (\u0627\u0644\u0645\u0627\u062F\u0629-ch\u0627\u0644\u0641\u0635\u0644-p\u0627\u0644\u062C\u0632\u0621). \u062C\u0648\u0627\u0647 PDFs \u0648\u0641\u0648\u0644\u062F\u0631 Bank \u0641\u064A\u0647 question_bank.json. \u0648\u0641\u064A\u0647 \u0645\u0644\u0641 <code>content-index.json</code> \u0628\u064A\u0642\u0648\u0644 \u0644\u0644\u062A\u0637\u0628\u064A\u0642 \u0625\u064A\u0647 \u0627\u0644\u0645\u0648\u062C\u0648\u062F (\u0639\u062F\u062F \u0627\u0644\u0623\u0633\u0626\u0644\u0629\u060C \u0627\u0644\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A...).</p>\n<h3>5.1 \u0625\u0636\u0627\u0641\u0629 \u0623\u0633\u0626\u0644\u0629 \u062C\u062F\u064A\u062F\u0629 \u0644\u062C\u0632\u0621 \u0645\u0648\u062C\u0648\u062F (additive)</h3>\n<p>\u0627\u0644\u062D\u0632\u0645\u0629 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0628\u062A\u064A\u062C\u064A \u0645\u0644\u0641\u0647\u0627 \u0641\u064A\u0647 Bank/question_bank_add.json \u0648 exam_map_add.json. \u0628\u0627\u0644\u0633\u0643\u0631\u0628\u062A\u0627\u062A:</p>\n<pre><code>cd C:\\mye-med\\tools\npython pharm_add.py pharm 5 1 C:\\path\\to\\extracted_add_folder\n</code></pre>\n<p>(\u0645\u0639\u0646\u0627\u0647\u0627: \u0645\u0627\u062F\u0629 pharm\u060C \u0641\u0635\u0644 5\u060C \u062C\u0632\u0621 1.) \u0627\u0644\u0633\u0643\u0631\u0628\u062A \u0628\u064A\u062F\u0645\u062C \u0627\u0644\u0623\u0633\u0626\u0644\u0629\u060C \u0648\u064A\u0628\u0644\u0651\u063A \u0639\u0646 \u0623\u0633\u0626\u0644\u0629 \u0645\u0643\u0631\u0631\u0629 (\u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u064A\u0645\u0633\u062D\u0647\u0627)\u060C \u0648\u064A\u0637\u0644\u0639 zip \u062C\u062F\u064A\u062F \u0641\u064A <code>/tmp</code> (\u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632 \u0639\u062F\u0651\u0644 \u0627\u0644\u0645\u0633\u0627\u0631\u0627\u062A \u0627\u0644\u0644\u064A \u0641\u0648\u0642 \u0627\u0644\u0633\u0643\u0631\u0628\u062A \u0644\u0623\u0646\u0647\u0627 \u0645\u0643\u062A\u0648\u0628\u0629 \u0644\u0628\u064A\u0626\u062A\u064A). <strong>\u0627\u0644\u0633\u0643\u0631\u0628\u062A\u0627\u062A \u0645\u0643\u062A\u0648\u0628\u0629 \u0644\u0628\u064A\u0626\u062A\u064A (\u0645\u0633\u0627\u0631\u0627\u062A /tmp)\u060C \u0641\u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632 \u0644\u0627\u0632\u0645 \u062A\u0639\u062F\u0651\u0644 \u0627\u0644\u0645\u0633\u0627\u0631\u0627\u062A \u0623\u0648 \u062A\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u0639\u0645\u0644\u0647\u0627.</strong> \u062F\u064A \u0646\u0642\u0637\u0629 \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u0629 \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632.</p>\n<h3>5.2 \u0627\u0644\u0631\u0641\u0639 (\u0627\u0644\u0637\u0631\u064A\u0642\u0629 \u0627\u0644\u0633\u0647\u0644\u0629 \u0628\u0627\u0644\u0645\u062A\u0635\u0641\u062D)</h3>\n<ol>\n<li>\u0627\u062F\u062E\u0644 github.com/mye-svg/mye-med/releases \u0648\u0627\u062E\u062A\u0627\u0631 release <strong>content-v1</strong>\u060C \u062B\u0645 Edit.</li>\n<li><strong>\u0627\u0631\u0641\u0639 \u0627\u0644\u0645\u0644\u0641 \u0627\u0644\u062C\u062F\u064A\u062F \u0627\u0644\u0623\u0648\u0644</strong>. \u0644\u0648 \u0641\u064A\u0647 \u0645\u0644\u0641 \u0628\u0646\u0641\u0633 \u0627\u0644\u0627\u0633\u0645\u060C \u0627\u0631\u0641\u0639\u0647 \u0628\u0627\u0633\u0645 \u0645\u062E\u062A\u0644\u0641 \u0645\u0624\u0642\u062A\u064B\u0627\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0627\u0645\u0633\u062D \u0627\u0644\u0642\u062F\u064A\u0645 \u0648\u063A\u064A\u0651\u0631 \u0627\u0644\u0627\u0633\u0645 (\u0623\u0648 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A). <strong>\u0642\u0627\u0639\u062F\u0629:</strong> \u0645\u062A\u0645\u0633\u062D\u0634 \u0623\u064A \u0645\u0644\u0641 \u0645\u0646 content-v1 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u0643\u0648\u0646 \u0645\u062A\u0623\u0643\u062F\u060C \u0644\u0623\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0628\u064A\u0642\u0631\u0627 \u0645\u0646\u0647.</li>\n<li>\u062D\u062F\u0651\u062B <code>content-index.json</code> \u0628\u0646\u0641\u0633 \u0627\u0644\u0637\u0631\u064A\u0642\u0629 (\u062F\u0647 \u0623\u0647\u0645 \u0645\u0644\u0641: \u0645\u0646 \u063A\u064A\u0631\u0647 \u0627\u0644\u0623\u0632\u0631\u0627\u0631 \u0648\u0627\u0644\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A \u0645\u0634 \u0647\u062A\u0638\u0647\u0631).</li>\n<li>\u0627\u0646\u0633\u062E \u0627\u0644\u0640 zip \u0648 content-index.json \u0641\u064A <code>site\\packs\\</code> \u0648\u0627\u0646\u0634\u0631 \u0627\u0644\u0645\u0648\u0642\u0639 (3.3).</li>\n<li>\u0634\u063A\u0651\u0644 <code>node DH.js</code> \u0644\u0644\u062A\u0623\u0643\u062F.</li>\n</ol>\n<h3>5.3 \u062A\u0623\u0643\u062F \u0625\u0646 \u0627\u0644\u0645\u0644\u0641 \u0627\u0644\u0644\u064A \u0627\u062A\u0631\u0641\u0639 \u0647\u0648 \u0646\u0641\u0633\u0647</h3>\n<pre><code>certutil -hashfile pharm-ch5-p1.zip MD5\n</code></pre>\n<p>\u0642\u0627\u0631\u0646\u0647 \u0628\u0627\u0644\u0645\u062D\u0645\u0651\u0644 \u0645\u0646 https://mye-med.pages.dev/packs/pharm-ch5-p1.zip (\u0646\u0632\u0651\u0644\u0647 \u0648\u0634\u063A\u0651\u0644 \u0646\u0641\u0633 \u0627\u0644\u0623\u0645\u0631).</p>" }, { "id": "C7", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 6. \u0627\u0628\u0646\u064A APK \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0648\u0642\u0651\u0639\u0647 \u0628\u0645\u0641\u062A\u0627\u062D\u0643", "html": "<p><strong>\u0627\u0644\u062D\u0642\u064A\u0642\u0629:</strong> \u0645\u0641\u064A\u0634 \u0645\u0634\u0631\u0648\u0639 Gradle. \u0627\u0644\u0640 APK \u0628\u064A\u062A\u0639\u0645\u0644 \u0628\u0623\u062E\u062F APK \u062C\u0627\u0647\u0632 (\u0627\u0644\u063A\u0644\u0627\u0641)\u060C \u0648\u062A\u063A\u064A\u064A\u0631 \u0635\u0641\u062D\u0629 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0627\u0644\u0644\u064A \u062C\u0648\u0627\u0647\u060C \u0648\u062A\u0648\u0642\u064A\u0639\u0647. \u0627\u0644\u062E\u0637\u0648\u0627\u062A:</p>\n<h3>6.1 \u0627\u062D\u0641\u0638 \u0645\u0641\u062A\u0627\u062D\u0643</h3>\n<p>\u0627\u0644\u0645\u0644\u0641 <code>mye-med.jks</code> \u0648\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0628\u062A\u0627\u0639\u0647 \u0648\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0645\u0633\u062A\u0639\u0627\u0631 (alias = <code>mye</code>). <strong>\u0627\u062D\u062A\u0641\u0638 \u0628\u0646\u0633\u062E\u0629 \u0641\u064A \u0645\u0643\u0627\u0646\u064A\u0646 (\u0641\u0644\u0627\u0634\u0629 + \u0633\u062D\u0627\u0628\u0629).</strong> \u0644\u0648 \u0636\u0627\u0639\u060C \u0623\u064A \u062A\u062D\u062F\u064A\u062B \u0647\u064A\u062D\u062A\u0627\u062C \u062A\u062D\u0630\u0641 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0648\u062A\u0646\u0632\u0651\u0644\u0647 \u0645\u0646 \u0627\u0644\u0623\u0648\u0644.\n\u0628\u0635\u0645\u0629 \u0627\u0644\u0634\u0647\u0627\u062F\u0629 \u0627\u0644\u0645\u062A\u0648\u0642\u0639\u0629 (SHA-256): <code>B3:5E:B2:52:F8:8C:24:8E:18:1A:E1:3F:0D:BD:AF:56:80:8B:4B:CE:D9:E2:3E:F2:6E:63:80:86:73:2B:0D:01</code>\n\u062A\u0623\u0643\u062F \u0645\u0646\u0647\u0627:</p>\n<pre><code>keytool -list -v -keystore mye-med.jks -alias mye\n</code></pre>\n<h3>6.2 \u0627\u0644\u062E\u0637\u0648\u0627\u062A</h3>\n<ol>\n<li><strong>\u0648\u0644\u0651\u062F \u0635\u0641\u062D\u0629 \u0627\u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F:</strong> <code>android\\build.py</code> \u0628\u064A\u0627\u062E\u062F \u0645\u0648\u0642\u0639 \u0643\u0627\u0645\u0644 (\u0627\u0644\u0645\u0633\u0627\u0631 P \u0641\u064A \u0623\u0648\u0644 \u0627\u0644\u0645\u0644\u0641) \u0648\u064A\u0637\u0644\u0651\u0639 <code>index-android8.html</code> \u0641\u064A\u0647\u0627 \u0643\u0644 \u0627\u0644\u062F\u0627\u062A\u0627 \u0645\u0636\u0645\u0651\u0646\u0629. \u0639\u062F\u0651\u0644 \u0623\u0648\u0644 \u0633\u0637\u0631\u064A\u0646 (<code>P=</code> \u0645\u0643\u0627\u0646 \u0641\u0648\u0644\u062F\u0631 site\u060C <code>O=</code> \u0641\u0648\u0644\u062F\u0631 \u0627\u0644\u0625\u062E\u0631\u0627\u062C) \u062B\u0645:</li>\n</ol>\n<pre><code>cd C:\\mye-med\\android\npython build.py\n</code></pre>\n<ol>\n<li><strong>\u062D\u0637 \u0627\u0644\u0635\u0641\u062D\u0629 \u0641\u064A \u0627\u0644\u063A\u0644\u0627\u0641 \u0648\u063A\u064A\u0651\u0631 \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631:</strong> <code>prep.py</code> \u0628\u064A\u0627\u062E\u062F \u0627\u0644\u0640 APK \u0627\u0644\u063A\u0644\u0627\u0641 (\u0627\u0644\u0645\u062A\u063A\u064A\u0631 src) \u0648\u064A\u062D\u0637 \u0627\u0644\u0635\u0641\u062D\u0629 \u0648\u0635\u0648\u0631 dis/rad/ospe \u0648\u064A\u063A\u064A\u0651\u0631 versionCode \u0648 versionName. \u0639\u062F\u0651\u0644 \u0641\u064A \u0627\u0644\u0645\u0644\u0641: \u0645\u0633\u0627\u0631 src (\u0627\u0644\u063A\u0644\u0627\u0641\u060C \u0647\u062A\u0644\u0627\u0642\u064A\u0647 \u0641\u064A release \u0645\u0634\u0631\u0648\u0639 \u0627\u0644\u0645\u0635\u062F\u0631)\u060C \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631 \u0627\u0644\u062C\u062F\u064A\u062F (versionCode \u0644\u0627\u0632\u0645 \u064A\u0643\u0628\u0631 \u0641\u064A \u0643\u0644 \u0625\u0635\u062F\u0627\u0631\u060C \u0648\u0627\u0644\u0640 versionName \u0646\u0635 \u0632\u064A 8.9.0)\u060C \u062B\u0645:</li>\n</ol>\n<pre><code>python prep.py\n</code></pre>\n<p>\u0647\u064A\u0637\u0644\u0639 <code>app-unsigned.apk</code>.\n3. <strong>\u0645\u062D\u0627\u0630\u0627\u0629 \u0648\u062A\u0648\u0642\u064A\u0639</strong> (\u0645\u0646 \u0641\u0648\u0644\u062F\u0631 build-tools\u060C \u0645\u062B\u0644\u064B\u0627 <code>C:\\Android\\build-tools\\34.0.0</code>):</p>\n<pre><code>zipalign -p 4 app-unsigned.apk app-al.apk\napksigner sign --ks C:\\keys\\mye-med.jks --ks-key-alias mye --out mye-med-android-8.9.0.apk app-al.apk\napksigner verify --print-certs mye-med-android-8.9.0.apk\n</code></pre>\n<p>\u0647\u064A\u0633\u0623\u0644\u0643 \u0639\u0646 \u0628\u0627\u0633\u0648\u0631\u062F \u0627\u0644\u0640 keystore. \u062A\u0623\u0643\u062F \u0625\u0646 SHA-256 \u0641\u064A \u0627\u0644\u0646\u062A\u064A\u062C\u0629 \u0647\u0648 \u0627\u0644\u0644\u064A \u0641\u064A 6.1.\n4. <strong>\u062C\u0631\u0651\u0628\u0647 \u0639\u0644\u0649 \u0645\u0648\u0628\u0627\u064A\u0644</strong> \u0642\u0628\u0644 \u0645\u0627 \u062A\u0646\u0634\u0631\u0647 (\u062D\u0645\u0651\u0644\u0647 \u0648\u0627\u062A\u0623\u0643\u062F \u0625\u0646\u0647 \u0628\u064A\u0641\u062A\u062D \u0648\u0627\u0644\u062A\u0642\u062F\u0645 \u0634\u063A\u0627\u0644).\n5. <strong>\u0627\u0646\u0634\u0631\u0647:</strong> \u0639\u0644\u0649 GitHub\u060C Releases\u060C Draft a new release\u060C tag \u062C\u062F\u064A\u062F (\u0645\u062B\u0644\u064B\u0627 v8.9.0)\u060C \u0627\u0631\u0641\u0639 \u0627\u0644\u0640 APK \u0628\u0627\u0633\u0645 <strong>\u0641\u064A\u0647 \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631</strong> <code>mye-med-android-8.9.0.apk</code>\u060C \u0648\u062E\u0644\u0651\u064A\u0647 Latest. (\u0627\u0644\u0627\u0633\u0645 \u0628\u062F\u0648\u0646 \u0631\u0642\u0645 \u0628\u064A\u0639\u0645\u0644 \u0645\u0634\u0627\u0643\u0644 \u0645\u0639 \u0627\u0644\u0643\u0627\u0634.)\n6. \u062D\u062F\u0651\u062B <code>site\\version.json</code> (\u0642\u0633\u0645 8) \u0648\u0627\u0646\u0634\u0631 \u0627\u0644\u0645\u0648\u0642\u0639.</p>\n<p>\u0645\u0644\u0627\u062D\u0638\u0629 \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u0629: \u0623\u0646\u0627 \u0644\u0645 \u0623\u062C\u0631\u0651\u0628 \u062E\u0637\u0648\u0627\u062A prep.py \u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632. \u0627\u0637\u0644\u0628 \u0645\u0646\u064A \u0623\u0628\u0646\u064A \u0644\u0643 \u0627\u0644\u0640 APK \u0644\u0648 \u0639\u0627\u064A\u0632 \u0645\u0636\u0645\u0648\u0646.</p>\n<h3>\u0627\u0644\u0627\u0646\u062A\u0642\u0627\u0644 \u0644\u0645\u0641\u062A\u0627\u062D\u0643 \u0627\u0644\u062C\u062F\u064A\u062F (\u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629)</h3>\n<p>\u0627\u0644\u0640 APK \u0627\u0644\u0645\u0648\u0642\u0651\u0639 \u0628\u0645\u0641\u062A\u0627\u062D \u062C\u062F\u064A\u062F <strong>\u0645\u0634 \u0647\u064A\u062A\u062B\u0628\u0651\u062A \u0641\u0648\u0642</strong> \u0627\u0644\u0625\u0635\u062F\u0627\u0631 \u0627\u0644\u0642\u062F\u064A\u0645. \u0644\u0627\u0632\u0645 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u064A\u0639\u0645\u0644 \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629\u060C \u064A\u0645\u0633\u062D \u0627\u0644\u062A\u0637\u0628\u064A\u0642\u060C \u0648\u064A\u062B\u0628\u0651\u062A \u0627\u0644\u062C\u062F\u064A\u062F. \u0628\u0639\u062F\u0647\u0627 \u0627\u0644\u062A\u062D\u062F\u064A\u062B\u0627\u062A \u0628\u062A\u0646\u0632\u0644 \u0639\u0627\u062F\u064A \u0628\u0646\u0641\u0633 \u0627\u0644\u0645\u0641\u062A\u0627\u062D. \u0648\u0641\u064A\u0647 \u0645\u0644\u0627\u062D\u0638\u0629 \u0628\u062A\u0638\u0647\u0631 \u0644\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 (\u0648\u0642\u062A \u0627\u0644\u0646\u0634\u0631 \u0646\u0636\u0628\u0637 version.json \u0628\u062D\u0642\u0644 resign).</p>" }, { "id": "C8", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 7. \u062A\u0637\u0628\u064A\u0642 \u0648\u064A\u0646\u062F\u0648\u0632", "html": "<p>\u0627\u0644\u0640 exe (mye-med-windows-setup.exe \u0639\u0644\u0649 release v8.8.3) \u0628\u064A\u0641\u062A\u062D https://mye-med.pages.dev \u0645\u0628\u0627\u0634\u0631\u0629\u060C \u0641\u0623\u064A \u062A\u062D\u062F\u064A\u062B \u0644\u0644\u0645\u0648\u0642\u0639 \u0628\u064A\u0648\u0635\u0644\u0647 \u0644\u0648\u062D\u062F\u0647. <strong>\u0645\u0634 \u0645\u062D\u062A\u0627\u062C \u062A\u0628\u0646\u064A exe \u062C\u062F\u064A\u062F</strong> \u0625\u0644\u0627 \u0644\u0648 \u063A\u064A\u0651\u0631\u062A \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0623\u0648 \u0627\u0644\u0627\u0633\u0645 \u0623\u0648 \u0633\u0644\u0648\u0643 \u0627\u0644\u0646\u0627\u0641\u0630\u0629. \u0627\u0644\u0643\u0648\u062F \u0627\u0644\u0648\u062D\u064A\u062F \u062C\u0648\u0627\u0647 \u0647\u0648 main.js (2.5 KB) \u0628\u062A\u0627\u0639 Electron. \u0625\u0639\u0627\u062F\u0629 \u0627\u0644\u0628\u0646\u0627\u0621 (\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u0629 \u0647\u0646\u0627 \u0644\u0623\u0646 \u0628\u064A\u0626\u0629 \u0627\u0644\u062A\u062C\u0645\u064A\u0639 \u0627\u0644\u0623\u0635\u0644\u064A\u0629 \u0645\u0634 \u0641\u064A \u0627\u0644\u0640 bundle): \u062B\u0628\u0651\u062A electron-builder\u060C \u062D\u0637 main.js \u0648\u0645\u0644\u0641 offline.html \u0648\u0623\u064A\u0642\u0648\u0646\u0629 \u0641\u064A \u0645\u0634\u0631\u0648\u0639 Electron\u060C \u0648\u0634\u063A\u0651\u0644 <code>npx electron-builder --win</code>. \u0644\u0648 \u0627\u062D\u062A\u062C\u062A \u062F\u0647 \u0627\u0637\u0644\u0628 \u0645\u0646\u064A.\n(\u0634\u063A\u0644 \u0623\u0630\u0627\u0646 \u0648\u064A\u0646\u062F\u0648\u0632 \u0645\u062A\u0648\u0642\u0641 \u0628\u0642\u0631\u0627\u0631 \u0633\u0627\u0628\u0642: \u0645\u062A\u063A\u064A\u0651\u0631\u0634 \u0641\u064A\u0647 \u062D\u0627\u062C\u0629.)</p>" }, { "id": "C9", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 8. \u062A\u062D\u062F\u064A\u062B version.json \u0648\u0627\u0644\u062A\u062D\u062F\u064A\u062B \u062F\u0627\u062E\u0644 \u0627\u0644\u062A\u0637\u0628\u064A\u0642", "html": '<p>\u0627\u0644\u0645\u0644\u0641 <code>site\\version.json</code> \u0634\u0643\u0644\u0647:</p>\n<pre><code>{&quot;version&quot;: &quot;8.8.3&quot;, &quot;apk&quot;: &quot;\u0631\u0627\u0628\u0637_APK&quot;, &quot;exe&quot;: &quot;\u0631\u0627\u0628\u0637_exe&quot;}\n</code></pre>\n<ul>\n<li>\u0644\u0645\u0627 \u062A\u0646\u0634\u0631 APK \u062C\u062F\u064A\u062F: \u063A\u064A\u0651\u0631 <code>version</code> \u0644\u0644\u0631\u0642\u0645 \u0627\u0644\u062C\u062F\u064A\u062F\u060C \u0648 <code>apk</code> \u0644\u0644\u0631\u0627\u0628\u0637 \u0627\u0644\u0643\u0627\u0645\u0644 \u0628\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0644\u064A \u0641\u064A\u0647 \u0631\u0642\u0645 \u0627\u0644\u0625\u0635\u062F\u0627\u0631\u060C \u0648\u0627\u0646\u0634\u0631 \u0627\u0644\u0645\u0648\u0642\u0639.</li>\n<li>\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0628\u064A\u0642\u0627\u0631\u0646 \u0631\u0642\u0645\u0647 \u0628\u0627\u0644\u0631\u0642\u0645 \u062F\u0647\u060C \u0648\u0644\u0648 \u0623\u062D\u062F\u062B \u0628\u064A\u0638\u0647\u0631 \u0625\u0634\u0639\u0627\u0631 \u0648\u0634\u0631\u064A\u0637 \u062A\u062D\u062F\u064A\u062B \u0648\u0632\u0631 "Check for updates".</li>\n<li>\u0631\u0627\u0628\u0637 exe \u0628\u064A\u0634\u0627\u0648\u0631 \u0639\u0644\u0649 <code>releases/latest/download/mye-med-windows-setup.exe</code>\u060C \u064A\u0639\u0646\u064A \u0644\u0627\u0632\u0645 \u0622\u062E\u0631 release (\u063A\u064A\u0631 Pre-release) \u064A\u0643\u0648\u0646 \u0641\u064A\u0647 \u0627\u0644\u0645\u0644\u0641 \u062F\u0647\u060C \u0648\u0625\u0644\u0627 \u0647\u064A\u0631\u062C\u0639 404.</li>\n<li><strong>\u0627\u062E\u062A\u0628\u0631 \u0628\u0639\u062F \u0627\u0644\u0646\u0634\u0631:</strong> \u0627\u0641\u062A\u062D \u0627\u0644\u0631\u0648\u0627\u0628\u0637 \u0641\u064A \u0627\u0644\u0645\u062A\u0635\u0641\u062D \u0644\u0627\u0632\u0645 \u062A\u0646\u0632\u0651\u0644 (200).</li>\n</ul>' }, { "id": "C10", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 9. \u0628\u0648\u062A \u062A\u0644\u064A\u062C\u0631\u0627\u0645 (medmaster-bot)", "html": "<ul>\n<li>\u0627\u0644\u0643\u0648\u062F \u0641\u064A <code>bot\\worker.js</code> (\u0645\u0644\u0641 \u0645\u062C\u0645\u0651\u0639 \u0643\u0628\u064A\u0631\u060C \u062D\u0648\u0627\u0644\u064A 9 MB).</li>\n<li><strong>\u062A\u062D\u0630\u064A\u0631:</strong> \u0627\u0644\u0628\u0648\u062A \u0644\u064A\u0647 \u0625\u0639\u062F\u0627\u062F\u0627\u062A \u0641\u064A \u0644\u0648\u062D\u0629 Cloudflare (\u0645\u062A\u063A\u064A\u0631\u0627\u062A \u0648\u0623\u0633\u0631\u0627\u0631 \u0648\u0645\u062E\u0627\u0632\u0646 \u0628\u064A\u0627\u0646\u0627\u062A). \u0644\u0648 \u0631\u0641\u0639\u062A \u0627\u0644\u0643\u0648\u062F \u063A\u0644\u0637 \u0645\u0645\u0643\u0646 \u0627\u0644\u0625\u0639\u062F\u0627\u062F\u0627\u062A \u062F\u064A \u062A\u062A\u0634\u0627\u0644. \u0627\u0644\u0623\u0645\u0627\u0646: \u0645\u0627 \u062A\u0631\u0641\u0639\u0634 \u0627\u0644\u0628\u0648\u062A \u0628\u0646\u0641\u0633\u0643 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u0641\u062A\u062D \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u062D\u0627\u0644\u064A\u0629 \u0648\u062A\u062D\u0641\u0638 \u0623\u0633\u0645\u0627\u0621 \u0627\u0644\u0625\u0639\u062F\u0627\u062F\u0627\u062A (Workers\u060C medmaster-bot\u060C Settings\u060C Variables and Secrets\u060C Bindings). \u0627\u0644\u0623\u0641\u0636\u0644 \u062A\u0637\u0644\u0628 \u0645\u0646\u064A.</li>\n<li>\u0644\u0648 \u0644\u0627\u0632\u0645: dash.cloudflare.com\u060C Workers &amp; Pages\u060C medmaster-bot\u060C <strong>Edit code</strong>\u060C \u0623\u0644\u0635\u0642 \u0627\u0644\u0645\u062D\u062A\u0648\u0649\u060C <strong>Deploy</strong>. \u0645\u0645\u0643\u0646 \u0627\u0644\u0645\u0644\u0641 \u0627\u0644\u0643\u0628\u064A\u0631 \u064A\u062A\u0639\u0628\u0651 \u0627\u0644\u0645\u062D\u0631\u0631\u060C \u0648\u0641\u064A \u0627\u0644\u062D\u0627\u0644\u0629 \u062F\u064A \u0627\u0633\u062A\u062E\u062F\u0645 \u0623\u062F\u0627\u0629 \u0645\u062E\u062A\u0644\u0641\u0629 \u0648\u0645\u0634 \u0645\u062C\u0631\u0651\u0628\u0629\u060C \u0641\u0627\u0637\u0644\u0628 \u0645\u0646\u064A.</li>\n<li>\u0644\u0648 \u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u062A\u0627\u0639 \u0627\u0644\u0628\u0648\u062A \u0627\u062A\u0633\u0631\u0651\u0628: \u062A\u0644\u064A\u062C\u0631\u0627\u0645\u060C @BotFather\u060C /mybots\u060C \u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u0628\u0648\u062A\u060C API Token\u060C <strong>Revoke current token</strong>\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u062D\u062F\u0651\u062B \u0627\u0644\u0633\u0631 \u0641\u064A \u0625\u0639\u062F\u0627\u062F\u0627\u062A \u0627\u0644\u0640 Worker.</li>\n</ul>" }, { "id": "C11", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 10. \u062C\u062F\u0651\u062F \u0627\u0644\u062A\u0648\u0643\u0646\u0627\u062A", "html": "<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u062D\u0627\u062C\u0629</th>\n<th>\u0625\u0632\u0627\u064A \u062A\u062C\u062F\u0651\u062F\u0647\u0627</th>\n<th>\u0645\u0644\u062D\u0648\u0638\u0629</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>\u062A\u0648\u0643\u0646 GitHub (mye-med-release-uploader)</td>\n<td>github.com\u060C Settings\u060C Developer settings\u060C Personal access tokens\u060C \u0627\u0639\u0645\u0644 \u062A\u0648\u0643\u0646 \u062C\u062F\u064A\u062F \u0628\u0635\u0644\u0627\u062D\u064A\u0629 Contents: Read and write \u0639\u0644\u0649 \u0627\u0644\u0645\u0633\u062A\u0648\u062F\u0639\u0627\u062A \u0627\u0644\u0645\u0637\u0644\u0648\u0628\u0629</td>\n<td>\u064A\u0646\u062A\u0647\u064A <strong>2026-12-25</strong>\u060C \u062C\u062F\u0651\u062F\u0647 \u0642\u0628\u0644\u0647\u0627</td>\n</tr>\n<tr>\n<td>\u062A\u0648\u0643\u0646 Cloudflare</td>\n<td>dash.cloudflare.com\u060C My Profile\u060C API Tokens\u060C Create \u0623\u0648 Roll</td>\n<td>\u0635\u0644\u0627\u062D\u064A\u0627\u062A: Pages Edit \u0648 Workers Edit (\u0648D1 \u0644\u0648 \u0645\u062D\u062A\u0627\u062C)</td>\n</tr>\n<tr>\n<td>\u062A\u0648\u0643\u0646 \u0627\u0644\u0628\u0648\u062A</td>\n<td>BotFather \u0643\u0645\u0627 \u0641\u064A \u0642\u0633\u0645 9</td>\n<td></td>\n</tr>\n<tr>\n<td>\u0645\u0641\u062A\u0627\u062D Brevo</td>\n<td>app.brevo.com\u060C SMTP and API\u060C API keys</td>\n<td></td>\n</tr>\n</tbody>\n</table>\n<p>\u0644\u0648 \u0639\u0627\u064A\u0632\u0646\u064A \u0623\u0646\u0627 \u0623\u0633\u062A\u0644\u0645 \u0627\u0644\u062A\u0648\u0643\u0646 \u0627\u0644\u062C\u062F\u064A\u062F: \u0642\u0648\u0644\u064A\u060C \u0648\u0623\u0646\u0627 \u0623\u0628\u0639\u062A\u0644\u0643 \u0644\u064A\u0646\u0643 \u062E\u0632\u0646\u0629\u060C \u0645\u062A\u0628\u0639\u062A\u0648\u0634 \u0641\u064A \u0627\u0644\u0634\u0627\u062A.</p>" }, { "id": "C12", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 11. \u0627\u0633\u062A\u0643\u0634\u0627\u0641 \u0627\u0644\u0623\u062E\u0637\u0627\u0621", "html": '<table>\n<thead>\n<tr>\n<th>\u0627\u0644\u0639\u0631\u0636</th>\n<th>\u0627\u0644\u0633\u0628\u0628 \u0648\u0627\u0644\u062D\u0644</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td><code>wrangler</code> \u0645\u0634 \u0645\u0639\u0631\u0648\u0641</td>\n<td>\u0642\u0641\u0644 \u0648\u0627\u0641\u062A\u062D PowerShell \u0628\u0639\u062F \u0627\u0644\u062A\u062B\u0628\u064A\u062A\u060C \u0623\u0648 <code>npm install -g wrangler</code> \u062A\u0627\u0646\u064A</td>\n</tr>\n<tr>\n<td>Authentication error \u0623\u0648 Invalid API Token</td>\n<td>\u0627\u0644\u062A\u0648\u0643\u0646 \u0645\u0646\u062A\u0647\u064A \u0623\u0648 \u0646\u0627\u0642\u0635 \u0635\u0644\u0627\u062D\u064A\u0629. \u0627\u0639\u0645\u0644 \u062A\u0648\u0643\u0646 \u062C\u062F\u064A\u062F \u0648\u062D\u0637\u0647 \u0641\u064A <code>$env:CLOUDFLARE_API_TOKEN</code></td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639 \u0646\u0632\u0644 \u0628\u0633 \u0641\u064A\u062F\u064A\u0648\u0647\u0627\u062A \u0627\u0644\u0623\u0646\u0628\u064A\u0627\u0621 \u0645\u0634 \u0634\u063A\u0627\u0644\u0629</td>\n<td>\u0641\u0648\u0644\u062F\u0631 functions \u0645\u0627 \u0627\u062A\u0631\u0641\u0639\u0634. \u0627\u0646\u0634\u0631 \u0645\u0646 \u062C\u0648\u0651\u0647 site \u0643\u0644\u0647</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0645\u0648\u0642\u0639 \u0628\u0642\u0649 \u0641\u0627\u0636\u064A \u0623\u0648 \u0646\u0627\u0642\u0635</td>\n<td>\u0646\u0634\u0631\u062A \u0641\u0648\u0644\u062F\u0631 \u063A\u0644\u0637. \u0627\u0646\u0634\u0631 <code>site</code> \u0643\u0644\u0647 \u0623\u0648 \u0627\u0639\u0645\u0644 Rollback (\u0642\u0633\u0645 4)</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0623\u0632\u0631\u0627\u0631 \u0623\u0648 \u0627\u0644\u0627\u0645\u062A\u062D\u0627\u0646\u0627\u062A \u0645\u0634 \u0638\u0627\u0647\u0631\u0629 \u0628\u0639\u062F \u0625\u0636\u0627\u0641\u0629 \u062D\u0632\u0645\u0629</td>\n<td>content-index.json \u0627\u0644\u0642\u062F\u064A\u0645. \u0627\u0631\u0641\u0639 \u0627\u0644\u062C\u062F\u064A\u062F (\u0646\u0641\u0633 \u0627\u0644\u0627\u0633\u0645) \u0648\u0627\u0646\u0634\u0631 \u0648\u062C\u0631\u0651\u0628 \u0628\u0640 <code>?z=1</code> \u0641\u064A \u0622\u062E\u0631 \u0627\u0644\u0631\u0627\u0628\u0637</td>\n</tr>\n<tr>\n<td>\u062D\u0632\u0645\u0629 \u062C\u062F\u064A\u062F\u0629 \u0645\u0634 \u0628\u062A\u062A\u062D\u0645\u0651\u0644</td>\n<td>\u062A\u0623\u0643\u062F \u0625\u0646 \u0627\u0633\u0645\u0647\u0627 <code>\u0645\u0627\u062F\u0629-chX-pY.zip</code> \u0648\u0625\u0646\u0647\u0627 \u0627\u062A\u0631\u0641\u0639\u062A \u0644\u0640 release content-v1</td>\n</tr>\n<tr>\n<td>\u0645\u0627 \u0627\u062A\u0623\u0643\u062F\u0634 \u0645\u0646 \u0627\u062A\u0633\u0627\u0642 \u0645\u0644\u0641 \u0645\u0631\u0641\u0648\u0639</td>\n<td>\u0642\u0627\u0631\u0646 MD5 \u0628\u0627\u0644\u0623\u0645\u0631 \u0641\u064A 5.3</td>\n</tr>\n<tr>\n<td>APK \u0645\u0634 \u0628\u064A\u062A\u062B\u0628\u0651\u062A: "App not installed"</td>\n<td>\u063A\u0627\u0644\u0628\u064B\u0627 \u0645\u0641\u062A\u0627\u062D \u0627\u0644\u062A\u0648\u0642\u064A\u0639 \u0645\u062E\u062A\u0644\u0641 \u0639\u0646 \u0627\u0644\u0645\u062B\u0628\u0651\u062A\u060C \u0623\u0648 versionCode \u0623\u0642\u0644. \u0627\u0645\u0633\u062D \u0627\u0644\u0642\u062F\u064A\u0645 \u0628\u0639\u062F \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629</td>\n</tr>\n<tr>\n<td><code>apksigner</code> \u0645\u0634 \u0645\u0639\u0631\u0648\u0641</td>\n<td>\u0627\u0633\u062A\u062E\u062F\u0645 \u0627\u0644\u0645\u0633\u0627\u0631 \u0627\u0644\u0643\u0627\u0645\u0644 \u0644\u0641\u0648\u0644\u062F\u0631 build-tools\u060C \u0623\u0648 \u0623\u0636\u0641\u0647 \u0644\u0640 PATH</td>\n</tr>\n<tr>\n<td><code>zipalign</code> \u0641\u0634\u0644 \u0628\u0633\u0628\u0628 \u0627\u0644\u0645\u0644\u0641</td>\n<td>\u062A\u0623\u0643\u062F \u0625\u0646\u0643 \u0628\u062A\u0633\u062A\u062E\u062F\u0645 <code>-p 4</code> \u0648\u0625\u0646 \u0627\u0644\u0645\u0644\u0641 \u0647\u0648 app-unsigned.apk</td>\n</tr>\n<tr>\n<td>GitHub \u0628\u064A\u0631\u062C\u0651\u0639 404 \u0644\u0631\u0627\u0628\u0637 \u0627\u0644\u062A\u062D\u0645\u064A\u0644</td>\n<td>\u0627\u0644\u0627\u0633\u0645 \u063A\u0644\u0637 \u0623\u0648 \u0627\u0644\u0640 release \u0645\u0634 Latest (\u0644\u0644\u0640 exe)</td>\n</tr>\n<tr>\n<td>403 \u0645\u0646 GitHub \u0648\u0623\u0646\u0627 \u0628\u0631\u0641\u0639</td>\n<td>\u0627\u0644\u062A\u0648\u0643\u0646 \u0645\u0646\u062A\u0647\u064A \u0623\u0648 \u0628\u062F\u0648\u0646 \u0635\u0644\u0627\u062D\u064A\u0629 Contents write</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0628\u0627\u0644\u062A\u062D\u062F\u064A\u062B \u0645\u0634 \u0628\u064A\u0638\u0647\u0631</td>\n<td>\u062A\u0623\u0643\u062F \u0625\u0646 version.json \u0627\u0644\u0645\u0646\u0634\u0648\u0631 \u0641\u064A\u0647 \u0631\u0642\u0645 \u0623\u0643\u0628\u0631 \u0645\u0646 \u0627\u0644\u0644\u064A \u0641\u064A \u0627\u0644\u062A\u0637\u0628\u064A\u0642</td>\n</tr>\n<tr>\n<td>\u0627\u0644\u0643\u0627\u0634 \u0627\u0644\u0642\u062F\u064A\u0645 \u0638\u0627\u0647\u0631</td>\n<td>Ctrl+F5 \u0623\u0648 \u0627\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0641\u064A \u0646\u0627\u0641\u0630\u0629 \u062E\u0627\u0635\u0629</td>\n</tr>\n</tbody>\n</table>' }, { "id": "C13", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 12. \u0642\u0648\u0627\u0639\u062F \u0627\u0644\u0645\u0634\u0631\u0648\u0639 (\u0645\u062A\u0646\u0633\u0627\u0647\u0627\u0634)", "html": "<ul>\n<li>\u0645\u0635\u0627\u062F\u0631 \u0631\u0633\u0645\u064A\u0629 \u0623\u0648 \u0645\u0631\u062E\u0651\u0635\u0629 \u0623\u0648 \u0645\u0641\u062A\u0648\u062D\u0629 \u0628\u0633. \u0644\u0627 \u0646\u0635 \u0642\u0631\u0622\u0646 \u0623\u0648 \u062D\u062F\u064A\u062B \u0623\u0648 \u0642\u0631\u0627\u0621\u0627\u062A \u0645\u0643\u062A\u0648\u0628 \u0628\u0646\u0645\u0648\u0630\u062C \u0630\u0643\u0627\u0621 \u0627\u0635\u0637\u0646\u0627\u0639\u064A. \u0644\u0627 \u062A\u0644\u0645\u0633 \u0627\u0644\u062A\u062C\u0648\u064A\u062F.</li>\n<li>\u0644\u0627 \u0634\u0631\u0627\u0621 \u0623\u064A \u062D\u0627\u062C\u0629. Cloudflare \u0627\u0644\u062E\u0637\u0629 \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629 \u0628\u0633.</li>\n<li>\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u063A\u064A\u0631 \u062A\u062C\u0627\u0631\u064A. \u0627\u0644\u0627\u0633\u062A\u062B\u0646\u0627\u0621\u0627\u062A \u0627\u0644\u0645\u0639\u062A\u0645\u062F\u0629: \u0643\u062A\u0628 UCT \u0648 Primary Surgery\u060C \u0648\u0623\u0630\u0646 \u062F\u0627\u062E\u0644\u064A\u0629 \u0648\u0643\u0644\u0649 Z-Anatomy.</li>\n<li>\u0645\u0627 \u062A\u0645\u0633\u062D\u0634 \u0623\u064A \u0645\u0644\u0641 \u0645\u0646 release \u0627\u0633\u0645\u0647 content-v1 \u0645\u0646 \u063A\u064A\u0631 \u062A\u0623\u0643\u062F.</li>\n<li>\u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0641\u064A \u0634\u0643\u0644 \u0627\u0644\u0645\u0648\u0642\u0639: \u062C\u0631\u0651\u0628\u0647 \u0639\u0644\u0649 \u0646\u0633\u062E\u0629 \u062A\u062C\u0631\u064A\u0628\u064A\u0629 (branch \u063A\u064A\u0631 main) \u0627\u0644\u0623\u0648\u0644.</li>\n<li>\u0628\u0639\u062F \u0643\u0644 \u0646\u0634\u0631: <code>node DH.js</code> \u0644\u0627\u0632\u0645 \u064A\u0637\u0644\u0639 559 / 0 / 0.</li>\n</ul>" }, { "id": "C14", "part": "C", "title": "\u0627\u0644\u0645\u0644\u062D\u0642: 13. \u0644\u0648 \u0627\u062A\u0644\u062E\u0628\u0637\u062A", "html": "<p>\u0627\u0628\u0639\u062A\u0644\u064A (\u0623\u0646\u0627) \u0627\u0644\u062E\u0637\u0648\u0629 \u0627\u0644\u0644\u064A \u0648\u0627\u0642\u0641 \u0639\u0646\u062F\u0647\u0627 \u0648\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u062E\u0637\u0623 \u0643\u0627\u0645\u0644\u0629\u060C \u0645\u0646 \u063A\u064A\u0631 \u0623\u064A \u062A\u0648\u0643\u0646. \u0623\u0646\u0627 \u0623\u0635\u0644\u0651\u062D\u0647\u0627.</p>" }];

// ../lib/guide_d.js
var guide_d_default = [{ "id": "D0", "part": "D", "title": "\u062F\u0644\u064A\u0644 \u0627\u0644\u062A\u062D\u062F\u064A\u062B \u0648\u0627\u0644\u062A\u0637\u0648\u064A\u0631: \u0645\u0642\u062F\u0645\u0629 (\u0627\u0642\u0631\u0623\u0647\u0627 \u0627\u0644\u0623\u0648\u0644)", "html": "<blockquote><p>\u0627\u0644\u062C\u0632\u0621 \u062F\u0647 \u0628\u064A\u0634\u0631\u062D \u062E\u0637\u0648\u0629 \u0628\u062E\u0637\u0648\u0629 \u0625\u0632\u0627\u064A \u062A\u062D\u062F\u0651\u062B \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0648\u062A\u063A\u064A\u0651\u0631 \u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062E\u0629 \u0648\u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0648\u062A\u0636\u064A\u0641 \u0645\u064A\u0632\u0629 \u0648\u062A\u0646\u0634\u0631 \u0648\u062A\u0631\u062C\u0639 \u0644\u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629\u060C \u0628\u0627\u0644\u0623\u062F\u0648\u0627\u062A \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629 \u0627\u0644\u0644\u064A \u0634\u063A\u0627\u0644\u0629 \u0641\u0639\u0644\u064B\u0627 \u0641\u064A \u0627\u0644\u0645\u0634\u0631\u0648\u0639. \u0645\u0643\u062A\u0648\u0628 \u0639\u0644\u0649 \u0627\u0644\u0648\u0636\u0639 \u0627\u0644\u062D\u0642\u064A\u0642\u064A \u064A\u0648\u0645 30 \u0646\u0648\u0641\u0645\u0628\u0631 2026. \u0623\u064A \u062E\u0637\u0648\u0629 \u0644\u0645 \u062A\u064F\u062C\u0631\u064E\u0651\u0628 \u0628\u0627\u0644\u0643\u0627\u0645\u0644 \u0645\u0643\u062A\u0648\u0628 \u062C\u0646\u0628\u0647\u0627 <b>\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628</b>. \u0645\u0641\u064A\u0634 \u0641\u064A \u0627\u0644\u062F\u0644\u064A\u0644 \u0623\u064A \u0628\u0627\u0633\u0648\u0631\u062F \u0623\u0648 \u062A\u0648\u0643\u0646.</p></blockquote><p>\u0639\u0644\u0627\u0645\u0627\u062A \u0627\u0644\u062E\u0637\u0648\u0627\u062A: <b>[\u0644\u0648\u062D\u062F\u0643]</b> \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629 \u0623\u0648 \u0627\u0644\u0645\u0648\u0628\u0627\u064A\u0644\u060C <b>[\u0627\u0637\u0644\u0628 \u0645\u0646\u064A]</b> \u0645\u062D\u062A\u0627\u062C\u0629 \u0643\u0648\u062F \u0623\u0648 \u0623\u062F\u0648\u0627\u062A \u0639\u0646\u062F \u0627\u0644\u0645\u0633\u0627\u0639\u062F\u060C <b>[\u064A\u062F\u0648\u064A]</b> \u062E\u0637\u0648\u0629 \u0639\u0644\u0649 \u0645\u0648\u0642\u0639 \u062E\u0627\u0631\u062C\u064A \u0644\u0627\u0632\u0645 \u062A\u0639\u0645\u0644\u0647\u0627 \u0628\u0646\u0641\u0633\u0643.</p>" }, { "id": "D1", "part": "D", "title": "1. \u0645\u0644\u062E\u0635 30 \u062B\u0627\u0646\u064A\u0629", "html": '<ol><li>\u0627\u0644\u0645\u0648\u0642\u0639 \u0647\u0648 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0627\u0644\u0623\u0633\u0627\u0633\u064A: \u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u064A\u0646\u0632\u0644 <b>\u0641\u0648\u0631\u064B\u0627</b> \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0639\u0644\u0649 \u0648\u064A\u0646\u062F\u0648\u0632 (\u0644\u0623\u0646 \u0648\u064A\u0646\u062F\u0648\u0632 \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A).</li><li>\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0641\u064A\u0647 \u0646\u0633\u062E\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u062C\u0648\u0647 \u0627\u0644\u0640APK\u060C \u0641\u0623\u064A \u062A\u0639\u062F\u064A\u0644 \u0641\u064A \u0627\u0644\u0648\u0627\u062C\u0647\u0629 <b>\u0645\u0634 \u0628\u064A\u0648\u0635\u0644</b> \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u063A\u064A\u0631 \u0644\u0645\u0627 \u062A\u0628\u0646\u064A APK \u062C\u062F\u064A\u062F \u0648\u062A\u0646\u0632\u0651\u0644\u0647.</li><li>\u0627\u0644\u0628\u0648\u062A (\u062A\u0644\u064A\u062C\u0631\u0627\u0645) Worker \u0645\u0646\u0641\u0635\u0644 \u0639\u0644\u0649 Cloudflare\u060C \u0628\u064A\u062A\u062D\u062F\u0651\u062B \u0644\u0648\u062D\u062F\u0647 \u0628\u0646\u0634\u0631 \u062C\u062F\u064A\u062F\u060C \u0648\u0645\u0634 \u0645\u0631\u0628\u0648\u0637 \u0628\u0627\u0644\u0640APK.</li><li>\u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 \u0645\u0648\u0642\u0639 \u0645\u0646\u0641\u0635\u0644 (Cloudflare Pages) \u0648\u0644\u064A\u0647\u0627 \u0646\u0634\u0631 \u062E\u0627\u0635 \u0628\u064A\u0647\u0627.</li><li>\u0642\u0627\u0639\u062F\u0629 \u062B\u0627\u0628\u062A\u0629: <b>additive \u0641\u0642\u0637</b>\u060C \u0645\u062A\u0645\u0633\u062D\u0634 \u0627\u0644\u0642\u062F\u064A\u0645\u060C \u0648\u0645\u0641\u064A\u0634 \u062D\u0627\u062C\u0629 \u0645\u062F\u0641\u0648\u0639\u0629.</li><li>\u0627\u0644\u0640APK \u0645\u0627 \u0628\u064A\u062A\u0628\u0646\u064A\u0634 \u0648\u0644\u0627 \u0628\u064A\u062A\u0646\u0632\u0651\u0644 \u0625\u0644\u0627 \u0644\u0645\u0627 \u062A\u0642\u0648\u0644 "\u0627\u0639\u0645\u0644 \u0627\u0644\u0640release" \u0628\u0639\u062F \u062F\u0641\u0639\u0629 \u0627\u0644\u062A\u0639\u062F\u064A\u0644\u0627\u062A \u0627\u0644\u0643\u0628\u064A\u0631\u0629.</li></ol>' }, { "id": "D2", "part": "D", "title": "2. \u0625\u064A\u0647 \u0627\u0644\u0644\u064A \u0628\u064A\u062A\u062D\u062F\u0651\u062B \u0627\u0645\u062A\u0649 (\u062C\u062F\u0648\u0644)", "html": "<table><tr><th>\u0627\u0644\u062C\u0632\u0621</th><th>\u0628\u064A\u062A\u062D\u062F\u0651\u062B \u0625\u0632\u0627\u064A</th><th>\u0628\u064A\u0648\u0635\u0644 \u0644\u0644\u0645\u0633\u062A\u062E\u062F\u0645</th></tr>\n<tr><td>\u0627\u0644\u0645\u0648\u0642\u0639 (mye-med.pages.dev)</td><td>\u0646\u0634\u0631 Cloudflare Pages</td><td>\u0641\u0648\u0631\u064B\u0627 \u0628\u0639\u062F \u0627\u0644\u0646\u0634\u0631 (\u0627\u0644\u0640service worker \u0628\u064A\u062C\u064A\u0628 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0623\u0648\u0644 \u0645\u0627 \u064A\u0646\u0641\u062A\u062D)</td></tr>\n<tr><td>\u0648\u064A\u0646\u062F\u0648\u0632</td><td>\u0627\u0644\u0648\u0627\u062C\u0647\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A\u060C \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0646\u0641\u0633\u0647 (\u0627\u0644\u0640exe) \u0645\u0646 \u0628\u0646\u0627\u0621 GitHub Actions \u0648\u0631\u0641\u0639\u0647 \u0644\u0640 win-latest</td><td>\u0627\u0644\u0648\u0627\u062C\u0647\u0629 \u0641\u0648\u0631\u064B\u0627. \u0646\u0633\u062E\u0629 \u0627\u0644\u0640exe \u0627\u0644\u062C\u062F\u064A\u062F\u0629 \u0628\u064A\u062D\u0645\u0644\u0647\u0627 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0644\u0648\u062D\u062F\u0647 (\u0628\u064A\u062A\u0634\u064A\u0643 \u0643\u0644 3 \u062F\u0642\u0627\u064A\u0642 \u062A\u0642\u0631\u064A\u0628\u064B\u0627)</td></tr>\n<tr><td>\u0623\u0646\u062F\u0631\u0648\u064A\u062F</td><td>\u0628\u0646\u0627\u0621 APK \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A \u0648\u062A\u0648\u0642\u064A\u0639\u0647 \u0628\u0645\u0641\u062A\u0627\u062D\u0643 \u0648\u0631\u0641\u0639\u0647 \u0639\u0644\u0649 release</td><td>\u0628\u0639\u062F \u0645\u0627 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u064A\u0646\u0632\u0651\u0644 APK \u0627\u0644\u062C\u062F\u064A\u062F (\u0628\u064A\u0638\u0647\u0631 \u0644\u0647 \u062A\u0646\u0628\u064A\u0647 \u062A\u062D\u062F\u064A\u062B \u0645\u0646 version.json)</td></tr>\n<tr><td>\u0627\u0644\u0628\u0648\u062A</td><td>\u0646\u0634\u0631 Worker \u062C\u062F\u064A\u062F (\u0628\u064A\u0639\u0645\u0644\u0647 \u0627\u0644\u0645\u0633\u0627\u0639\u062F) + \u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0628\u0648\u062A \u0628\u064A\u062A\u062D\u062F\u0651\u062B \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639</td><td>\u0641\u0648\u0631\u064B\u0627 \u0628\u0639\u062F \u0627\u0644\u0646\u0634\u0631</td></tr>\n<tr><td>\u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645</td><td>\u0646\u0634\u0631 Cloudflare Pages \u0644\u0644\u0648\u062D\u0629</td><td>\u0641\u0648\u0631\u064B\u0627 (\u0644\u064A\u0643 \u0625\u0646\u062A)</td></tr></table>" }, { "id": "D3", "part": "D", "title": "3. \u062A\u063A\u064A\u064A\u0631 \u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062E\u0629 (\u0627\u0633\u0645 \u0627\u0644\u0646\u0633\u062E\u0629)", "html": '<p>\u0627\u0644\u0631\u0642\u0645 \u0628\u064A\u062A\u0643\u062A\u0628 \u0641\u064A \u0623\u0643\u062A\u0631 \u0645\u0646 \u0645\u0643\u0627\u0646\u060C \u0648\u0644\u0627\u0632\u0645 \u064A\u062A\u0637\u0627\u0628\u0642\u0648\u0627:</p><ol><li><b>version.json</b> \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639: \u062E\u0627\u0646\u0629 version (\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0627\u0644\u0645\u0648\u0642\u0639) \u0648winver (\u0648\u064A\u0646\u062F\u0648\u0632) \u0648\u0631\u0648\u0627\u0628\u0637 \u0627\u0644\u062A\u062D\u0645\u064A\u0644. [\u0644\u0648\u062D\u062F\u0643] \u0645\u0646 \u0643\u0627\u0631\u062A "\u{1F522} \u062A\u062D\u062F\u064A\u062B \u0646\u0633\u062E \u0627\u0644\u062A\u0637\u0628\u064A\u0642" \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629.</li><li><b>APP_VER</b> \u062F\u0627\u062E\u0644 index.html (\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0644\u064A \u0628\u064A\u0642\u0627\u0631\u0646 \u0628\u064A\u0647 \u0627\u0644\u0645\u0648\u0642\u0639). [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0623\u0646\u0647 \u062A\u0639\u062F\u064A\u0644 \u0643\u0648\u062F \u0648\u0646\u0634\u0631 \u0645\u0648\u0642\u0639.</li><li><b>\u0631\u0642\u0645 \u0627\u0644\u0640APK</b> (versionName \u0648versionCode): \u0628\u064A\u062A\u062D\u0637 \u062A\u0644\u0642\u0627\u0626\u064A\u064B\u0627 \u0648\u0642\u062A \u0627\u0644\u0628\u0646\u0627\u0621 \u0645\u0646 \u062E\u0627\u0646\u0629 version \u0641\u064A \u0643\u0627\u0631\u062A "\u{1F3D7} \u0628\u0646\u0627\u0621 \u0627\u0644\u062A\u0637\u0628\u064A\u0642". versionCode \u0628\u064A\u0632\u064A\u062F 1 \u0643\u0644 \u0645\u0631\u0629.</li><li><b>\u0631\u0642\u0645 \u0627\u0644\u0640exe</b> \u0628\u062A\u0627\u0639 \u0648\u064A\u0646\u062F\u0648\u0632: \u0628\u064A\u062A\u062D\u0637 \u062A\u0644\u0642\u0627\u0626\u064A\u064B\u0627 \u0645\u0646 \u0646\u0641\u0633 \u0627\u0644\u062E\u0627\u0646\u0629 \u0648\u0642\u062A \u0627\u0644\u0628\u0646\u0627\u0621.</li><li><b>win-latest</b> (release \u0639\u0644\u0649 GitHub \u0628\u064A\u0642\u0631\u0627\u0647 \u062A\u0637\u0628\u064A\u0642 \u0648\u064A\u0646\u062F\u0648\u0632 \u0639\u0634\u0627\u0646 \u064A\u062A\u062D\u062F\u0651\u062B): \u0627\u0644\u0640workflow \u0628\u064A\u0631\u0641\u0639 \u0644\u0647 \u0645\u0644\u0641 latest.yml \u0648\u0627\u0644\u0640exe \u0644\u0645\u0627 \u062A\u062E\u062A\u0627\u0631 release=true. \u062F\u064A \u0627\u0644\u062E\u0637\u0648\u0629 \u0627\u0644\u0644\u064A \u0628\u062A\u062E\u0644\u064A \u0648\u064A\u0646\u062F\u0648\u0632 \u064A\u062A\u062D\u062F\u0651\u062B \u0644\u0648\u062D\u062F\u0647.</li><li><b>\u0631\u0648\u0627\u0628\u0637 \u0627\u0644\u062A\u062D\u0645\u064A\u0644</b> \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0644\u0628\u0648\u062A \u0648\u0627\u0644\u0644\u0648\u062D\u0629: \u0628\u062A\u062A\u062D\u062F\u0651\u062B \u0645\u0646 \u0643\u0627\u0631\u062A "\u{1F517} \u0631\u0648\u0627\u0628\u0637 \u0627\u0644\u062A\u062D\u0645\u064A\u0644"/"\u{1F522} \u062A\u062D\u062F\u064A\u062B \u0646\u0633\u062E \u0627\u0644\u062A\u0637\u0628\u064A\u0642".</li></ol><p>\u0627\u0644\u062A\u0631\u062A\u064A\u0628 \u0627\u0644\u0622\u0645\u0646: \u0627\u0628\u0646\u064A \u0623\u0648\u0644\u064B\u0627 (release=false) \u0648\u062C\u0631\u0651\u0628\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0627\u0628\u0646\u064A release=true\u060C \u0648\u0628\u0639\u062F\u0647\u0627 \u062D\u062F\u0651\u062B version.json \u0648\u0627\u0644\u0631\u0648\u0627\u0628\u0637. \u0645\u0644\u062D\u0648\u0638\u0629: workflow \u0648\u064A\u0646\u062F\u0648\u0632 \u0628\u064A\u0631\u0641\u0639 \u0644\u0640win-latest \u0628\u0642\u0649 \u062A\u0644\u0642\u0627\u0626\u064A\u064B\u0627 \u0628\u0633 <b>\u0627\u0644\u062E\u0637\u0648\u0629 \u062F\u064A \u0644\u0633\u0647 \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u0629</b> \u0639\u0644\u0649 \u0628\u0646\u0627\u0621 \u062D\u0642\u064A\u0642\u064A.</p>' }, { "id": "D4", "part": "D", "title": "4. \u062A\u063A\u064A\u064A\u0631 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629", "html": "<ol><li><b>\u0627\u0644\u0645\u0648\u0642\u0639/\u0627\u0644\u0640PWA:</b> \u0645\u0644\u0641\u0627\u062A icons/ \u0648icon-192.png \u0648icon-512.png \u0648favicon.ico \u0648site.webmanifest. [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0623\u0628\u062F\u0644\u0647\u0627 \u0648\u0623\u0646\u0634\u0631 \u0627\u0644\u0645\u0648\u0642\u0639.</li><li><b>\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0648\u064A\u0646\u062F\u0648\u0632 (\u0627\u0644\u0637\u0631\u064A\u0642\u0629 \u0627\u0644\u062C\u062F\u064A\u062F\u0629\u060C \u0645\u062C\u0627\u0646\u064A\u0629):</b> \u0627\u0631\u0641\u0639 \u0635\u0648\u0631\u0629 \u0645\u0631\u0628\u0639\u0629 PNG \u0645\u0642\u0627\u0633 1024\xD71024 (\u0623\u0642\u0644 \u062D\u0627\u062C\u0629 512) \u0641\u064A \u0627\u0644\u0645\u0633\u062A\u0648\u062F\u0639 \u0627\u0644\u062E\u0627\u0635 \u0628\u0627\u0633\u0645 <code>branding/icon-1024.png</code>. \u0623\u064A \u0628\u0646\u0627\u0621 \u0628\u0639\u062F \u0643\u062F\u0647 (\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0623\u0648 \u0648\u064A\u0646\u062F\u0648\u0632) \u0628\u064A\u0633\u062A\u0628\u062F\u0644 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0627\u062A \u062A\u0644\u0642\u0627\u0626\u064A\u064B\u0627. \u0644\u0648 \u0627\u0644\u0645\u0644\u0641 \u0645\u0634 \u0645\u0648\u062C\u0648\u062F \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0628\u062A\u0641\u0636\u0644 \u0632\u064A \u0645\u0627 \u0647\u064A.</li><li>\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0628\u064A\u0642\u0635 \u0623\u0637\u0631\u0627\u0641 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 (\u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0627\u0644\u0645\u062A\u0643\u064A\u0651\u0641\u0629 \u0628\u062A\u0628\u0627\u0646 \u0641\u064A \u062D\u0648\u0627\u0644\u064A \u0627\u0644\u064066% \u0627\u0644\u0644\u064A \u0641\u064A \u0627\u0644\u0646\u0635)\u060C \u0641\u062E\u0644\u0651\u064A \u0627\u0644\u0631\u0633\u0645\u0629 \u0627\u0644\u0645\u0647\u0645\u0629 \u0641\u064A \u0627\u0644\u0646\u0635.</li><li>\u0648\u064A\u0646\u062F\u0648\u0632 \u0628\u064A\u0637\u0644\u0651\u0639 \u0645\u0644\u0641 icon.ico \u0628\u06407 \u0645\u0642\u0627\u0633\u0627\u062A \u0645\u0646 \u0646\u0641\u0633 \u0627\u0644\u0635\u0648\u0631\u0629.</li><li><b>\u0635\u0648\u0631\u0629 \u0627\u0644\u0628\u0648\u062A:</b> [\u064A\u062F\u0648\u064A] \u0645\u0646 BotFather \u0627\u0628\u0639\u062A /setuserpic \u0648\u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u0628\u0648\u062A \u0648\u0627\u0628\u0639\u062A \u0627\u0644\u0635\u0648\u0631\u0629. \u0645\u0641\u064A\u0634 \u0637\u0631\u064A\u0642\u0629 \u062A\u0627\u0646\u064A\u0629.</li><li>\u0628\u0639\u062F \u0627\u0644\u062A\u0628\u062F\u064A\u0644 \u0627\u0628\u0646\u064A APK/exe \u062C\u062F\u064A\u062F\u064A\u0646 (release=false \u0623\u0648\u0644\u064B\u0627) \u0648\u0631\u0627\u062C\u0639 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629. <b>\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 \u0628\u0646\u0627\u0621 \u0643\u0627\u0645\u0644</b>: \u0627\u0644\u0643\u0648\u062F \u0627\u062A\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 \u0645\u0644\u0641\u0627\u062A \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0628\u0633\u060C \u0648\u0627\u0644\u0628\u0646\u0627\u0621 \u0627\u0644\u062D\u0642\u064A\u0642\u064A \u0627\u0644\u0623\u0648\u0644 \u0647\u0648 \u0627\u0644\u0627\u062E\u062A\u0628\u0627\u0631.</li></ol>" }, { "id": "D5", "part": "D", "title": "5. \u0625\u0636\u0627\u0641\u0629 \u0645\u064A\u0632\u0629 \u062C\u062F\u064A\u062F\u0629 (\u0627\u0644\u0637\u0631\u064A\u0642\u0629 \u0627\u0644\u062D\u0642\u064A\u0642\u064A\u0629)", "html": "<ol><li>\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0644\u0641 \u0648\u0627\u062D\u062F \u0643\u0628\u064A\u0631 index.html (+ \u0645\u0644\u0641\u0627\u062A \u0628\u064A\u0627\u0646\u0627\u062A). \u0627\u0644\u0645\u0633\u0627\u0639\u062F \u0628\u064A\u0639\u062F\u0651\u0644 \u0646\u0633\u062E\u062A\u064A\u0646 \u0645\u062A\u0637\u0627\u0628\u0642\u062A\u064A\u0646 \u062B\u0645 \u0628\u064A\u062E\u062A\u0645 \u0631\u0642\u0645 \u0627\u0644\u0628\u0646\u0627\u0621 (build id).</li><li>\u0642\u0628\u0644 \u0623\u064A \u062D\u0627\u062C\u0629: \u0627\u062A\u0623\u0643\u062F \u0625\u0646 \u0627\u0644\u0645\u064A\u0632\u0629 \u0645\u0634 \u0645\u0648\u062C\u0648\u062F\u0629 \u0628\u0627\u0644\u0641\u0639\u0644 (\u0641\u064A\u0647 \u0645\u062B\u0644\u064B\u0627 \u062A\u0643\u0631\u0627\u0631 \u0645\u062A\u0628\u0627\u0639\u062F \u0648\u0641\u0644\u0627\u0634 \u0643\u0627\u0631\u062F\u0632 \u0648\u062E\u0637\u0629 \u0645\u0630\u0627\u0643\u0631\u0629 \u0648XP \u0648\u0623\u0648\u0641\u0644\u0627\u064A\u0646 \u0644\u0643\u0644 \u0645\u0627\u062F\u0629).</li><li>\u0627\u0644\u0645\u064A\u0632\u0629 \u0628\u062A\u062A\u0639\u0645\u0644 <b>additive</b>: \u0628\u062A\u062A\u0636\u0627\u0641 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0627 \u062A\u0645\u0633\u062D \u0623\u0648 \u062A\u063A\u064A\u0651\u0631 \u0633\u0644\u0648\u0643 \u0627\u0644\u0642\u062F\u064A\u0645.</li><li>\u0627\u062E\u062A\u0628\u0627\u0631: \u0628\u064A\u062A\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0641\u064A \u0645\u062A\u0635\u0641\u062D headless \u0628\u0645\u0642\u0627\u0633 \u0645\u0648\u0628\u0627\u064A\u0644\u060C \u0628\u064A\u062A\u062C\u0631\u0651\u0628 \u0627\u0644\u0632\u0631\u0627\u0631\u060C \u0648\u0628\u064A\u062A\u0627\u062E\u062F screenshot\u060C \u0648\u0628\u064A\u062A\u0623\u0643\u062F \u0625\u0646 \u0645\u0641\u064A\u0634 \u0623\u062E\u0637\u0627\u0621 \u0641\u064A \u0627\u0644\u0640console.</li><li>\u0646\u0633\u062E\u0629 \u062A\u062C\u0631\u064A\u0628\u064A\u0629 (preview) \u0639\u0644\u0649 Cloudflare Pages \u0644\u0648 \u0627\u0644\u062A\u063A\u064A\u064A\u0631 \u0643\u0628\u064A\u0631.</li><li>\u0646\u0634\u0631 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u0642\u064A\u0642\u064A\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u062A\u0623\u0643\u062F \u0645\u0646 \u0627\u0644\u0631\u0627\u0628\u0637 \u0627\u0644\u062D\u064A.</li><li>\u0623\u0646\u062F\u0631\u0648\u064A\u062F: \u0627\u0644\u0645\u064A\u0632\u0629 \u0645\u0634 \u0647\u062A\u0628\u0627\u0646 \u063A\u064A\u0631 \u0628\u0639\u062F APK \u062C\u062F\u064A\u062F. \u0648\u064A\u0646\u062F\u0648\u0632 \u0648\u0627\u0644\u0645\u0648\u0642\u0639: \u0641\u0648\u0631\u064B\u0627.</li><li>\u0644\u0648 \u0627\u0644\u0645\u064A\u0632\u0629 \u0645\u062D\u062A\u0627\u062C\u0629 \u0628\u0648\u062A \u0623\u0648 \u0628\u064A\u0627\u0646\u0627\u062A \u0645\u0646 \u0627\u0644\u0633\u064A\u0631\u0641\u0631: Worker \u0627\u0644\u0628\u0648\u062A \u0628\u064A\u062A\u0639\u062F\u0651\u0644 \u0648\u0628\u064A\u062A\u062C\u0631\u0651\u0628 \u0628\u0645\u062D\u0627\u0643\u0627\u0629 \u0645\u062D\u0644\u064A\u0629 \u0642\u0628\u0644 \u0627\u0644\u0646\u0634\u0631\u060C \u0648\u0628\u064A\u062A\u062D\u0641\u0638 \u0645\u0644\u0641 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0642\u062F\u064A\u0645\u0629 \u0644\u0644\u0631\u062C\u0648\u0639.</li></ol>" }, { "id": "D6", "part": "D", "title": "6. \u0627\u0644\u0646\u0634\u0631 (Deploy) \u062E\u0637\u0648\u0629 \u0628\u062E\u0637\u0648\u0629", "html": '<ol><li><b>\u0627\u0644\u0645\u0648\u0642\u0639:</b> [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0628\u064A\u062A\u0646\u0634\u0631 \u0628\u0640 Cloudflare Pages \u0644\u0645\u0634\u0631\u0648\u0639 mye-med. \u0628\u0639\u062F \u0627\u0644\u0646\u0634\u0631 \u0628\u0646\u0641\u062A\u062D \u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A \u0648\u0646\u062A\u0623\u0643\u062F \u0645\u0646 \u0627\u0644\u062A\u063A\u064A\u064A\u0631.</li><li><b>\u0627\u0644\u0644\u0648\u062D\u0629:</b> [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0646\u0634\u0631 \u0644\u0645\u0634\u0631\u0648\u0639 \u0627\u0644\u0644\u0648\u062D\u0629. \u0641\u064A\u0647 \u0643\u0645\u0627\u0646 \u0632\u0631\u0627\u0631 "\u267B \u062A\u062D\u062F\u064A\u062B \u0627\u0644\u0644\u0648\u062D\u0629 \u0646\u0641\u0633\u0647\u0627" \u0645\u0646 \u0646\u0633\u062E\u0629 \u0645\u062D\u0641\u0648\u0638\u0629 \u0639\u0644\u0649 GitHub (\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628 \u0639\u0644\u0649 \u0646\u0634\u0631 \u062D\u0642\u064A\u0642\u064A).</li><li><b>\u0627\u0644\u0628\u0648\u062A:</b> [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0628\u064A\u062A\u0631\u0641\u0639 Worker \u062C\u062F\u064A\u062F. \u0628\u0639\u062F\u0647\u0627 \u0628\u0646\u062E\u062A\u0628\u0631 \u0627\u0644\u0631\u062F \u0627\u0644\u0623\u0633\u0627\u0633\u064A \u0648\u0625\u0646 \u0627\u0644\u0640cron (\u0643\u0644 5 \u062F\u0642\u0627\u064A\u0642) \u0634\u063A\u0627\u0644.</li><li><b>\u0623\u0646\u062F\u0631\u0648\u064A\u062F:</b> [\u0644\u0648\u062D\u062F\u0643] \u0645\u0646 \u0643\u0627\u0631\u062A "\u{1F3D7} \u0628\u0646\u0627\u0621 \u0627\u0644\u062A\u0637\u0628\u064A\u0642": \u0627\u062E\u062A\u0627\u0631 \u0623\u0646\u062F\u0631\u0648\u064A\u062F\u060C \u0627\u0643\u062A\u0628 \u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062E\u0629\u060C release=false \u0644\u0644\u062A\u062C\u0631\u0628\u0629 (\u0628\u064A\u0637\u0644\u0639 \u0645\u0644\u0641 APK \u0645\u0624\u0642\u062A \u0644\u0644\u062A\u0646\u0632\u064A\u0644 \u0645\u0646 GitHub Actions)\u060C \u0648\u0628\u0639\u062F \u0627\u0644\u062A\u062C\u0631\u0628\u0629 release=true. [\u0627\u0644\u0632\u0631\u0627\u0631 \u062F\u0647 \u0645\u062A\u0627\u062D \u0644\u0643\u0646 \u0627\u0644\u0646\u0634\u0631 \u0646\u0641\u0633\u0647 \u0645\u0645\u0633\u0648\u0643 \u0644\u062D\u062F \u0645\u0627 \u062A\u0642\u0648\u0644].</li><li><b>\u0648\u064A\u0646\u062F\u0648\u0632:</b> \u0646\u0641\u0633 \u0627\u0644\u0643\u0627\u0631\u062A\u060C \u0627\u062E\u062A\u0627\u0631 \u0648\u064A\u0646\u062F\u0648\u0632.</li><li>\u0628\u0639\u062F \u0623\u064A release: \u062D\u062F\u0651\u062B version.json \u0648\u0627\u0644\u0631\u0648\u0627\u0628\u0637\u060C \u0648\u062A\u0623\u0643\u062F \u0645\u0646 \u0643\u0627\u0631\u062A "\u{1F4E1} \u062D\u0627\u0644\u0629 \u0643\u0644 \u062D\u0627\u062C\u0629".</li></ol>' }, { "id": "D7", "part": "D", "title": "7. \u0627\u0644\u0631\u062C\u0648\u0639 \u0644\u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629 (Rollback)", "html": '<ol><li><b>\u0627\u0644\u0645\u0648\u0642\u0639/\u0627\u0644\u0644\u0648\u062D\u0629:</b> [\u0644\u0648\u062D\u062F\u0643] \u0643\u0627\u0631\u062A "\u{1F680} \u0627\u0644\u0646\u0634\u0631\u0627\u062A \u0648\u0627\u0644\u0631\u062C\u0648\u0639 \u0644\u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629": \u0627\u062E\u062A\u0627\u0631 \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u0642\u062F\u064A\u0645 \u0648\u0627\u0636\u063A\u0637 \u0631\u062C\u0648\u0639. \u0628\u064A\u062A\u062D\u0648\u0651\u0644 \u0627\u0644\u0645\u0648\u0642\u0639 \u0644\u0644\u0646\u0633\u062E\u0629 \u062F\u064A \u0641\u0648\u0631\u064B\u0627.</li><li><b>version.json:</b> \u0643\u0627\u0631\u062A "\u{1F522} \u062A\u062D\u062F\u064A\u062B \u0646\u0633\u062E \u0627\u0644\u062A\u0637\u0628\u064A\u0642" \u0641\u064A\u0647 \u0631\u062C\u0648\u0639/\u0627\u0633\u062A\u0631\u062C\u0627\u0639 \u0644\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0633\u0627\u0628\u0642\u0629.</li><li><b>\u0627\u0644\u0628\u0648\u062A:</b> [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0628\u0646\u0631\u0641\u0639 \u0645\u0644\u0641 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u0633\u0627\u0628\u0642\u0629 (\u0645\u062D\u0641\u0648\u0638 \u0645\u0639 \u0643\u0644 \u0646\u0634\u0631).</li><li><b>\u0648\u064A\u0646\u062F\u0648\u0632:</b> \u0645\u0644\u0641 latest.yml \u0627\u0644\u0642\u062F\u064A\u0645 \u0628\u064A\u062A\u062D\u0641\u0638 \u0628\u0627\u0633\u0645 .old \u0641\u064A win-latest. [\u0627\u0637\u0644\u0628 \u0645\u0646\u064A] \u0644\u0648 \u0644\u0627\u0632\u0645 \u0646\u0631\u062C\u0651\u0639\u0647.</li><li><b>\u0627\u0644\u0645\u062D\u062A\u0648\u0649:</b> \u0645\u0641\u064A\u0634 \u062D\u0627\u062C\u0629 \u0628\u062A\u062A\u0645\u0633\u062D \u0645\u0646 content-v1 \u0648\u0644\u0627 prophets-v1 \u0623\u0628\u062F\u064B\u0627.</li></ol>' }, { "id": "D8", "part": "D", "title": "8. \u0627\u0644\u0628\u0648\u062A: \u0645\u0644\u0627\u062D\u0638\u0627\u062A \u0633\u0631\u064A\u0639\u0629", "html": '<ul><li>\u0627\u0633\u0645 \u0627\u0644\u0640Worker: medmaster-bot\u060C \u0628\u064A\u062E\u0632\u0651\u0646 \u0641\u064A KV\u060C \u0648\u0641\u064A\u0647 cron \u0643\u0644 5 \u062F\u0642\u0627\u064A\u0642 \u0644\u0644\u0628\u062B \u0648\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u064A\u0648\u0645\u064A\u0629 \u0648\u0627\u0644\u0625\u0639\u0644\u0627\u0646\u0627\u062A \u0627\u0644\u0645\u062C\u062F\u0648\u0644\u0629.</li><li>\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F (PANEL_SECRET) \u0623\u0648 \u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0627\u0644\u062C\u062F\u064A\u062F \u0627\u0644\u0644\u064A \u0628\u062A\u063A\u064A\u0651\u0631\u0647 \u0645\u0646 \u0627\u0644\u0644\u0648\u062D\u0629: \u0628\u064A\u062A\u062E\u0632\u0646 \u0645\u0634\u0641\u0651\u0631.</li><li>\u0623\u0648\u0627\u0645\u0631 \u0627\u0644\u0623\u062F\u0645\u0646 \u0641\u064A \u0627\u0644\u0628\u0648\u062A: /notify \u0648/broadcast \u0648/stats \u0648/ban \u0648/unban\u060C \u0648\u0631\u0641\u0639 \u0645\u0644\u0641 \u0644\u0644\u0628\u0648\u062A \u0628\u064A\u062A\u062D\u0648\u0644 \u0644\u0645\u0633\u0648\u062F\u0629 \u0641\u064A "\u0635\u0646\u062F\u0648\u0642 \u0627\u0644\u0628\u0648\u062A".</li><li>\u062D\u062F KV \u0627\u0644\u0645\u062C\u0627\u0646\u064A \u0644\u0644\u0643\u062A\u0627\u0628\u0629 \u0635\u063A\u064A\u0631 (\u062D\u0648\u0627\u0644\u064A 1000 \u0643\u062A\u0627\u0628\u0629 \u0641\u064A \u0627\u0644\u064A\u0648\u0645)\u060C \u0641\u0627\u0644\u0643\u0648\u062F \u0628\u064A\u062A\u062C\u0646\u0628 \u0627\u0644\u0643\u062A\u0627\u0628\u0629 \u0645\u0639 \u0643\u0644 \u0637\u0644\u0628.</li><li>\u0625\u0634\u0639\u0627\u0631 "\u0625\u0631\u0633\u0627\u0644 \u0625\u0634\u0639\u0627\u0631 \u0644\u0644\u0643\u0644": \u062A\u0644\u064A\u062C\u0631\u0627\u0645 \u062E\u0644\u0627\u0644 5 \u062F\u0642\u0627\u064A\u0642\u060C \u0648\u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0645\u062A\u0635\u0641\u062D \u0641\u0648\u0631\u064A\u060C \u0648\u0648\u064A\u0646\u062F\u0648\u0632 \u0648\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0628\u064A\u0648\u0635\u0644\u0647\u0645 \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0641\u062A\u0648\u062D (\u0627\u0644\u062C\u0631\u0633 \u0634\u063A\u0627\u0644). \u0625\u0634\u0639\u0627\u0631 \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0642\u0641\u0648\u0644 \u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u062D\u062A\u0627\u062C Firebase (\u0642\u064A\u062F \u0627\u0644\u062A\u062C\u0647\u064A\u0632).</li></ul>' }, { "id": "D9", "part": "D", "title": "9. \u0627\u0644\u0623\u062F\u0648\u0627\u062A \u0627\u0644\u0645\u062C\u0627\u0646\u064A\u0629 \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645\u0629 \u0648\u062D\u062F\u0648\u062F\u0647\u0627", "html": "<ul><li><b>Cloudflare Pages/Workers/KV (\u0645\u062C\u0627\u0646\u064A):</b> \u062D\u062F\u0648\u062F \u0637\u0644\u0628\u0627\u062A \u0648\u0643\u062A\u0627\u0628\u0629 \u064A\u0648\u0645\u064A\u0629. \u0627\u0644\u0627\u0633\u062A\u0636\u0627\u0641\u0629 \u0643\u0627\u0641\u064A\u0629 \u0644\u0644\u062D\u062C\u0645 \u0627\u0644\u062D\u0627\u0644\u064A.</li><li><b>GitHub:</b> \u0645\u0633\u062A\u0648\u062F\u0639 \u062E\u0627\u0635 \u0644\u0644\u0643\u0648\u062F \u0648\u0627\u0644\u0640workflows\u060C \u0648releases \u0639\u0627\u0645\u0629 \u0644\u0644\u062A\u062D\u0645\u064A\u0644. \u0627\u0644\u062D\u062F: 1000 \u0645\u0644\u0641 \u0641\u064A \u0627\u0644\u0640release \u0627\u0644\u0648\u0627\u062D\u062F \u06482 \u062C\u064A\u062C\u0627 \u0644\u0644\u0645\u0644\u0641. \u0641\u064A \u062F\u0642\u0627\u0626\u0642 Actions \u0645\u062C\u0627\u0646\u064A\u0629 \u0645\u062D\u062F\u0648\u062F\u0629 \u0634\u0647\u0631\u064A\u064B\u0627 \u0644\u0644\u0645\u0633\u062A\u0648\u062F\u0639\u0627\u062A \u0627\u0644\u062E\u0627\u0635\u0629.</li><li><b>Cloudflare Workers AI (\u0645\u062C\u0627\u0646\u064A \u0628\u062D\u062F \u064A\u0648\u0645\u064A):</b> \u0644\u0644\u0645\u0633\u0627\u0639\u062F \u0641\u064A \u0627\u0644\u0628\u0648\u062A.</li><li><b>Firebase Cloud Messaging (\u0645\u062C\u0627\u0646\u064A):</b> \u0644\u0644\u0625\u0634\u0639\u0627\u0631\u0627\u062A \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0642\u0641\u0648\u0644 \u0639\u0644\u0649 \u0623\u0646\u062F\u0631\u0648\u064A\u062F\u060C \u0645\u062D\u062A\u0627\u062C \u0645\u0634\u0631\u0648\u0639 Firebase \u0628\u062D\u0633\u0627\u0628 \u062C\u0648\u062C\u0644 \u0628\u062A\u0627\u0639\u0643.</li><li><b>Google Play:</b> \u063A\u064A\u0631 \u0645\u062C\u0627\u0646\u064A (\u0631\u0633\u0648\u0645 \u062A\u0633\u062C\u064A\u0644 \u0644\u0645\u0631\u0629 \u0648\u0627\u062D\u062F\u0629) \u0648\u062F\u0647 \u062E\u0627\u0631\u062C \u0627\u0644\u0644\u064A \u0645\u0627\u0634\u064A\u064A\u0646 \u0628\u064A\u0647 \u062D\u0627\u0644\u064A\u064B\u0627.</li></ul>" }, { "id": "D10", "part": "D", "title": "10. \u0642\u0627\u0626\u0645\u0629 \u0641\u062D\u0635 \u0642\u0628\u0644 \u0623\u064A release", "html": '<ol><li>\u0627\u0644\u0645\u0648\u0642\u0639 \u0627\u0644\u062D\u064A \u0634\u063A\u0627\u0644 \u0648\u0643\u0627\u0631\u062A "\u{1F4E1} \u062D\u0627\u0644\u0629 \u0643\u0644 \u062D\u0627\u062C\u0629" \u0643\u0644\u0647 \u0623\u062E\u0636\u0631.</li><li>\u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062E\u0629 \u0627\u0644\u062C\u062F\u064A\u062F \u0623\u0643\u0628\u0631 \u0645\u0646 \u0627\u0644\u0642\u062F\u064A\u0645 \u0648\u0645\u062A\u0637\u0627\u0628\u0642 \u0641\u064A version.json \u0648APP_VER.</li><li>\u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 (\u0644\u0648 \u0627\u062A\u063A\u064A\u0651\u0631\u062A): branding/icon-1024.png \u0645\u0648\u062C\u0648\u062F \u0648\u0645\u0631\u0628\u0639.</li><li>\u0627\u0628\u0646\u064A release=false \u0627\u0644\u0623\u0648\u0644\u060C \u0646\u0632\u0651\u0644 \u0627\u0644\u0645\u0644\u0641 \u0648\u062C\u0631\u0651\u0628\u0647 \u0639\u0644\u0649 \u0645\u0648\u0628\u0627\u064A\u0644/\u0644\u0627\u0628\u062A\u0648\u0628 \u062D\u0642\u064A\u0642\u064A.</li><li>\u062C\u0631\u0651\u0628: \u0641\u062A\u062D \u0627\u0644\u062A\u0637\u0628\u064A\u0642\u060C \u0642\u0633\u0645 \u0645\u062D\u062A\u0648\u0649\u060C \u0641\u064A\u062F\u064A\u0648\u060C \u0627\u062E\u062A\u0628\u0627\u0631\u060C \u0627\u0644\u0625\u0634\u0639\u0627\u0631\u0627\u062A\u060C \u0627\u0644\u062A\u062D\u062F\u064A\u062B.</li><li>\u062E\u062F \u0646\u0633\u062E\u0629 \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629: \u0646\u0634\u0631 \u0642\u062F\u064A\u0645 \u0644\u0644\u0631\u062C\u0648\u0639\u060C \u0648version.json \u0627\u0644\u0642\u062F\u064A\u0645 \u0645\u062D\u0641\u0648\u0638.</li><li>\u0627\u0639\u0645\u0644 release=true.</li><li>\u062D\u062F\u0651\u062B version.json \u0648\u0627\u0644\u0631\u0648\u0627\u0628\u0637\u060C \u0648\u062A\u0623\u0643\u062F \u0625\u0646 \u0632\u0631\u0627\u0631 \u0627\u0644\u062A\u062D\u0645\u064A\u0644 \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0644\u0628\u0648\u062A \u0628\u064A\u0641\u062A\u062D \u0627\u0644\u0645\u0644\u0641 \u0627\u0644\u0635\u062D.</li><li>\u0627\u062E\u062A\u0628\u0631 \u0627\u0644\u062A\u062D\u062F\u064A\u062B \u0645\u0646 \u0646\u0633\u062E\u0629 \u0642\u062F\u064A\u0645\u0629 \u0645\u062B\u0628\u0651\u062A\u0629 (\u0623\u0646\u062F\u0631\u0648\u064A\u062F: \u064A\u0646\u0628\u0651\u0647 \u0648\u064A\u062D\u0645\u0644\u060C \u0648\u064A\u0646\u062F\u0648\u0632: \u0628\u064A\u062D\u062F\u0651\u062B \u0644\u0648\u062D\u062F\u0647).</li></ol>' }, { "id": "D11", "part": "D", "title": "11. \u062D\u062F\u0648\u062F \u0635\u0631\u064A\u062D\u0629 (\u0627\u0644\u0644\u064A \u0645\u0634 \u0628\u064A\u062A\u0639\u0645\u0644 \u0623\u0648 \u0644\u0633\u0647 \u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628)", "html": "<ul><li>\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0648\u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0645\u0642\u0641\u0648\u0644: \u0645\u0641\u064A\u0634 \u0625\u0634\u0639\u0627\u0631\u0627\u062A \u0645\u0646 \u063A\u064A\u0631 Firebase\u060C \u0648\u0644\u0633\u0647 \u0645\u0627 \u0627\u062A\u0628\u0646\u062A\u0634.</li><li>\u0627\u0644\u0640APK \u0627\u0644\u062D\u0627\u0644\u064A \u0627\u0644\u0645\u062B\u0628\u0651\u062A \u0639\u0646\u062F \u0627\u0644\u0645\u0633\u062A\u062E\u062F\u0645 \u0628\u064A\u0641\u0636\u0644 \u0628\u0646\u0633\u062E\u0629 \u0627\u0644\u0648\u0627\u062C\u0647\u0629 \u0627\u0644\u0644\u064A \u0627\u062A\u0628\u0646\u0649 \u0628\u064A\u0647\u0627 \u0644\u062D\u062F \u0645\u0627 \u064A\u0646\u0632\u0651\u0644 APK \u062C\u062F\u064A\u062F. \u0644\u0648 \u0641\u064A\u0647 \u0644\u064A\u0646\u0643 \u0623\u0648 \u0645\u064A\u0632\u0629 \u0627\u062A\u0635\u0644\u062D\u062A \u0641\u064A \u0627\u0644\u0645\u0648\u0642\u0639 \u0628\u0639\u062F \u0627\u0644\u0628\u0646\u0627\u0621\u060C \u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u0634 \u0647\u064A\u0627\u062E\u062F\u0647\u0627.</li><li>\u0631\u0641\u0639 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629 \u0627\u0644\u062A\u0644\u0642\u0627\u0626\u064A \u0648\u062E\u0637\u0648\u0629 win-latest \u0641\u064A workflow \u0648\u064A\u0646\u062F\u0648\u0632: \u0645\u0643\u062A\u0648\u0628\u064A\u0646 \u0648\u0645\u062A\u0641\u062D\u0648\u0635\u064A\u0646 \u0639\u0644\u0649 \u0645\u0644\u0641\u0627\u062A\u060C \u0644\u0643\u0646 <b>\u063A\u064A\u0631 \u0645\u062C\u0631\u0651\u0628\u064A\u0646 \u0639\u0644\u0649 \u0628\u0646\u0627\u0621 \u0643\u0627\u0645\u0644</b>.</li><li>\u0645\u0641\u062A\u0627\u062D \u062A\u0648\u0642\u064A\u0639 \u0623\u0646\u062F\u0631\u0648\u064A\u062F: \u0644\u0648 \u0636\u0627\u0639 \u0645\u0641\u064A\u0634 \u0627\u0633\u062A\u0631\u062C\u0627\u0639. \u0627\u062D\u062A\u0641\u0638 \u0628\u0646\u0633\u062E\u0629 \u0641\u064A \u0645\u0643\u0627\u0646 \u0622\u0645\u0646 (\u0645\u0634 \u0641\u064A \u0627\u0644\u062F\u0644\u064A\u0644).</li><li>\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F \u0648\u0627\u0644\u062A\u0648\u0643\u0646\u0627\u062A: \u0645\u0634 \u0628\u064A\u062A\u0643\u062A\u0628\u0648\u0627 \u0641\u064A \u0627\u0644\u0634\u0627\u062A \u0648\u0644\u0627 \u0641\u064A \u0627\u0644\u0645\u0644\u0641\u0627\u062A. \u0627\u0644\u062A\u0648\u0643\u0646 \u0628\u062A\u0627\u0639 GitHub \u0628\u064A\u0646\u062A\u0647\u064A 25 \u062F\u064A\u0633\u0645\u0628\u0631 2026 (\u0641\u064A\u0647 \u0643\u0627\u0631\u062A \u0628\u0639\u062F\u0651\u0627\u062F).</li><li>\u0627\u0644\u0645\u062D\u062A\u0648\u0649: \u0645\u0633\u0648\u062F\u0627\u062A \u0645\u0631\u0627\u062C\u0639\u0629 \u062A\u0639\u0644\u064A\u0645\u064A\u0629\u060C \u0645\u0634 \u0628\u0631\u0648\u062A\u0648\u0643\u0648\u0644\u0627\u062A \u0639\u0644\u0627\u062C\u060C \u0648\u063A\u064A\u0631 \u0645\u0648\u062B\u0651\u0642\u0629 \u0625\u0643\u0644\u064A\u0646\u064A\u0643\u064A\u064B\u0627.</li></ul>" }];

// ../lib/media.js
var REPO = "mye-svg/mye-med-media";
var API = "https://api.github.com/repos/" + REPO + "/contents/";
var MAX = 20 * 1024 * 1024;
var J = /* @__PURE__ */ __name((o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store" } }), "J");
var gh = /* @__PURE__ */ __name((env, path, init = {}) => fetch(API + path, { ...init, headers: { authorization: "Bearer " + env.GH_MEDIA_TOKEN, "user-agent": "mye-ctl", "accept": "application/vnd.github+json", ...init.headers || {} } }), "gh");
function b64(buf) {
  const u = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < u.length; i += 32768)
    s += String.fromCharCode.apply(null, u.subarray(i, i + 32768));
  return btoa(s);
}
__name(b64, "b64");
async function getManifest(env) {
  const r = await gh(env, "manifest.json");
  if (r.status === 404)
    return { m: { items: [] }, sha: null };
  if (!r.ok)
    throw new Error("GitHub " + r.status);
  const j = await r.json();
  const txt = new TextDecoder().decode(Uint8Array.from(atob(j.content.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
  return { m: JSON.parse(txt), sha: j.sha };
}
__name(getManifest, "getManifest");
async function putManifest(env, m, sha, msg) {
  const body = { message: msg, content: btoa(unescape(encodeURIComponent(JSON.stringify(m, null, 1)))) };
  if (sha)
    body.sha = sha;
  const r = await gh(env, "manifest.json", { method: "PUT", body: JSON.stringify(body) });
  if (!r.ok)
    throw new Error("manifest write " + r.status);
}
__name(putManifest, "putManifest");
var EXT = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif", "video/mp4": "mp4", "video/webm": "webm", "application/pdf": "pdf" };
var BOT = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
var tkind = /* @__PURE__ */ __name((ct) => ct.startsWith("video") ? "video" : ct === "application/pdf" ? "pdf" : "image", "tkind");
async function addDraft(env, buf, ct, title) {
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const file = "media/" + id + "." + EXT[ct];
  const r = await gh(env, file, { method: "PUT", body: JSON.stringify({ message: "upload " + id, content: b64(buf) }) });
  if (!r.ok)
    throw new Error("GitHub " + r.status);
  const { m: man, sha } = await getManifest(env);
  man.items.unshift({ id, title, file, mime: ct, type: tkind(ct), size: buf.byteLength, ts: (/* @__PURE__ */ new Date()).toISOString(), published: false });
  await putManifest(env, man, sha, "add " + id);
  return id;
}
__name(addDraft, "addDraft");
async function media(c, p, authOk) {
  if (!authOk)
    return J({ ok: false }, 401);
  const env = c.env;
  if (!env.GH_MEDIA_TOKEN)
    return J({ ok: false, error: "GH_MEDIA_TOKEN not set on this project" }, 503);
  const m = c.request.method;
  try {
    if (p === "media/list") {
      const { m: man } = await getManifest(env);
      return J({ ok: true, items: man.items, max_mb: MAX / 1048576 });
    }
    if (p === "media/upload" && m === "POST") {
      const ct = (c.request.headers.get("content-type") || "").split(";")[0];
      const ext = EXT[ct];
      if (!ext)
        return J({ ok: false, error: "type not allowed (jpg, png, webp, gif, mp4, webm, pdf)" }, 400);
      const buf = await c.request.arrayBuffer();
      if (!buf.byteLength)
        return J({ ok: false, error: "empty file" }, 400);
      if (buf.byteLength > MAX)
        return J({ ok: false, error: "file over " + MAX / 1048576 + " MB" }, 413);
      const u = new URL(c.request.url);
      const title = (u.searchParams.get("title") || "").slice(0, 120) || "\u0628\u062F\u0648\u0646 \u0639\u0646\u0648\u0627\u0646";
      try {
        const id = await addDraft(env, buf, ct, title);
        return J({ ok: true, id });
      } catch (e) {
        return J({ ok: false, error: String(e.message || e) }, 502);
      }
    }
    if (p === "media/inbox" && m === "GET") {
      const r = await fetch(BOT + "inbox", { headers: { cookie: c.request.headers.get("cookie") || "" } });
      if (!r.ok)
        return J({ ok: false, error: "bot " + r.status }, 502);
      return J(await r.json());
    }
    if (p === "media/inbox-pull" && m === "POST") {
      const b = await c.request.json();
      const id = String(b.id || "").replace(/[^a-z0-9]/g, "");
      if (!id)
        return J({ ok: false, error: "bad id" }, 400);
      const ck = { cookie: c.request.headers.get("cookie") || "" };
      const r = await fetch(BOT + "inbox-file?id=" + id, { headers: ck });
      if (!r.ok) {
        let e = "bot " + r.status;
        try {
          e = (await r.json()).error || e;
        } catch (_) {
        }
        return J({ ok: false, error: e }, r.status === 413 ? 413 : 502);
      }
      const ct = (r.headers.get("content-type") || "").split(";")[0];
      if (!EXT[ct])
        return J({ ok: false, error: "type not allowed (" + ct + ")" }, 400);
      const buf = await r.arrayBuffer();
      if (!buf.byteLength)
        return J({ ok: false, error: "empty file" }, 400);
      if (buf.byteLength > MAX)
        return J({ ok: false, error: "file over " + MAX / 1048576 + " MB" }, 413);
      const title = String(b.title || "").trim().slice(0, 120) || "\u0628\u062F\u0648\u0646 \u0639\u0646\u0648\u0627\u0646";
      const nid = await addDraft(env, buf, ct, title);
      await fetch(BOT + "inbox-del", { method: "POST", headers: { ...ck, "content-type": "application/json" }, body: JSON.stringify({ id }) });
      return J({ ok: true, id: nid });
    }
    if (p === "media/inbox-del" && m === "POST") {
      const b = await c.request.text();
      const r = await fetch(BOT + "inbox-del", { method: "POST", headers: { cookie: c.request.headers.get("cookie") || "", "content-type": "application/json" }, body: b });
      return J({ ok: r.ok }, r.ok ? 200 : 502);
    }
    if (p === "media/publish" && m === "POST") {
      const b = await c.request.json();
      const { m: man, sha } = await getManifest(env);
      const it = man.items.find((x) => x.id === b.id);
      if (!it)
        return J({ ok: false, error: "not found" }, 404);
      it.published = !!b.published;
      it.pubTs = it.published ? (/* @__PURE__ */ new Date()).toISOString() : null;
      if (typeof b.title === "string" && b.title.trim())
        it.title = b.title.trim().slice(0, 120);
      await putManifest(env, man, sha, (it.published ? "publish " : "unpublish ") + it.id);
      return J({ ok: true, item: it });
    }
    return J({ ok: false, error: "unknown" }, 404);
  } catch (e) {
    return J({ ok: false, error: String(e.message || e) }, 500);
  }
}
__name(media, "media");

// ../lib/deploys.js
var ACC = "bb4e7184eb527fd010fdcb596f4d23ff";
var PROJ = { site: "mye-med", panel: "mye-ctl-02372ecdc6cf" };
var J2 = /* @__PURE__ */ __name((o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store" } }), "J");
var cf = /* @__PURE__ */ __name((env, path, init = {}) => fetch("https://api.cloudflare.com/client/v4/accounts/" + ACC + "/pages/projects/" + path, { ...init, headers: { authorization: "Bearer " + env.CF_PAGES_TOKEN, "content-type": "application/json" } }), "cf");
async function deploys(c, p, authOk) {
  if (!authOk)
    return J2({ ok: false }, 401);
  const env = c.env;
  if (!env.CF_PAGES_TOKEN)
    return J2({ ok: false, error: "CF_PAGES_TOKEN not set" }, 503);
  const u = new URL(c.request.url);
  try {
    if (p === "deploy/list") {
      const pr = PROJ[u.searchParams.get("project")];
      if (!pr)
        return J2({ ok: false, error: "project" }, 400);
      const r = await cf(env, pr + "/deployments?per_page=25");
      const j = await r.json();
      if (!j.success)
        return J2({ ok: false, error: j.errors && j.errors[0] && j.errors[0].message || "HTTP " + r.status }, 502);
      const prod = j.result.find((x) => x.environment === "production");
      return J2({ ok: true, items: j.result.map((x) => ({ id: x.id, short: x.id.slice(0, 8), env: x.environment, at: x.created_on, branch: x.deployment_trigger && x.deployment_trigger.metadata && x.deployment_trigger.metadata.branch || "", ok: !!(x.latest_stage && x.latest_stage.status === "success"), url: x.url, current: !!(prod && prod.id === x.id && x.environment === "production") })) });
    }
    if (p === "deploy/rollback" && c.request.method === "POST") {
      const b = await c.request.json();
      const pr = PROJ[b.project];
      if (!pr || !/^[0-9a-f-]{36}$/.test(b.id || ""))
        return J2({ ok: false, error: "bad request" }, 400);
      const g = await (await cf(env, pr + "/deployments/" + b.id)).json();
      if (!g.success || g.result.environment !== "production")
        return J2({ ok: false, error: "only production deployments can be rolled back to" }, 400);
      const r = await cf(env, pr + "/deployments/" + b.id + "/rollback", { method: "POST" });
      const j = await r.json();
      if (!j.success)
        return J2({ ok: false, error: j.errors && j.errors[0] && j.errors[0].message || "HTTP " + r.status }, 502);
      return J2({ ok: true, id: j.result.id, short: j.result.id.slice(0, 8) });
    }
    return J2({ ok: false, error: "unknown" }, 404);
  } catch (e) {
    return J2({ ok: false, error: String(e.message || e) }, 500);
  }
}
__name(deploys, "deploys");

// ../lib/ghadmin.js
var REPO2 = "mye-svg/mye-med";
var MEDIA = "mye-svg/mye-med-media";
var LOCK = ["content-v1", "prophets-v1", "masters-2026-11-26"];
var J3 = /* @__PURE__ */ __name((o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store" } }), "J");
var H = /* @__PURE__ */ __name((t) => ({ authorization: "Bearer " + t, "user-agent": "mye-ctl", "accept": "application/vnd.github+json" }), "H");
var gh2 = /* @__PURE__ */ __name((t, url, init = {}) => fetch(url.startsWith("http") ? url : "https://api.github.com" + url, { ...init, headers: { ...H(t), ...init.headers || {} } }), "gh");
var locked = /* @__PURE__ */ __name((tag) => LOCK.includes(String(tag || "").toLowerCase()), "locked");
var utf = /* @__PURE__ */ __name((s) => btoa(unescape(encodeURIComponent(s))), "utf");
var unutf = /* @__PURE__ */ __name((b) => decodeURIComponent(escape(atob(b.replace(/\n/g, "")))), "unutf");
var DL = "https://github.com/mye-svg/mye-med/releases/download/";
async function allReleases(t) {
  let out3 = [];
  for (let pg = 1; pg <= 5; pg++) {
    const r = await gh2(t, "/repos/" + REPO2 + "/releases?per_page=100&page=" + pg);
    if (!r.ok)
      throw new Error("GitHub releases " + r.status);
    const j = await r.json();
    out3 = out3.concat(j);
    if (j.length < 100)
      break;
  }
  return out3;
}
__name(allReleases, "allReleases");
async function getCfg(t) {
  const r = await gh2(t, "/repos/" + MEDIA + "/contents/config/version.json");
  if (r.status === 404)
    return { v: null, sha: null };
  if (!r.ok)
    throw new Error("GitHub " + r.status);
  const j = await r.json();
  return { v: JSON.parse(unutf(j.content)), sha: j.sha };
}
__name(getCfg, "getCfg");
async function putFile(t, path, obj, sha, msg) {
  const b = { message: msg, content: utf(JSON.stringify(obj, null, 1)) };
  if (sha)
    b.sha = sha;
  const r = await gh2(t, "/repos/" + MEDIA + "/contents/" + path, { method: "PUT", body: JSON.stringify(b) });
  if (!r.ok)
    throw new Error("write " + path + " " + r.status);
}
__name(putFile, "putFile");
async function urlOk(u) {
  try {
    let r = await fetch(u, { method: "HEAD", redirect: "follow" });
    if (r.status === 405 || r.status === 403)
      r = await fetch(u, { method: "GET", redirect: "follow", headers: { range: "bytes=0-0" } });
    return r.status === 200 || r.status === 206;
  } catch (e) {
    return false;
  }
}
__name(urlOk, "urlOk");
async function ghadmin(c, p, authOk) {
  if (!authOk)
    return J3({ ok: false }, 401);
  const env = c.env, m = c.request.method;
  const TM = env.GH_MEDIA_TOKEN, TR = env.GH_REL_TOKEN;
  try {
    if (p === "ver/get") {
      if (!TM)
        return J3({ ok: false, error: "GH_MEDIA_TOKEN missing" }, 503);
      let eff = null;
      try {
        eff = await (await fetch("https://mye-med.pages.dev/version.json?x=" + Date.now(), { cache: "no-store" })).json();
      } catch (e) {
      }
      const { v } = await getCfg(TM);
      let prev = null;
      try {
        const r = await gh2(TM, "/repos/" + MEDIA + "/contents/config/version.prev.json");
        if (r.ok)
          prev = JSON.parse(unutf((await r.json()).content));
      } catch (e) {
      }
      return J3({ ok: true, effective: eff, override: v, prev });
    }
    if (p === "ver/set" && m === "POST") {
      if (!TM)
        return J3({ ok: false, error: "GH_MEDIA_TOKEN missing" }, 503);
      const b = await c.request.json();
      const nv = {};
      const rx = /^\d{1,3}\.\d{1,3}\.\d{1,3}$/;
      if (!rx.test(b.version || ""))
        return J3({ ok: false, error: "\u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062E\u0629 \u0644\u0627\u0632\u0645 \u064A\u0643\u0648\u0646 \u0632\u064A 9.0.16" }, 400);
      if (b.winver && !rx.test(b.winver))
        return J3({ ok: false, error: "\u0631\u0642\u0645 \u0646\u0633\u062E\u0629 \u0648\u064A\u0646\u062F\u0648\u0632 \u063A\u0644\u0637" }, 400);
      for (const k of ["apk", "exe"]) {
        if (!b[k] || !String(b[k]).startsWith(DL))
          return J3({ ok: false, error: "\u0644\u064A\u0646\u0643 " + k + " \u0644\u0627\u0632\u0645 \u064A\u0628\u062F\u0623 \u0628\u0640 " + DL }, 400);
      }
      const checks = await Promise.all([urlOk(b.apk), urlOk(b.exe)]);
      if (!checks[0])
        return J3({ ok: false, error: "\u0644\u064A\u0646\u0643 \u0627\u0644\u0623\u0646\u062F\u0631\u0648\u064A\u062F \u0645\u0634 \u0628\u064A\u0641\u062A\u062D (\u0645\u0634 200). \u0645\u062A\u062D\u0641\u0638\u0634 \u0646\u0633\u062E\u0629 \u0644\u064A\u0646\u0643\u0647\u0627 \u0645\u0643\u0633\u0648\u0631." }, 400);
      if (!checks[1])
        return J3({ ok: false, error: "\u0644\u064A\u0646\u0643 \u0648\u064A\u0646\u062F\u0648\u0632 \u0645\u0634 \u0628\u064A\u0641\u062A\u062D (\u0645\u0634 200)." }, 400);
      nv.version = b.version;
      nv.apk = b.apk;
      nv.exe = b.exe;
      nv.winver = b.winver || b.version;
      nv.ts = (/* @__PURE__ */ new Date()).toISOString();
      const { v, sha } = await getCfg(TM);
      if (v) {
        let ps = null;
        try {
          const r = await gh2(TM, "/repos/" + MEDIA + "/contents/config/version.prev.json");
          if (r.ok)
            ps = (await r.json()).sha;
        } catch (e) {
        }
        await putFile(TM, "config/version.prev.json", v, ps, "prev version");
      }
      await putFile(TM, "config/version.json", nv, sha, "set version " + nv.version);
      return J3({ ok: true, saved: nv });
    }
    if (p === "ver/restore" && m === "POST") {
      const { v, sha } = await getCfg(TM);
      const r = await gh2(TM, "/repos/" + MEDIA + "/contents/config/version.prev.json");
      if (!r.ok)
        return J3({ ok: false, error: "\u0645\u0641\u064A\u0634 \u0646\u0633\u062E\u0629 \u0633\u0627\u0628\u0642\u0629 \u0645\u062D\u0641\u0648\u0638\u0629" }, 404);
      const prev = JSON.parse(unutf((await r.json()).content));
      await putFile(TM, "config/version.json", prev, sha, "restore previous version");
      return J3({ ok: true, restored: prev });
    }
    if (p === "ver/reset" && m === "POST") {
      const { v, sha } = await getCfg(TM);
      if (!sha)
        return J3({ ok: true, already: true });
      const r = await gh2(TM, "/repos/" + MEDIA + "/contents/config/version.json", { method: "DELETE", body: JSON.stringify({ message: "reset to site default", sha }) });
      if (!r.ok)
        return J3({ ok: false, error: "GitHub " + r.status }, 502);
      return J3({ ok: true });
    }
    if (p === "content/overview") {
      const r = await fetch("https://mye-med.pages.dev/content-index.json?x=" + Date.now(), { headers: { "user-agent": "mye-ctl" }, cache: "no-store" });
      if (!r.ok)
        return J3({ ok: false, error: "index " + r.status }, 502);
      const idx = await r.json();
      const out3 = [];
      for (const [id, sv] of Object.entries(idx.subjects || {})) {
        const chs = [];
        for (const [cn, cv] of Object.entries(sv.chapters || {})) {
          const ps = Object.entries(cv.parts || {}).map(([pn, pv]) => ({ n: pn, lessons: (pv.lessons || []).length, q: pv.bank && pv.bank.items || 0, ex: pv.bank && pv.bank.exams || 0 }));
          chs.push({ c: cn, t: cv.title || null, parts: ps });
        }
        out3.push({ id, pg: /^pg/.test(id) || id === "postgrad", chapters: chs });
      }
      return J3({ ok: true, subjects: out3 });
    }
    if (p === "panel/runs" || p === "panel/update") {
      const TA = env.GH_ACT_TOKEN;
      if (!TA)
        return J3({ ok: false, error: "GH_ACT_TOKEN missing" }, 503);
      const base = "/repos/" + MEDIA + "/actions/workflows/panel-deploy.yml/";
      if (p === "panel/update") {
        if (m !== "POST")
          return J3({ ok: false }, 405);
        const r2 = await gh2(TA, base + "dispatches", { method: "POST", body: JSON.stringify({ ref: "main", inputs: { note: "from panel" } }) });
        if (r2.status !== 204)
          return J3({ ok: false, error: "GitHub " + r2.status }, 502);
        return J3({ ok: true });
      }
      const r = await gh2(TA, base + "runs?per_page=5");
      if (!r.ok)
        return J3({ ok: false, error: "GitHub " + r.status }, 502);
      const j = await r.json();
      let src = null;
      try {
        const f = await gh2(TA, "/repos/" + MEDIA + "/commits?path=panel-src&per_page=1");
        if (f.ok) {
          const c2 = (await f.json())[0];
          if (c2)
            src = { sha: c2.sha.slice(0, 7), date: c2.commit.committer.date, msg: c2.commit.message };
        }
      } catch (e) {
      }
      return J3({ ok: true, src, runs: (j.workflow_runs || []).map((x) => ({ id: x.id, status: x.status, conclusion: x.conclusion, created: x.created_at, url: x.html_url })) });
    }
    if (p === "build/run" || p === "build/runs") {
      const TA = env.GH_ACT_TOKEN;
      if (!TA)
        return J3({ ok: false, error: "GH_ACT_TOKEN missing" }, 503);
      const BUILD_REPO = "mye-svg/mye-med-source";
      const BUILD_BRANCH = "build";
      const ghRaw = (u, init = {}) => fetch("https://api.github.com" + u, { ...init, headers: { authorization: "Bearer " + TA, "user-agent": "mye-ctl", accept: "application/vnd.github+json", ...(init.headers || {}) } });
      const readJsonFile = async (path) => {
        const r = await ghRaw("/repos/" + BUILD_REPO + "/contents/" + path + "?ref=" + BUILD_BRANCH);
        if (r.status === 404) return { sha: null, data: null };
        if (!r.ok) throw new Error("GitHub " + r.status);
        const j2 = await r.json();
        let txt = "";
        try { txt = decodeURIComponent(escape(atob((j2.content || "").replace(/\n/g, "")))); } catch (e) { txt = atob((j2.content || "").replace(/\n/g, "")); }
        let data = null;
        try { data = JSON.parse(txt); } catch (e) {}
        return { sha: j2.sha, data };
      };
      const writeJsonFile = async (path, obj, msg) => {
        const cur = await readJsonFile(path);
        const body = { message: msg, content: btoa(unescape(encodeURIComponent(JSON.stringify(obj, null, 1)))), branch: BUILD_BRANCH };
        if (cur.sha) body.sha = cur.sha;
        const r = await ghRaw("/repos/" + BUILD_REPO + "/contents/" + path, { method: "PUT", body: JSON.stringify(body) });
        if (!r.ok) { let t = ""; try { t = (await r.text()).slice(0, 200); } catch (e) {} throw new Error("GitHub " + r.status + " " + t); }
        return r.json();
      };
      if (p === "build/run") {
        if (m !== "POST") return J3({ ok: false }, 405);
        let b = {};
        try { b = await c.request.json(); } catch (e) { b = {}; }
        if (b.target !== "windows") return J3({ ok: false, error: "\u0627\u0644\u0623\u0646\u062f\u0631\u0648\u064a\u062f \u0628\u064a\u062a\u0628\u0646\u0649 \u0645\u062d\u0644\u064a\u064b\u0627\u060c \u0627\u0644\u0632\u0631 \u0644\u0644\u0648\u064a\u0646\u062f\u0648\u0632 \u0628\u0633" }, 400);
        if (b.confirm !== true) return J3({ ok: false, error: "\u0644\u0627\u0632\u0645 \u062a\u0623\u0643\u064a\u062f \u0635\u0631\u064a\u062d" }, 400);
        if (!/^\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(b.version || "")) return J3({ ok: false, error: "\u0631\u0642\u0645 \u0627\u0644\u0646\u0633\u062e\u0629 \u0644\u0627\u0632\u0645 \u064a\u0643\u0648\u0646 \u0632\u064a 9.0.66" }, 400);
        try {
          const req = { version: b.version, release: b.release === true, at: (new Date()).toISOString(), by: "panel" };
          await writeJsonFile("desktop/ci/build-request.json", req, "build request " + req.version);
          return J3({ ok: true, target: "windows", version: req.version, release: req.release, how: "push" });
        } catch (e) {
          return J3({ ok: false, error: String(e.message || e) }, 502);
        }
      }
      try {
        const both = await Promise.all([readJsonFile("desktop/ci/build-status.json"), readJsonFile("desktop/ci/last-run.json")]);
        const st = both[0].data || {};
        const lr = both[1].data || {};
        const rows = [];
        if (st.status) rows.push({ id: st.run_id || "", status: st.status === "running" ? "in_progress" : "completed", conclusion: st.status === "running" ? null : (st.result || "unknown"), created: st.at_utc || "", title: "v" + (st.version || "?"), url: st.run_url || "" });
        if (lr.at_utc && String(lr.run_id) !== String(st.run_id)) rows.push({ id: lr.run_id || "", status: "completed", conclusion: lr.job_status === "success" ? "success" : (lr.job_status || "unknown"), created: lr.at_utc, title: "v" + (lr.version || "?"), url: lr.run_url || "" });
        return J3({ ok: true, runs: { windows: rows }, files: lr.files || [], checks: lr.checks || {} });
      } catch (e) {
        return J3({ ok: false, error: String(e.message || e) }, 502);
      }
    }
    if (p === "ios/check") {
      const S = "https://mye-med.pages.dev/";
      const out3 = [];
      const add = /* @__PURE__ */ __name((n, ok, d) => out3.push({ n, ok, d }), "add");
      try {
        const r = await fetch(S + "?x=" + Date.now(), { cache: "no-store" });
        const h = await r.text();
        add("\u0627\u0644\u0635\u0641\u062D\u0629 \u0628\u062A\u0641\u062A\u062D (HTTPS)", r.ok, "HTTP " + r.status);
        add("\u0623\u064A\u0642\u0648\u0646\u0629 \u0627\u0644\u0622\u064A\u0641\u0648\u0646 (apple-touch-icon)", /rel="apple-touch-icon"/.test(h), "");
        add("\u0648\u0636\u0639 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0627\u0644\u0643\u0627\u0645\u0644 (apple-mobile-web-app-capable)", /apple-mobile-web-app-capable/.test(h), "");
      } catch (e) {
        add("\u0627\u0644\u0635\u0641\u062D\u0629 \u0628\u062A\u0641\u062A\u062D", false, String(e.message || e));
      }
      try {
        const r = await fetch(S + "site.webmanifest", { cache: "no-store" });
        const j = await r.json();
        add("manifest", r.ok && j.display === "standalone", "display=" + j.display + "\u060C \u0623\u064A\u0642\u0648\u0646\u0627\u062A " + (j.icons || []).length);
      } catch (e) {
        add("manifest", false, String(e.message || e));
      }
      try {
        const r = await fetch(S + "sw.js", { cache: "no-store" });
        add("service worker (\u0634\u063A\u0644 \u0623\u0648\u0641\u0644\u0627\u064A\u0646 \u0648\u062A\u062D\u062F\u064A\u062B \u062A\u0644\u0642\u0627\u0626\u064A)", r.ok, "HTTP " + r.status);
      } catch (e) {
        add("service worker", false, String(e.message || e));
      }
      try {
        const r = await fetch(S + "icon-192.png", { method: "HEAD" });
        add("\u0645\u0644\u0641 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629", r.ok, "HTTP " + r.status);
      } catch (e) {
        add("\u0645\u0644\u0641 \u0627\u0644\u0623\u064A\u0642\u0648\u0646\u0629", false, String(e.message || e));
      }
      let build = null;
      try {
        build = (await (await fetch(S + "build.json?x=" + Date.now(), { cache: "no-store" })).json()).build;
      } catch (e) {
      }
      return J3({ ok: true, checks: out3, build, url: S });
    }
    if (p === "gh/list") {
      if (!TR)
        return J3({ ok: false, error: "GH_REL_TOKEN missing on this project" }, 503);
      const rel = (await allReleases(TR)).map((x) => ({ id: x.id, tag: x.tag_name, name: x.name || x.tag_name, draft: x.draft, pre: x.prerelease, locked: locked(x.tag_name), assets: (x.assets || []).map((a) => ({ id: a.id, name: a.name, size: a.size })) }));
      let media2 = [];
      if (TM) {
        const r = await gh2(TM, "/repos/" + MEDIA + "/contents/media");
        if (r.ok)
          media2 = (await r.json()).map((f) => ({ id: f.name, name: f.name, size: f.size }));
      }
      return J3({ ok: true, locks: LOCK, releases: rel, media: media2 });
    }
    if (p === "gh/delete" && m === "POST") {
      const b = await c.request.json();
      const dry = !!b.dry;
      if (b.kind === "asset" || b.kind === "release") {
        if (!TR)
          return J3({ ok: false, error: "GH_REL_TOKEN missing" }, 503);
        const rels = await allReleases(TR);
        let tag = null, what = null, expect = null, detail = null;
        if (b.kind === "asset") {
          for (const r2 of rels) {
            const a = (r2.assets || []).find((x) => String(x.id) === String(b.id));
            if (a) {
              tag = r2.tag_name;
              what = { type: "\u0645\u0644\u0641 \u0641\u064A release", name: a.name, size: a.size, release: tag };
              expect = a.name;
            }
          }
        } else {
          const r2 = rels.find((x) => String(x.id) === String(b.id));
          if (r2) {
            tag = r2.tag_name;
            what = { type: "release \u0643\u0627\u0645\u0644", name: tag, assets: (r2.assets || []).length, release: tag, files: (r2.assets || []).map((a) => a.name) };
            expect = tag;
          }
        }
        if (!what || !tag)
          return J3({ ok: false, error: "\u0645\u0634 \u0644\u0627\u0642\u064A \u0627\u0644\u0639\u0646\u0635\u0631 \u062F\u0647 (\u0645\u0645\u0643\u0646 \u0627\u062A\u0645\u0633\u062D). \u062D\u062F\u0651\u062B \u0627\u0644\u0642\u0627\u0626\u0645\u0629." }, 404);
        if (locked(tag))
          return J3({ ok: false, locked: true, error: '\u{1F512} \u0645\u0645\u0646\u0648\u0639: \u0627\u0644\u0640 release "' + tag + '" \u0645\u062D\u0645\u064A (\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u062A\u0637\u0628\u064A\u0642). \u0627\u0644\u0632\u0631\u0627\u0631 \u0645\u0634 \u0647\u064A\u0645\u0633\u062D\u0647.' }, 403);
        if (dry)
          return J3({ ok: true, dry: true, what, confirm_text: expect });
        if (String(b.confirm || "") !== expect)
          return J3({ ok: false, error: "\u0627\u0643\u062A\u0628 \u0627\u0644\u0627\u0633\u0645 \u0628\u0627\u0644\u0638\u0628\u0637 \u0644\u0644\u062A\u0623\u0643\u064A\u062F: " + expect }, 400);
        const url = b.kind === "asset" ? "/repos/" + REPO2 + "/releases/assets/" + encodeURIComponent(b.id) : "/repos/" + REPO2 + "/releases/" + encodeURIComponent(b.id);
        const r = await gh2(TR, url, { method: "DELETE" });
        if (r.status !== 204)
          return J3({ ok: false, error: "GitHub " + r.status }, 502);
        return J3({ ok: true, deleted: what });
      }
      if (b.kind === "media") {
        if (!TM)
          return J3({ ok: false, error: "GH_MEDIA_TOKEN missing" }, 503);
        const name = String(b.id || "");
        if (!/^[a-z0-9]+\.(jpg|png|webp|gif|mp4|webm)$/.test(name))
          return J3({ ok: false, error: "\u0627\u0633\u0645 \u0645\u0644\u0641 \u063A\u0644\u0637" }, 400);
        const fr = await gh2(TM, "/repos/" + MEDIA + "/contents/media/" + name);
        if (!fr.ok)
          return J3({ ok: false, error: "\u0627\u0644\u0645\u0644\u0641 \u0645\u0634 \u0645\u0648\u062C\u0648\u062F" }, 404);
        const f = await fr.json();
        const what = { type: "\u0645\u0644\u0641 \u0648\u0633\u0627\u0626\u0637 (\u0631\u064A\u0628\u0648 \u062E\u0627\u0635) \u0648\u064A\u062A\u0634\u0627\u0644 \u0645\u0646 \u0627\u0644\u0645\u0646\u0634\u0648\u0631 \u0643\u0645\u0627\u0646", name, size: f.size };
        if (dry)
          return J3({ ok: true, dry: true, what, confirm_text: name });
        if (String(b.confirm || "") !== name)
          return J3({ ok: false, error: "\u0627\u0643\u062A\u0628 \u0627\u0644\u0627\u0633\u0645 \u0628\u0627\u0644\u0638\u0628\u0637 \u0644\u0644\u062A\u0623\u0643\u064A\u062F: " + name }, 400);
        const mr = await gh2(TM, "/repos/" + MEDIA + "/contents/manifest.json");
        if (mr.ok) {
          const mj = await mr.json();
          const man = JSON.parse(unutf(mj.content));
          const n0 = man.items.length;
          man.items = man.items.filter((x) => x.file !== "media/" + name);
          if (man.items.length !== n0)
            await putFile(TM, "manifest.json", man, mj.sha, "remove " + name);
        }
        const d = await gh2(TM, "/repos/" + MEDIA + "/contents/media/" + name, { method: "DELETE", body: JSON.stringify({ message: "delete " + name, sha: f.sha }) });
        if (!d.ok)
          return J3({ ok: false, error: "GitHub " + d.status }, 502);
        return J3({ ok: true, deleted: what });
      }
      return J3({ ok: false, error: "kind \u063A\u0644\u0637" }, 400);
    }
    return J3({ ok: false, error: "unknown" }, 404);
  } catch (e) {
    return J3({ ok: false, error: String(e.message || e) }, 500);
  }
}
__name(ghadmin, "ghadmin");

// ../lib/logs.js
var ACC2 = "bb4e7184eb527fd010fdcb596f4d23ff";
var J4 = /* @__PURE__ */ __name((o, s) => new Response(JSON.stringify(o), { status: s || 200, headers: { "content-type": "application/json", "cache-control": "no-store" } }), "J");
async function logs(c, p, authOk) {
  if (!authOk)
    return J4({ ok: false, error: "unauthorized" }, 401);
  const tok = c.env.CF_LOGS_TOKEN;
  if (!tok)
    return J4({ ok: false, error: "\u0645\u0641\u062A\u0627\u062D \u0627\u0644\u0644\u0648\u062C\u0627\u062A \u0645\u0634 \u0645\u062A\u062E\u0632\u0646 \u0641\u064A \u0627\u0644\u0644\u0648\u062D\u0629" });
  let b = {};
  try {
    b = await c.request.json();
  } catch (e) {
  }
  const mins = Math.min(1440, Math.max(5, +b.minutes || 60)), limit = Math.min(100, Math.max(1, +b.limit || 30));
  const now = Date.now();
  const filters = [{ key: "$metadata.service", operation: "eq", type: "string", value: "medmaster-bot" }];
  if (b.level && ["error", "warn", "info", "log"].includes(b.level))
    filters.push({ key: "$metadata.level", operation: "eq", type: "string", value: b.level });
  const q = String(b.q || "").trim().slice(0, 100);
  if (q)
    filters.push({ key: "$metadata.message", operation: "includes", type: "string", value: q });
  const body = { queryId: "mye-panel", timeframe: { from: now - mins * 6e4, to: now }, view: "events", limit, parameters: { filters, calculations: [], orderBy: { value: "timestamp", order: "desc" } } };
  let r, j;
  try {
    r = await fetch("https://api.cloudflare.com/client/v4/accounts/" + ACC2 + "/workers/observability/telemetry/query", { method: "POST", headers: { authorization: "Bearer " + tok, "content-type": "application/json" }, body: JSON.stringify(body) });
    j = await r.json();
  } catch (e) {
    return J4({ ok: false, error: "\u062A\u0639\u0630\u0651\u0631 \u0627\u0644\u0627\u062A\u0635\u0627\u0644 \u0628\u0640 Cloudflare" });
  }
  if (!r.ok || !j.success)
    return J4({ ok: false, error: "Cloudflare: " + (j.errors && j.errors[0] && j.errors[0].message || "HTTP " + r.status) });
  const ev = ((j.result || {}).events || {}).events || [];
  const rows = ev.map((e) => {
    const m = e["$metadata"] || {};
    let src = e.source;
    let msg = m.message || "";
    if (src && typeof src === "object") {
      msg = src.message || msg;
    } else if (typeof src === "string" && src)
      msg = msg || src;
    return { t: e.timestamp, level: m.level || "", origin: m.origin || "", trigger: m.trigger || "", msg: String(msg).slice(0, 400), req: (m.requestId || "").slice(0, 8) };
  });
  return J4({ ok: true, count: rows.length, minutes: mins, rows });
}
__name(logs, "logs");

// ../lib/ops.js
var ACC3 = "bb4e7184eb527fd010fdcb596f4d23ff";
var REPO3 = "mye-svg/mye-med-media";
var J5 = /* @__PURE__ */ __name((o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } }), "J");
var LIMIT = 1e5;
var b642 = /* @__PURE__ */ __name((s) => {
  const u = new TextEncoder().encode(s);
  let x = "";
  for (const c of u)
    x += String.fromCharCode(c);
  return btoa(x);
}, "b64");
var gh3 = /* @__PURE__ */ __name((env, path, init = {}) => fetch("https://api.github.com/repos/" + REPO3 + "/contents/" + path, { ...init, headers: { authorization: "Bearer " + env.GH_MEDIA_TOKEN, "user-agent": "mye-med-ops", "accept": "application/vnd.github+json", "content-type": "application/json" } }), "gh");
async function putFile2(env, path, text, msg) {
  let sha;
  const ex = await gh3(env, path);
  if (ex.ok) {
    const j = await ex.json();
    sha = j.sha;
  }
  const r = await gh3(env, path, { method: "PUT", body: JSON.stringify({ message: msg, content: b642(text), ...sha ? { sha } : {} }) });
  if (!r.ok)
    throw new Error("github " + r.status);
  return true;
}
__name(putFile2, "putFile");
async function usage(env) {
  const now = /* @__PURE__ */ new Date();
  const d0 = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const q = "query($a:String!,$s:Time!,$e:Time!){viewer{accounts(filter:{accountTag:$a}){pagesFunctionsInvocationsAdaptiveGroups(limit:1000,filter:{datetime_geq:$s,datetime_leq:$e}){sum{requests}dimensions{status}}}}}";
  let err = "";
  for (const t of [env.CF_LOGS_TOKEN, env.CF_PAGES_TOKEN]) {
    if (!t)
      continue;
    try {
      const r = await fetch("https://api.cloudflare.com/client/v4/graphql", { method: "POST", headers: { authorization: "Bearer " + t, "content-type": "application/json" }, body: JSON.stringify({ query: q, variables: { a: ACC3, s: d0.toISOString(), e: now.toISOString() } }) });
      const j = await r.json();
      if (j.errors && j.errors.length) {
        err = String(j.errors[0].message || "graphql");
        continue;
      }
      const rows = (((j.data || {}).viewer || {}).accounts || [{}])[0].pagesFunctionsInvocationsAdaptiveGroups || [];
      const by = {};
      let total = 0;
      for (const x of rows) {
        const n = x.sum && x.sum.requests || 0;
        by[x.dimensions.status] = (by[x.dimensions.status] || 0) + n;
        total += n;
      }
      const reset = new Date(d0.getTime() + 864e5);
      return { ok: true, total, limit: LIMIT, pct: Math.round(total / LIMIT * 1e3) / 10, by, since: d0.toISOString(), reset_utc: reset.toISOString(), reset_cairo: "02:00 \u0635" };
    } catch (e) {
      err = String(e.message || e);
    }
  }
  return { ok: false, error: err || "no analytics token (needs Account Analytics: Read)" };
}
__name(usage, "usage");
async function ops(c, p, authOk) {
  if (!authOk)
    return J5({ ok: false }, 401);
  const env = c.env, m = c.request.method;
  try {
    if (p === "ops/usage" && m === "GET") {
      const u = await usage(env);
      return J5(u, u.ok ? 200 : 502);
    }
    if (!env.GH_MEDIA_TOKEN)
      return J5({ ok: false, error: "no storage token" }, 503);
    const og = c.request.headers.get("origin"), self = new URL(c.request.url).origin;
    if (m === "POST" && og && og !== self)
      return J5({ ok: false, error: "origin" }, 403);
    if (p === "ops/backup" && m === "POST") {
      const files = ["content-index.json", "version.json", "whatsnew.json", "data/prophets.json"];
      const snap = { at: (/* @__PURE__ */ new Date()).toISOString(), files: {} };
      for (const f of files) {
        const r = await fetch("https://mye-med.pages.dev/" + f, { headers: { origin: "https://localhost" } });
        snap.files[f] = r.ok ? await r.text() : { error: r.status };
      }
      const id = snap.at.replace(/[:.]/g, "-");
      await putFile2(env, "config/backups/" + id + ".json", JSON.stringify(snap), "backup " + id);
      return J5({ ok: true, id, bytes: JSON.stringify(snap).length });
    }
    if (p === "ops/backups" && m === "GET") {
      const r = await gh3(env, "config/backups");
      if (r.status === 404)
        return J5({ ok: true, items: [] });
      const j = await r.json();
      return J5({ ok: true, items: j.map((x) => ({ name: x.name, size: x.size })).sort((a, b) => a.name < b.name ? 1 : -1).slice(0, 30) });
    }
    if (p === "ops/lesson-request" && m === "POST") {
      let b = {};
      try {
        b = await c.request.json();
      } catch (e) {
        return J5({ ok: false, error: "json" }, 400);
      }
      const kind = String(b.kind || ""), phase = String(b.phase || "preview");
      if (!["add", "delete"].includes(kind) || !["preview", "execute"].includes(phase))
        return J5({ ok: false, error: "bad request" }, 400);
      const part = String(b.part || "").replace(/[^A-Za-z0-9._-]/g, "").slice(0, 80), lesson = String(b.lesson || "").replace(/[^A-Za-z0-9._ -]/g, "").slice(0, 80);
      if (!part)
        return J5({ ok: false, error: "part required" }, 400);
      if (kind === "delete" && !lesson)
        return J5({ ok: false, error: "lesson required" }, 400);
      const id = Date.now().toString(36) + "-" + crypto.randomUUID().slice(0, 6);
      const rec = { id, kind, phase, part, lesson, note: String(b.note || "").slice(0, 200), status: "pending", needs_backup: true, ts: (/* @__PURE__ */ new Date()).toISOString() };
      await putFile2(env, "config/ops/requests/" + id + ".json", JSON.stringify(rec), "lesson request " + id);
      return J5({ ok: true, id, note: "queued only; nothing is changed until the operator runs it after a backup and preview" });
    }
    if (p === "ops/lesson-requests" && m === "GET") {
      const r = await gh3(env, "config/ops/requests");
      if (r.status === 404)
        return J5({ ok: true, items: [] });
      const j = await r.json();
      return J5({ ok: true, items: j.map((x) => x.name).sort().reverse().slice(0, 30) });
    }
    return J5({ ok: false, error: "unknown" }, 404);
  } catch (e) {
    return J5({ ok: false, error: String(e.message || e) }, 500);
  }
}
__name(ops, "ops");

// ../lib/ctlsig.js
var enc = new TextEncoder();
var SITE = "https://mye-med.pages.dev";
function b64u(u) {
  let s = "";
  for (const x of u)
    s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
__name(b64u, "b64u");
async function ctlGet(env, path, accept) {
  const k = env && env.AUDIT_PROXY_KEY;
  if (!k)
    return new Response(JSON.stringify({ ok: false, error: "AUDIT_PROXY_KEY missing" }), { status: 503, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  const site = env && env.CTL_SITE || SITE;
  const ts = String(Date.now());
  const key = await crypto.subtle.importKey("raw", enc.encode(k), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = b64u(new Uint8Array(await crypto.subtle.sign("HMAC", key, enc.encode(ts + "\n" + path))));
  return fetch(site + path, { method: "GET", headers: { "x-ctl-ts": ts, "x-ctl-sig": sig, accept: accept || "*/*" } });
}
__name(ctlGet, "ctlGet");

// api/[[path]].js
var W2 = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
var RW = "https://mye-drug-reports.mye-med.workers.dev/admin/";
async function onRequest(c) {
  const u = new URL(c.request.url);
  const p = (c.params.path || []).join("/");
  if (p.startsWith("reports/")) {
    const ck0 = c.request.headers.get("cookie") || "";
    const a = await fetch(W2 + "cfg", { headers: { cookie: ck0 } });
    if (!a.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const r2 = await fetch(RW + p.slice(8), { method: c.request.method, headers: { "x-admin-key": c.env.REPORTS_KEY, "content-type": "application/json" }, body: ["GET", "HEAD"].includes(c.request.method) ? void 0 : await c.request.text() });
    return new Response(r2.body, { status: r2.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p === "paymail") {
    const ckm = c.request.headers.get("cookie") || "";
    const am = await fetch(W2 + "cfg", { headers: { cookie: ckm } });
    if (!am.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    let bm;
    try {
      bm = await c.request.json();
    } catch (e) {
      return new Response('{"ok":false,"error":"bad"}', { status: 400, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    }
    const rm = await fetch("https://mye-med-auth.mye-med.workers.dev/api/admin/codeemail", { method: "POST", headers: { "content-type": "application/json", "x-admin-key": c.env.CODEMAIL_KEY || "" }, body: JSON.stringify({ email: bm.email, code: bm.code, plan: bm.plan, days: bm.days }) });
    return new Response(rm.body, { status: rm.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p.startsWith("media/")) {
    const a = await fetch(W2 + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return media(c, p, a.ok);
  }
  if (p.startsWith("ver/") || p.startsWith("gh/") || p.startsWith("ios/") || p.startsWith("content/") || p.startsWith("panel/") || p.startsWith("build/")) {
    const a = await fetch(W2 + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return ghadmin(c, p, a.ok);
  }
  if (p.startsWith("logs/")) {
    const a = await fetch(W2 + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return logs(c, p, a.ok);
  }
  if (p.startsWith("ops/")) {
    const a = await fetch(W2 + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return ops(c, p, a.ok);
  }
  if (p.startsWith("deploy/")) {
    const a = await fetch(W2 + "cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return deploys(c, p, a.ok);
  }
  if (p === "cidx") {
    const ckc = c.request.headers.get("cookie") || "";
    const ac = await fetch(W2 + "cfg", { headers: { cookie: ckc } });
    if (!ac.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const ci = await fetch("https://mye-med.pages.dev/content-index.json", { headers: { "origin": "https://localhost" } });
    if (!ci.ok)
      return new Response('{"ok":false,"error":"upstream ' + ci.status + '"}', { status: 502, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    return new Response(ci.body, { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p.startsWith("zip/")) {
    const ckz = c.request.headers.get("cookie") || "";
    const az = await fetch(W2 + "cfg", { headers: { cookie: ckz } });
    if (!az.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    let zn = p.slice(4);
    try {
      zn = decodeURIComponent(zn);
    } catch (e) {
    }
    if (!/^[a-z0-9][a-z0-9._-]{1,70}\.zip$/i.test(zn) || zn.indexOf("..") >= 0)
      return new Response('{"ok":false,"error":"bad name"}', { status: 400, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const uz = await ctlGet(c.env, "/ctl-lib/zip/" + encodeURIComponent(zn), "application/zip");
    if (!uz.ok)
      return new Response('{"ok":false,"error":"upstream ' + uz.status + '"}', { status: uz.status === 404 ? 404 : 502, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const zh = new Headers();
    zh.set("content-type", "application/zip");
    zh.set("cache-control", "no-store");
    const zl = uz.headers.get("content-length");
    if (zl)
      zh.set("content-length", zl);
    return new Response(uz.body, { status: 200, headers: zh });
  }
  if (p === "libidx") {
    const ck3 = c.request.headers.get("cookie") || "";
    const a3 = await fetch(W2 + "cfg", { headers: { cookie: ck3 } });
    if (!a3.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const li = await ctlGet(c.env, "/ctl-lib/libidx.json", "application/json");
    if (!li.ok)
      return new Response('{"ok":false,"error":"upstream ' + li.status + '"}', { status: 502, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    return new Response(li.body, { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p.startsWith("dl/")) {
    const ck2 = c.request.headers.get("cookie") || "";
    const a2 = await fetch(W2 + "cfg", { headers: { cookie: ck2 } });
    if (!a2.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    let f = p.slice(3);
    try {
      f = decodeURIComponent(f);
    } catch (e) {
    }
    if (f.indexOf("..") >= 0 || f.indexOf("//") >= 0 || f.indexOf("\\") >= 0 || f.length > 240 || !/\.pdf$/i.test(f))
      return new Response('{"ok":false,"error":"bad path"}', { status: 400, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const full = f.indexOf("packs/") === 0 ? f : "packs/library/" + f;
    const lp = "/ctl-lib/pdf/" + f.replace(/^packs\/library\//, "").split("/").map(encodeURIComponent).join("/");
    const up = await ctlGet(c.env, lp, "application/pdf");
    if (!up.ok)
      return new Response('{"ok":false,"error":"upstream ' + up.status + '"}', { status: up.status === 404 ? 404 : 502, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const nm = f.split("/").pop();
    const oh = new Headers();
    oh.set("content-type", "application/pdf");
    oh.set("content-disposition", 'attachment; filename="' + nm.replace(/[^\w.-]+/g, "_") + '"');
    oh.set("cache-control", "no-store");
    const cl2 = up.headers.get("content-length");
    if (cl2)
      oh.set("content-length", cl2);
    return new Response(up.body, { status: 200, headers: oh });
  }
  if (p === "protect") {
    const ckp = c.request.headers.get("cookie") || "";
    const rp = await fetch(W2 + "cfg", { headers: { cookie: ckp } });
    if (!rp.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const S = "https://mye-med.pages.dev/";
    const REQ = ["mutash", "mpage", "mphifz", "atlasv", "mmCT", "mmWipe", "mmLegal", "mmLegal2", "mmNoDl", "mmPay", "mmProt", "mmSnC", "mmSnL", "mmLibS", "intLoad", "mmA11yJs", "mmVidHome", "otpx", "pkbtnx", "mmUsmle"];
    const out3 = { ok: true, at: (/* @__PURE__ */ new Date()).toISOString(), targets: [] };
    try {
      const r2 = await fetch(S + "?x=" + Date.now(), { cache: "no-store" });
      const html = await r2.text();
      const ids = [...html.matchAll(/<script id="([^"]+)"/g)].map((m) => m[1]);
      const miss = REQ.filter((k) => ids.indexOf(k) < 0);
      const csp = r2.headers.get("content-security-policy") || "";
      const xcto = (r2.headers.get("x-content-type-options") || "").toLowerCase();
      const xfo = r2.headers.get("x-frame-options");
      const items = [
        { n: "\u0628\u0644\u0648\u0643\u0627\u062A \u0627\u0644\u062D\u0645\u0627\u064A\u0629 (20)", ok: miss.length === 0, d: miss.length ? "\u0646\u0627\u0642\u0635: " + miss.join(", ") : "\u0643\u0644\u0647\u0627 \u0645\u0648\u062C\u0648\u062F\u0629" },
        { n: "\u0633\u064A\u0627\u0633\u0629 CSP", ok: /object-src 'none'/.test(csp), d: /object-src 'none'/.test(csp) ? "\u0633\u0644\u064A\u0645\u0629" : "\u0645\u0636\u0639\u0651\u0641\u0629 \u0623\u0648 \u0646\u0627\u0642\u0635\u0629" },
        { n: "nosniff", ok: xcto === "nosniff", d: xcto || "\u0645\u0634 \u0645\u0648\u062C\u0648\u062F" },
        { n: "\u0627\u0644\u0625\u0637\u0627\u0631 \u0645\u0641\u062A\u0648\u062D \u0644\u0644\u062A\u0637\u0628\u064A\u0642", ok: !xfo, d: xfo ? "\u0645\u0648\u062C\u0648\u062F: " + xfo : "\u0645\u0641\u064A\u0634 X-Frame-Options (\u062A\u0645\u0627\u0645)" }
      ];
      out3.targets.push({ t: "\u0627\u0644\u0645\u0648\u0642\u0639", items });
    } catch (e) {
      out3.targets.push({ t: "\u0627\u0644\u0645\u0648\u0642\u0639", items: [{ n: "\u0641\u062D\u0635 \u0627\u0644\u0645\u0648\u0642\u0639", ok: false, d: String(e.message || e) }] });
    }
    try {
      const r2 = await fetch(W2 + "health", { headers: { cookie: ckp } });
      const j = r2.ok ? await r2.json() : {};
      const bad = (j.checks || []).filter((x) => x.ok === false);
      out3.targets.push({ t: "\u0627\u0644\u0628\u0648\u062A", items: [{ n: "\u062D\u0627\u0644\u0629 \u0627\u0644\u0628\u0648\u062A", ok: r2.ok && bad.length === 0, d: r2.ok ? bad.length ? "\u0645\u0634\u0627\u0643\u0644: " + bad.map((x) => x.n).join(", ") : (j.checks || []).length + " \u0641\u062D\u0635 \u0633\u0644\u064A\u0645" : "HTTP " + r2.status }] });
    } catch (e) {
      out3.targets.push({ t: "\u0627\u0644\u0628\u0648\u062A", items: [{ n: "\u062D\u0627\u0644\u0629 \u0627\u0644\u0628\u0648\u062A", ok: false, d: String(e.message || e) }] });
    }
    try {
      const v = await (await fetch(S + "version.json?x=" + Date.now(), { cache: "no-store" })).json();
      const rel = await (await fetch("https://api.github.com/repos/mye-svg/mye-med/releases?per_page=40", { headers: { "user-agent": "mye-ctl", "accept": "application/vnd.github+json" } })).json();
      const tags = (rel || []).map((x) => x.tag_name);
      const aTag = "v" + v.version;
      const winTag = "v" + (v.winver || "");
      const aOk = tags.indexOf(aTag) >= 0;
      let dl = 0;
      try {
        const r2 = await fetch(v.apk, { method: "HEAD", redirect: "follow" });
        dl = r2.status;
      } catch (e) {
      }
      out3.targets.push({ t: "\u062A\u0637\u0628\u064A\u0642 \u0623\u0646\u062F\u0631\u0648\u064A\u062F", items: [
        { n: "\u0646\u0633\u062E\u0629 \u0645\u0639\u0644\u0646\u0629", ok: !!v.version, d: v.version + " (\u0643\u0648\u062F " + v.versionCode + ")" },
        { n: "\u0645\u0648\u062C\u0648\u062F\u0629 \u0639\u0644\u0649 GitHub", ok: aOk, d: aOk ? "release " + aTag : "\u0645\u0641\u064A\u0634 release \u0628\u0627\u0644\u0631\u0642\u0645 \u062F\u0647" },
        { n: "\u0644\u064A\u0646\u0643 \u0627\u0644\u062A\u062D\u0645\u064A\u0644", ok: dl >= 200 && dl < 400, d: "HTTP " + dl }
      ] });
      out3.targets.push({ t: "\u062A\u0637\u0628\u064A\u0642 \u0648\u064A\u0646\u062F\u0648\u0632", items: [
        { n: "\u0646\u0633\u062E\u0629 \u0645\u0639\u0644\u0646\u0629", ok: !!v.winver, d: v.winver || "\u0645\u0634 \u0645\u062D\u062F\u062F\u0629" },
        { n: "\u0645\u0648\u062C\u0648\u062F\u0629 \u0639\u0644\u0649 GitHub", ok: tags.indexOf(winTag) >= 0, d: tags.indexOf(winTag) >= 0 ? "release " + winTag : "\u0645\u0641\u064A\u0634 release \u0628\u0627\u0644\u0631\u0642\u0645 \u062F\u0647" }
      ] });
    } catch (e) {
      out3.targets.push({ t: "\u0627\u0644\u062A\u0637\u0628\u064A\u0642\u0627\u062A", items: [{ n: "\u0641\u062D\u0635 \u0627\u0644\u0625\u0635\u062F\u0627\u0631\u0627\u062A", ok: false, d: String(e.message || e) }] });
    }
    return new Response(JSON.stringify(out3), { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p === "status") {
    const cks = c.request.headers.get("cookie") || "";
    const rs = await fetch(W2 + "cfg", { headers: { cookie: cks } });
    if (!rs.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const S = "https://mye-med.pages.dev/";
    const out3 = { ok: true, checks: [], releases: [] };
    const add = /* @__PURE__ */ __name((n, ok, d) => out3.checks.push({ n, ok, d }), "add");
    let ver = null;
    try {
      const t = Date.now();
      const r2 = await fetch(S + "version.json?x=" + t, { cache: "no-store" });
      ver = await r2.json();
      add("\u0627\u0644\u0645\u0648\u0642\u0639 \u0634\u063A\u0627\u0644 (version.json)", r2.ok, "\u0627\u0644\u0625\u0635\u062F\u0627\u0631 " + ver.version + " / \u0648\u064A\u0646\u062F\u0648\u0632 " + ver.winver + " (" + (Date.now() - t) + "ms)");
    } catch (e) {
      add("\u0627\u0644\u0645\u0648\u0642\u0639 \u0634\u063A\u0627\u0644 (version.json)", false, String(e.message || e));
    }
    try {
      const r2 = await fetch(S + "build.json?x=" + Date.now(), { cache: "no-store" });
      const j = await r2.json();
      out3.build = j.build;
      add("\u0631\u0642\u0645 \u0646\u0633\u062E\u0629 \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u062D\u0627\u0644\u064A\u0629", r2.ok, String(j.build));
    } catch (e) {
      add("\u0631\u0642\u0645 \u0646\u0633\u062E\u0629 \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u062D\u0627\u0644\u064A\u0629", false, String(e.message || e));
    }
    try {
      const r2 = await fetch(S + "content-index.json?x=" + Date.now(), { cache: "no-store" });
      const j = await r2.json();
      add("\u0641\u0647\u0631\u0633 \u0627\u0644\u0645\u062D\u062A\u0648\u0649", r2.ok, Object.keys(j.subjects || {}).length + " \u0645\u0627\u062F\u0629/\u0642\u0633\u0645");
    } catch (e) {
      add("\u0641\u0647\u0631\u0633 \u0627\u0644\u0645\u062D\u062A\u0648\u0649", false, String(e.message || e));
    }
    if (ver) {
      for (const [k, u2] of [["\u0644\u064A\u0646\u0643 \u062A\u062D\u0645\u064A\u0644 \u0623\u0646\u062F\u0631\u0648\u064A\u062F", ver.apk], ["\u0644\u064A\u0646\u0643 \u062A\u062D\u0645\u064A\u0644 \u0648\u064A\u0646\u062F\u0648\u0632", ver.exe]]) {
        try {
          const r2 = await fetch(u2, { method: "HEAD", redirect: "follow" });
          add(k, r2.ok, u2.split("/").slice(-2).join("/") + " (" + r2.status + ")");
        } catch (e) {
          add(k, false, String(e.message || e));
        }
      }
    }
    try {
      const r2 = await fetch("https://api.github.com/repos/mye-svg/mye-med/releases?per_page=30", { headers: { "user-agent": "mye-ctl", "accept": "application/vnd.github+json" } });
      if (r2.ok) {
        const j = await r2.json();
        out3.releases = j.map((x) => ({ tag: x.tag_name, n: (x.assets || []).length, mb: Math.round((x.assets || []).reduce((a, b) => a + b.size, 0) / 1048576), url: x.html_url }));
        add("GitHub releases", true, j.length + " release");
      } else
        add("GitHub releases", false, "HTTP " + r2.status + " (\u062D\u062F \u0627\u0644\u0637\u0644\u0628\u0627\u062A \u063A\u0627\u0644\u0628\u064B\u0627\u060C \u062C\u0631\u0651\u0628 \u0628\u0639\u062F \u0634\u0648\u064A\u0629)");
    } catch (e) {
      add("GitHub releases", false, String(e.message || e));
    }
    return new Response(JSON.stringify(out3), { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p === "guide") {
    const ckg = c.request.headers.get("cookie") || "";
    const rg = await fetch(W2 + "cfg", { headers: { cookie: ckg } });
    if (!rg.ok)
      return new Response('{"ok":false}', { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    return new Response(JSON.stringify({ ok: true, sections: guide_default.concat(guide_d_default) }), { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  if (p === "health") {
    const ck1 = c.request.headers.get("cookie") || "";
    const r0 = await fetch(W2 + "health", { headers: { cookie: ck1 } });
    if (!r0.ok)
      return new Response('{"ok":false}', { status: r0.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
    const j = await r0.json();
    try {
      const t = Date.now();
      const r1 = await fetch(RW + "list", { headers: { "x-admin-key": c.env.REPORTS_KEY } });
      const d = await r1.json();
      const e = { n: "drug reports worker", ok: r1.ok && d.ok === true, d: r1.ok ? "pending " + (d.pending || []).length + ", approved " + (d.approved || 0) : "HTTP " + r1.status, ms: Date.now() - t };
      const i = (j.checks || []).findIndex((x) => x.n === "drug reports worker");
      if (i >= 0)
        j.checks[i] = e;
      else
        (j.checks = j.checks || []).push(e);
    } catch (e) {
    }
    return new Response(JSON.stringify(j), { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  const h = new Headers();
  const ct = c.request.headers.get("content-type");
  if (ct)
    h.set("content-type", ct);
  const ck = c.request.headers.get("cookie");
  if (ck)
    h.set("cookie", ck);
  h.set("cf-connecting-ip", c.request.headers.get("cf-connecting-ip") || "");
  const r = await fetch(W2 + p + u.search, { method: c.request.method, headers: h, body: ["GET", "HEAD"].includes(c.request.method) ? void 0 : await c.request.text() });
  const o = new Headers();
  o.set("content-type", r.headers.get("content-type") || "application/json");
  o.set("cache-control", "no-store");
  const sc = r.headers.get("set-cookie");
  if (sc)
    o.set("set-cookie", sc.replace("Path=/admin", "Path=/"));
  return new Response(r.body, { status: r.status, headers: o });
}
__name(onRequest, "onRequest");

// tools-audit/[[path]].js
var W3 = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
async function onRequest2(c) {
  const rq = c.request, u = new URL(rq.url);
  const deny = /* @__PURE__ */ __name(() => new Response(rq.method === "GET" && !u.pathname.includes("/api/") ? '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="font-family:sans-serif;background:#0f1520;color:#e6e6e6;text-align:center;padding:40px" dir="rtl"><h2>\u0633\u062C\u0651\u0644 \u062F\u062E\u0648\u0644 \u0627\u0644\u0644\u0648\u062D\u0629 \u0627\u0644\u0623\u0648\u0644</h2><p><a style="color:#7ab8ff" href="/">\u0627\u0641\u062A\u062D \u0627\u0644\u0644\u0648\u062D\u0629 \u0648\u0627\u062F\u062E\u0644 \u0628\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0627\u0631\u062C\u0639 \u0647\u0646\u0627</a></p>' : '{"error":"signin"}', { status: 401, headers: { "content-type": rq.method === "GET" && !u.pathname.includes("/api/") ? "text/html; charset=utf-8" : "application/json", "cache-control": "no-store" } }), "deny");
  if (!c.env.AUDIT_PROXY_KEY)
    return new Response("not configured", { status: 503 });
  const a = await fetch(W3 + "cfg", { headers: { cookie: rq.headers.get("cookie") || "" } });
  if (!a.ok)
    return deny();
  const h = new Headers({ "x-ctl-auth": c.env.AUDIT_PROXY_KEY, "content-type": rq.headers.get("content-type") || "application/json" });
  const r = await fetch("https://mye-med.pages.dev" + u.pathname + u.search, { method: rq.method, headers: h, body: ["GET", "HEAD"].includes(rq.method) ? void 0 : await rq.text() });
  const o = new Headers(r.headers);
  o.set("cache-control", "no-store");
  o.delete("set-cookie");
  return new Response(r.body, { status: r.status, headers: o });
}
__name(onRequest2, "onRequest");

// ../lib/secaudit_html.js
var secaudit_html_default = `<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>\u0641\u062D\u0635 \u0623\u0645\u0646\u064A \u2014 MYE_N</title>
<style>
  :root{--bg:#0b1220;--card:#121c2e;--line:#22304a;--tx:#e6eefc;--mut:#8fa3c0;--ok:#22c55e;--warn:#f59e0b;--bad:#ef4444;--info:#38bdf8}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--tx);font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;padding:18px}
  .wrap{max-width:1000px;margin:0 auto}
  h1{font-size:22px;margin:0 0 4px}
  .sub{color:var(--mut);font-size:13px;margin-bottom:14px;line-height:1.7}
  .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;margin-bottom:14px}
  button{font-family:inherit;font-size:14px;border:0;border-radius:10px;padding:10px 16px;cursor:pointer;background:#2563eb;color:#fff;font-weight:700}
  button:disabled{opacity:.5;cursor:default}
  button.ghost{background:#1e293b;color:var(--tx);border:1px solid var(--line)}
  .row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
  .phase{font-size:13px;color:var(--mut);margin:10px 0 6px}
  .steps{display:flex;flex-direction:column;gap:6px}
  .step{display:flex;gap:8px;align-items:center;font-size:13px;border:1px solid var(--line);border-radius:10px;padding:8px 10px;background:#0e1728}
  .dot{width:9px;height:9px;border-radius:50%;background:#334155;flex:0 0 auto}
  .dot.run{background:var(--info);animation:p 1s infinite alternate}
  .dot.ok{background:var(--ok)} .dot.bad{background:var(--bad)} .dot.warn{background:var(--warn)}
  @keyframes p{from{opacity:.3}to{opacity:1}}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:right;padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:top;line-height:1.6}
  th{color:var(--mut);font-weight:600;font-size:12px}
  .sev{font-size:11px;padding:2px 8px;border-radius:999px;white-space:nowrap;font-weight:700}
  .sev.critical{background:#7f1d1d;color:#fecaca} .sev.high{background:#7c2d12;color:#fed7aa}
  .sev.medium{background:#78350f;color:#fde68a} .sev.low{background:#1e3a5f;color:#bae6fd}
  .sev.none{background:#14532d;color:#bbf7d0}
  .sum{display:flex;gap:10px;flex-wrap:wrap;margin:6px 0 12px}
  .pill{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:13px;background:#0e1728}
  code{background:#0e1728;border:1px solid var(--line);border-radius:6px;padding:1px 6px;font-size:12px;direction:ltr;display:inline-block}
  .muted{color:var(--mut);font-size:12px}
  .hide{display:none}
.fixbtn{background:#0f766e;color:#fff;border:0;border-radius:8px;padding:5px 10px;font-size:12px;cursor:pointer}.fixbtn.sent{background:#166534}.fixbtn:disabled{opacity:.7;cursor:default}</style>
</head>
<body>
<div class="wrap">
  <h1>\u{1F6E1} \u0641\u062D\u0635 \u0623\u0645\u0646\u064A \u2014 MYE_N</h1>
  <div class="sub">
    \u0628\u064A\u0641\u062D\u0635 \u0627\u0644\u0645\u0648\u0642\u0639 \u0648\u0627\u0644\u0628\u0648\u062A \u0648\u0627\u0644\u0644\u0648\u062D\u0629 \u0632\u064A \u0627\u0644\u0644\u064A \u0641\u064A \u0627\u0644\u0631\u064A\u0644: \u0645\u0641\u0627\u062A\u064A\u062D \u0645\u0643\u0634\u0648\u0641\u0629\u060C \u0635\u0644\u0627\u062D\u064A\u0627\u062A \u0646\u0627\u0642\u0635\u0629\u060C \u062A\u062D\u0648\u064A\u0644 \u0645\u0641\u062A\u0648\u062D\u060C \u0647\u064A\u062F\u0631\u0627\u062A \u0636\u0639\u064A\u0641\u0629\u060C \u062A\u0633\u0631\u064A\u0628 \u0645\u0639\u0644\u0648\u0645\u0627\u062A.<br>
    3 \u0645\u0631\u0627\u062D\u0644: \u0641\u062D\u0635 \u2192 \u062A\u062D\u0642\u0642 (\u064A\u0641\u0631\u0632 \u0627\u0644\u062D\u0642\u064A\u0642\u064A \u0645\u0646 \u0627\u0644\u0625\u0646\u0630\u0627\u0631 \u0627\u0644\u0643\u0627\u0630\u0628) \u2192 \u062A\u0642\u0631\u064A\u0631. \u0627\u0644\u0635\u0641\u062D\u0629 \u062C\u0648\u0647 \u0644\u0648\u062D\u0629 \u0627\u0644\u062A\u062D\u0643\u0645 \u0628\u0633\u060C \u0648\u0645\u0634 \u0645\u062A\u0648\u0635\u0651\u0644\u0629 \u0645\u0646 \u0627\u0644\u0645\u0648\u0642\u0639.
  </div>

  <div class="card">
    <div class="row">
      <button id="run">\u0627\u0628\u062F\u0623 \u0627\u0644\u0641\u062D\u0635</button>
      <button id="copy" class="ghost" disabled>\u0627\u0646\u0633\u062E \u0627\u0644\u062A\u0642\u0631\u064A\u0631</button>
      <span id="clock" class="muted"></span>
    </div>
    <div class="phase" id="ph1">\u0627\u0644\u0645\u0631\u062D\u0644\u0629 1 \u2014 \u0627\u0644\u0641\u062D\u0635</div>
    <div class="steps" id="steps1"></div>
    <div class="phase hide" id="ph2">\u0627\u0644\u0645\u0631\u062D\u0644\u0629 2 \u2014 \u0627\u0644\u062A\u062D\u0642\u0642 (\u0625\u0639\u0627\u062F\u0629 \u062A\u0634\u063A\u064A\u0644 \u0643\u0644 \u0645\u0644\u0627\u062D\u0638\u0629 \u0645\u0631\u0629 \u062A\u0627\u0646\u064A\u0629)</div>
    <div class="steps hide" id="steps2"></div>
    <div class="phase hide" id="ph3">\u0627\u0644\u0645\u0631\u062D\u0644\u0629 3 \u2014 \u0627\u0644\u062A\u0642\u0631\u064A\u0631</div>
  </div>

  <div class="card hide" id="out">
    <div class="sum" id="sum"></div>
    <table>
      <thead><tr><th>\u0627\u0644\u0628\u0646\u062F</th><th>\u0627\u0644\u062E\u0637\u0648\u0631\u0629</th><th>\u0627\u0644\u0646\u062A\u064A\u062C\u0629</th><th>\u0627\u0644\u0625\u062B\u0628\u0627\u062A</th><th>\u0627\u0644\u0625\u0635\u0644\u0627\u062D</th><th>\u0635\u0644\u0651\u062D</th></tr></thead>
      <tbody id="tbody"></tbody>
    </table>
  </div>
</div>

<script>
(function(){
  "use strict";
  var SITE_URL = "https://mye-med.pages.dev";
      var SITE  = SITE_URL;
  var AUTH  = "https://mye-med-auth.mye-med.workers.dev";
  var PANEL = location.origin;
  var offSite = false;

  var SECRET_PATTERNS = [
    [/AIza[0-9A-Za-z_\\-]{30,}/g, "\u0645\u0641\u062A\u0627\u062D Google"],
    [/sk-[A-Za-z0-9]{20,}/g, "\u0645\u0641\u062A\u0627\u062D OpenAI/Stripe"],
    [/ghp_[A-Za-z0-9]{20,}/g, "\u062A\u0648\u0643\u0646 GitHub"],
    [/AKIA[0-9A-Z]{16}/g, "\u0645\u0641\u062A\u0627\u062D AWS"],
    [/-----BEGIN [A-Z ]*PRIVATE KEY-----/g, "\u0645\u0641\u062A\u0627\u062D \u062E\u0627\u0635"],
    [/eyJ[A-Za-z0-9_\\-]{10,}\\.[A-Za-z0-9_\\-]{10,}\\.[A-Za-z0-9_\\-]{5,}/g, "JWT"],
    [/(?:password|passwd|secret)\\s*[:=]\\s*["'][^"']{8,}["']/gi, "\u0643\u0644\u0645\u0629 \u0633\u0631 \u0641\u064A \u0627\u0644\u0643\u0648\u062F"]
  ];

  function txt(r){ return r.text().catch(function(){ return ""; }); }
  function get(url, opts){
    if(url.indexOf(SITE) === 0){
      var p = url.slice(SITE.length) || "/";
      return fetch("/secaudit?probe=" + encodeURIComponent(p), {cache:"no-store", credentials:"same-origin"}).catch(function(){ return null; });
    }
    var o = Object.assign({cache:"no-store", credentials:"omit"}, opts||{});
    return fetch(url, o).catch(function(){ return null; });
  }

  var CHECKS = [
    {
      id:"secrets", title:"\u0645\u0641\u0627\u062A\u064A\u062D \u0648\u0623\u0633\u0631\u0627\u0631 \u0645\u0643\u0634\u0648\u0641\u0629 \u0641\u064A \u0643\u0648\u062F \u0627\u0644\u0645\u0648\u0642\u0639", sev:"critical",
      fix:"\u0627\u0646\u0642\u0644 \u0623\u064A \u0645\u0641\u062A\u0627\u062D \u0644\u0640 Worker/Function \u0639\u0644\u0649 \u0627\u0644\u0633\u064A\u0631\u0641\u0631\u060C \u0648\u0628\u0637\u0651\u0644 \u0623\u064A \u0645\u0641\u062A\u0627\u062D \u0638\u0647\u0631.",
      run: async function(){
        var r = await get(SITE + "/"); if(!r) return {bad:true, why:offSite ? "\u0644\u0627\u0632\u0645 \u062A\u0641\u062A\u062D \u0627\u0644\u0635\u0641\u062D\u0629 \u0645\u0646 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0646\u0641\u0633\u0647 (mye-med.pages.dev/audit.html) \u0639\u0634\u0627\u0646 \u0623\u0642\u062F\u0631 \u0623\u0642\u0631\u0623 \u0645\u0644\u0641\u0627\u062A\u0647" : "\u0645\u0634 \u0642\u0627\u062F\u0631 \u0623\u0642\u0631\u0623 \u0627\u0644\u0635\u0641\u062D\u0629"};
        var html = await txt(r);
        var srcs = []; var re = /<script[^>]+src=["']([^"']+)["']/g, m;
        while((m = re.exec(html))) { if(m[1].charAt(0)==="/") srcs.push(m[1]); }
        srcs = srcs.slice(0,12);
        var blobs = [{name:"index", text:html}];
        for(var i=0;i<srcs.length;i++){
          var rr = await get(SITE + srcs[i]);
          if(rr && rr.ok){ var t = await txt(rr); if(t.length < 4000000) blobs.push({name:srcs[i], text:t}); }
        }
        var hits = [];
        blobs.forEach(function(b){
          SECRET_PATTERNS.forEach(function(p){
            var found = b.text.match(p[0]);
            if(found) hits.push(p[1] + " \u0641\u064A " + b.name + " (" + found.length + ")");
          });
        });
        if(hits.length) return {bad:true, evidence:hits.slice(0,4).join(" \xB7 "), why:"\u0644\u0642\u064A\u062A " + hits.length + " \u0623\u062B\u0631"};
        return {bad:false, evidence:"\u0641\u062D\u0635\u062A " + blobs.length + " \u0645\u0644\u0641 (" + Math.round(blobs.reduce(function(a,b){return a+b.text.length;},0)/1024) + " \u0643\u064A\u0644\u0648) \u2014 \u0635\u0641\u0631 \u0645\u0641\u0627\u062A\u064A\u062D"};
      }
    },
    {
      id:"files", title:"\u0645\u0644\u0641\u0627\u062A \u062D\u0633\u0627\u0633\u0629 \u0645\u0646\u0634\u0648\u0631\u0629 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639", sev:"critical",
      fix:"\u0627\u0645\u0646\u0639 \u0646\u0634\u0631 .env \u0623\u0648 \u0646\u0633\u062E \u0627\u062D\u062A\u064A\u0627\u0637\u064A\u0629 \u0623\u0648 .git \u0639\u0644\u0649 \u0646\u0641\u0633 \u0627\u0644\u0645\u0634\u0631\u0648\u0639.",
      run: async function(){
        var paths = ["/.env","/.git/config","/package.json","/backup.zip","/config.json","/api/keys.json"];
        var leaked = [], fallback = 0;
        for(var i=0;i<paths.length;i++){
          var r = await get(paths[i]);
          if(!r) continue;
          if(r.status === 200){
            var ct = (r.headers.get("content-type")||"").toLowerCase();
            if(ct.indexOf("text/html") === -1) leaked.push(paths[i] + " (" + ct + ")");
            else fallback++;
          }
        }
        if(leaked.length) return {bad:true, evidence:leaked.join(", ")};
        return {bad:false, evidence:"6 \u0645\u0633\u0627\u0631\u0627\u062A \u0645\u062A\u0641\u062D\u0635\u0629 \u2014 \u0645\u0641\u064A\u0634 \u0645\u0644\u0641 \u0645\u0643\u0634\u0648\u0641" + (fallback? " (\u0631\u062F\u0648\u062F HTML \u062F\u064A \u0635\u0641\u062D\u0629 \u0627\u0644\u062A\u0637\u0628\u064A\u0642 \u0646\u0641\u0633\u0647\u0627)" : "")};
      }
    },
    {
      id:"apiauth", title:"\u0648\u0627\u062C\u0647\u0627\u062A \u0628\u0631\u0645\u062C\u064A\u0629 \u0645\u0646 \u063A\u064A\u0631 \u062A\u062D\u0642\u0642 \u0635\u0644\u0627\u062D\u064A\u0627\u062A", sev:"critical",
      fix:"\u0623\u064A \u0645\u0633\u0627\u0631 \u0628\u064A\u0631\u062C\u0651\u0639 \u0628\u064A\u0627\u0646\u0627\u062A \u0644\u0627\u0632\u0645 \u064A\u0631\u0641\u0636 \u0628\u062F\u0648\u0646 \u062A\u0648\u0643\u0646 (401/403).",
      run: async function(){
        var probes = [
          {u:SITE + "/api/sync", n:"\u0627\u0644\u0645\u0648\u0642\u0639 /api/sync"},
          {u:SITE + "/api/halqa/days", n:"\u0627\u0644\u062D\u0644\u0642\u0629 /api/halqa"},
          {u:AUTH + "/api/sync", n:"\u0627\u0644\u062A\u0632\u0627\u0645\u0646 /api/sync"},
          {u:PANEL + "/api/status", n:"\u0627\u0644\u0644\u0648\u062D\u0629 /api/status"},
          {u:PANEL + "/api/cfg", n:"\u0627\u0644\u0644\u0648\u062D\u0629 /api/cfg"},
          {u:PANEL + "/api/deploy/list?project=site", n:"\u0627\u0644\u0644\u0648\u062D\u0629 /api/deploy/list"}
        ];
        var open = [], closed = 0, unknown = 0;
        for(var i=0;i<probes.length;i++){
          var r = await get(probes[i].u);
          if(!r){ unknown++; continue; }
          if(r.status === 401 || r.status === 403 || r.status === 404){ closed++; }
          else if(r.status === 200){
            var body = await txt(r);
            if(body && body.length < 600 && !/^\\s*\\{/.test(body)) { closed++; }
            else open.push(probes[i].n + " (" + r.status + ")");
          } else { closed++; }
        }
        if(open.length) return {bad:true, evidence:open.join(" \xB7 ")};
        return {bad:false, evidence:closed + " \u0645\u0633\u0627\u0631 \u0643\u0644\u0647\u0645 \u0628\u064A\u0631\u0641\u0636\u0648\u0627 \u0628\u062F\u0648\u0646 \u062A\u0648\u0643\u0646" + (unknown? " \xB7 " + unknown + " \u0645\u0634 \u0642\u0627\u062F\u0631 \u0623\u0648\u0635\u0644\u0647\u0645" : "")};
      }
    },
    {
      id:"headers", title:"\u0647\u064A\u062F\u0631\u0627\u062A \u062D\u0645\u0627\u064A\u0629 \u0627\u0644\u0635\u0641\u062D\u0629", sev:"medium",
      fix:"\u0632\u0648\u0651\u062F Strict-Transport-Security \u0648 CSP \u0645\u0641\u0639\u0651\u0644\u0629 \u0648 X-Content-Type-Options.",
      run: async function(){
        var r = await get(SITE + "/"); if(!r) return {bad:true, why:offSite ? "\u0644\u0627\u0632\u0645 \u062A\u0641\u062A\u062D \u0627\u0644\u0635\u0641\u062D\u0629 \u0645\u0646 \u0639\u0644\u0649 \u0627\u0644\u0645\u0648\u0642\u0639 \u0646\u0641\u0633\u0647 \u0639\u0634\u0627\u0646 \u0627\u0644\u0647\u064A\u062F\u0631\u0627\u062A \u062A\u062A\u0642\u0631\u0623" : "\u0645\u0634 \u0642\u0627\u062F\u0631 \u0623\u0642\u0631\u0623 \u0627\u0644\u0635\u0641\u062D\u0629"};
        var h = function(k){ return r.headers.get(k); };
        var have = [], miss = [];
        [["strict-transport-security","HSTS"],["content-security-policy","CSP"],["x-content-type-options","nosniff"],["referrer-policy","Referrer"],["permissions-policy","Permissions"]]
          .forEach(function(p){ (h(p[0]) ? have : miss).push(p[1]); });
        if(!h("content-security-policy") && h("content-security-policy-report-only")) miss.push("CSP \u0645\u0641\u0639\u0651\u0644\u0629 (\u062F\u0644\u0648\u0642\u062A\u064A \u0645\u0631\u0627\u0642\u0628\u0629 \u0628\u0633)");
        if(miss.length) return {bad:true, evidence:"\u0646\u0627\u0642\u0635: " + miss.join("\u060C ") + " \xB7 \u0645\u0648\u062C\u0648\u062F: " + have.join("\u060C ")};
        return {bad:false, evidence:"\u0643\u0644 \u0627\u0644\u0647\u064A\u062F\u0631\u0627\u062A \u0627\u0644\u0623\u0633\u0627\u0633\u064A\u0629 \u0645\u0648\u062C\u0648\u062F\u0629"};
      }
    },
    {
      id:"cspweak", title:"CSP \u0636\u0639\u064A\u0641\u0629 (unsafe-inline / unsafe-eval)", sev:"low",
      fix:"\u0634\u064A\u0644 unsafe-eval\u060C \u0648\u062D\u0648\u0651\u0644 \u0627\u0644\u0633\u0643\u0631\u0628\u062A\u0627\u062A \u0644\u0645\u0644\u0641\u0627\u062A \u0628\u062F\u0644 inline \u0644\u0648 \u064A\u0646\u0641\u0639.",
      run: async function(){
        var r = await get(SITE + "/"); if(!r) return {bad:false, evidence:"\u0645\u0641\u064A\u0634 CSP \u0623\u0642\u0631\u0623\u0647\u0627"};
        var csp = r.headers.get("content-security-policy") || r.headers.get("content-security-policy-report-only") || "";
        var weak = [];
        if(/'unsafe-inline'/.test(csp)) weak.push("unsafe-inline");
        if(/'unsafe-eval'/.test(csp)) weak.push("unsafe-eval");
        if(weak.length) return {bad:true, evidence:weak.join(" + ")};
        return {bad:false, evidence:"\u0645\u0641\u064A\u0634 unsafe-*"};
      }
    },
    {
      id:"redirect", title:"\u062A\u062D\u0648\u064A\u0644 \u0645\u0641\u062A\u0648\u062D (Open Redirect)", sev:"high",
      fix:"\u0623\u064A \u0631\u0627\u0628\u0637 \u0628\u064A\u0641\u062A\u062D \u062F\u0648\u0645\u064A\u0646 \u062E\u0627\u0631\u062C\u064A \u0644\u0627\u0632\u0645 \u064A\u062A\u062D\u0642\u0642 \u0645\u0646 \u0642\u0627\u0626\u0645\u0629 \u0645\u0633\u0645\u0648\u062D\u0629.",
      run: async function(){
        var urls = [SITE + "/go/email?u=https://example.com", SITE + "/go/email?next=//example.com", SITE + "/?next=https://example.com"];
        var bad = [];
        var siteHost = ""; try { siteHost = new URL(SITE).hostname; } catch(e) {}
        for(var i=0;i<urls.length;i++){
          var r = await get(urls[i], {redirect:"follow"});
          if(!r) continue;
      var fin = (r.headers && r.headers.get("x-final-url")) || r.url;
      if(!fin) continue;
          var host = ""; try { host = new URL(fin).hostname; } catch(e) { continue; }
          if(host && host !== siteHost) bad.push(urls[i] + " \u2192 " + host);
        }
        if(bad.length) return {bad:true, evidence:bad.join(" \xB7 ")};
        return {bad:false, evidence:"\u0645\u0641\u064A\u0634 \u062A\u062D\u0648\u064A\u0644 \u062E\u0627\u0631\u062C\u064A \u0645\u0646 \u0627\u0644\u0645\u0633\u0627\u0631\u0627\u062A \u0627\u0644\u0645\u062A\u0641\u062D\u0635\u0629"};
      }
    },
    {
      id:"login", title:"\u062A\u0633\u062C\u064A\u0644 \u0627\u0644\u062F\u062E\u0648\u0644 (\u062D\u0642\u0646 SQL / \u062A\u0639\u062F\u0627\u062F \u0625\u064A\u0645\u064A\u0644\u0627\u062A)", sev:"critical",
      fix:"\u0627\u0633\u062A\u062E\u062F\u0645 \u0627\u0633\u062A\u0639\u0644\u0627\u0645\u0627\u062A \u0645\u064F\u0639\u0627\u0645\u0644\u0629 (prepare/bind) \u0648\u0645\u062A\u0641\u0631\u0651\u0642\u0634 \u0628\u064A\u0646 \u0625\u064A\u0645\u064A\u0644 \u0645\u0648\u062C\u0648\u062F \u0648\u063A\u064A\u0631 \u0645\u0648\u062C\u0648\u062F.",
      run: async function(){
        var q = await fetch(AUTH + "/api/auth/email/start", {method:"POST", cache:"no-store", headers:{"content-type":"application/json"}, body:JSON.stringify({email:"'"})}).catch(function(){return null});
        if(!q) return {bad:false, evidence:"\u0645\u0634 \u0642\u0627\u062F\u0631 \u0623\u0648\u0635\u0644 \u0644\u062E\u062F\u0645\u0629 \u0627\u0644\u062F\u062E\u0648\u0644"};
        var qb = await txt(q);
        if(/SQLITE|syntax error|SQL/i.test(qb)) return {bad:true, evidence:"\u0631\u062F \u0641\u064A\u0647 \u062E\u0637\u0623 \u0642\u0627\u0639\u062F\u0629 \u0628\u064A\u0627\u0646\u0627\u062A: " + qb.slice(0,120)};
        var a = await fetch(AUTH + "/api/auth/email/start", {method:"POST", cache:"no-store", headers:{"content-type":"application/json"}, body:JSON.stringify({email:"audit-probe-" + Date.now() + "@example.com"})}).catch(function(){return null});
        var ab = a ? await txt(a) : "";
        var enum_ = /not_registered|not_found|no_such_user|\u063A\u064A\u0631 \u0645\u0633\u062C\u0644/i.test(ab);
        if(enum_) return {bad:true, evidence:"\u0628\u064A\u0631\u062F \u0625\u0646 \u0627\u0644\u0625\u064A\u0645\u064A\u0644 \u0645\u0634 \u0645\u0648\u062C\u0648\u062F (\u062A\u0639\u062F\u0627\u062F)", sev:"medium"};
        return {bad:false, evidence:"\u0627\u0644\u0625\u062F\u062E\u0627\u0644 \u0627\u0644\u063A\u0644\u0637 \u0628\u064A\u062A\u0631\u0641\u0636 (400) \u0645\u0646 \u063A\u064A\u0631 \u062E\u0637\u0623 SQL\u060C \u0648\u0645\u0641\u064A\u0634 \u062A\u0639\u062F\u0627\u062F \u0625\u064A\u0645\u064A\u0644\u0627\u062A"};
      }
    },
    {
      id:"errors", title:"\u062A\u0633\u0631\u064A\u0628 \u062A\u0641\u0627\u0635\u064A\u0644 \u0641\u064A \u0631\u0633\u0627\u0626\u0644 \u0627\u0644\u062E\u0637\u0623", sev:"low",
      fix:"\u0631\u062C\u0651\u0639 \u0631\u0633\u0627\u0644\u0629 \u0639\u0627\u0645\u0629 \u0645\u0646 \u063A\u064A\u0631 \u0645\u0633\u0627\u0631 \u0627\u0644\u0645\u0644\u0641 \u0623\u0648 \u062A\u0641\u0627\u0635\u064A\u0644 \u062F\u0627\u062E\u0644\u064A\u0629.",
      run: async function(){
        var r = await get(SITE + "/api/__audit_probe_" + Date.now());
        if(!r) return {bad:false, evidence:"\u0645\u0634 \u0642\u0627\u062F\u0631 \u0623\u0648\u0635\u0644"};
        var b = await txt(r);
        if(/SQLITE|at .*\\.js:\\d+:\\d+|stack|node_modules|D1_ERROR/i.test(b)) return {bad:true, evidence:b.slice(0,120)};
        return {bad:false, evidence:"\u0631\u062F \u0646\u0638\u064A\u0641 (HTTP " + r.status + ")"};
      }
    }
  ];

  var results = [];
  var stepsEl = document.getElementById("steps1");
  var steps2El = document.getElementById("steps2");
  var out = document.getElementById("out");
  var copyBtn = document.getElementById("copy");

  function el(tag, cls, html){ var e = document.createElement(tag); if(cls) e.className = cls; if(html != null) e.innerHTML = html; return e; }

  function buildSteps(){
    stepsEl.innerHTML = "";
    CHECKS.forEach(function(c){
      var s = el("div","step");
      s.id = "s_" + c.id;
      s.appendChild(el("span","dot"));
      s.appendChild(el("span", null, c.title));
      stepsEl.appendChild(s);
    });
  }

  function mark(id, state){
    var s = document.getElementById("s_" + id); if(!s) return;
    s.querySelector(".dot").className = "dot " + state;
  }

  function sevLabel(s){
    return {critical:"\u062D\u0631\u062C", high:"\u0639\u0627\u0644\u064A", medium:"\u0645\u062A\u0648\u0633\u0637", low:"\u0645\u0646\u062E\u0641\u0636", none:"\u0633\u0644\u064A\u0645"}[s] || s;
  }

  function requestFix(btn, r){
    if(btn.getAttribute("data-sent")) return;
    btn.disabled = true; btn.textContent = "...";
    fetch("/api/errrep", {method:"POST", headers:{"content-type":"application/json"}, body:JSON.stringify({
      kind:"repair", type:"other", section:"secaudit", title:r.title, check:r.title, sev:r.sev||"",
      details:(r.evidence || r.why || "") + " | " + (r.fix || ""), page:"/secaudit"
    })}).then(function(res){ return res.json().then(function(j){ return {ok:res.ok && j.ok}; }); }).then(function(j){
      if(j.ok){ btn.textContent = "\u062A\u0645 \u2713"; btn.setAttribute("data-sent","1"); btn.className = "fixbtn sent"; }
      else { btn.textContent = "\u062C\u0631\u0651\u0628 \u062A\u0627\u0646\u064A"; btn.disabled = false; }
    }).catch(function(){ btn.textContent = "\u062C\u0631\u0651\u0628 \u062A\u0627\u0646\u064A"; btn.disabled = false; });
  }

  function render(){
    var tbody = document.getElementById("tbody");
    tbody.innerHTML = "";
    var counts = {critical:0, high:0, medium:0, low:0, falsepos:0, clean:0};
    results.forEach(function(r){
      var tr = document.createElement("tr");
      var sev = r.bad ? (r.sev || "medium") : "none";
      if(r.bad){ counts[sev] = (counts[sev]||0) + 1; if(r.confirmed === false) counts.falsepos++; }
      else counts.clean++;
      var verdict = !r.bad ? "\u0633\u0644\u064A\u0645" : (r.confirmed === false ? "\u0625\u0646\u0630\u0627\u0631 \u0643\u0627\u0630\u0628" : "\u0645\u0624\u0643\u062F");
      tr.innerHTML =
        "<td><b>" + r.title + "</b></td>" +
        "<td><span class='sev " + (r.bad ? sev : "none") + "'>" + sevLabel(r.bad ? sev : "none") + "</span></td>" +
        "<td>" + verdict + "</td>" +
        "<td class='muted'>" + (r.evidence || r.why || "") + "</td>" +
        "<td class='muted'>" + (r.bad ? (r.fix || "") : "\u2014") + "</td>";
      var fbx = document.createElement("td");
      if(r.bad){ var fb = document.createElement("button"); fb.className = "fixbtn"; fb.textContent = "\u0635\u0644\u0651\u062D";
        fb.onclick = function(){ requestFix(fb, r); }; fbx.appendChild(fb); } else { fbx.textContent = "\u2014"; }
      tr.appendChild(fbx);
      tbody.appendChild(tr);
    });
    var sum = document.getElementById("sum");
    sum.innerHTML = "";
    [["\u062D\u0631\u062C", counts.critical, "critical"],["\u0639\u0627\u0644\u064A", counts.high, "high"],["\u0645\u062A\u0648\u0633\u0637", counts.medium, "medium"],["\u0645\u0646\u062E\u0641\u0636", counts.low, "low"],["\u0625\u0646\u0630\u0627\u0631 \u0643\u0627\u0630\u0628", counts.falsepos, "none"],["\u0633\u0644\u064A\u0645", counts.clean, "none"]]
      .forEach(function(p){ sum.appendChild(el("div","pill", p[0] + ": <b>" + p[1] + "</b>")); });
    out.classList.remove("hide");
    copyBtn.disabled = false;
  }

  function report(){
    var L = ["\u0641\u062D\u0635 \u0623\u0645\u0646\u064A MYE_N \u2014 " + new Date().toLocaleString("ar-EG"), ""];
    results.forEach(function(r){
      var sev = r.bad ? (r.sev || "medium") : "none";
      L.push("\u2022 " + r.title + " | " + sevLabel(sev) + " | " + (!r.bad ? "\u0633\u0644\u064A\u0645" : (r.confirmed === false ? "\u0625\u0646\u0630\u0627\u0631 \u0643\u0627\u0630\u0628" : "\u0645\u0624\u0643\u062F")));
      L.push("   " + (r.evidence || r.why || ""));
      if(r.bad && r.fix) L.push("   \u0627\u0644\u0625\u0635\u0644\u0627\u062D: " + r.fix);
    });
    return L.join("\\n");
  }

  async function run(){
    var btn = document.getElementById("run");
    btn.disabled = true;
    results = [];
    out.classList.add("hide");
    copyBtn.disabled = true;
    document.getElementById("ph1").classList.remove("hide");
    document.getElementById("ph2").classList.add("hide");
    document.getElementById("ph3").classList.add("hide");
    document.getElementById("clock").textContent = "\u0628\u062F\u0623 " + new Date().toLocaleTimeString("ar-EG");
    buildSteps();

    for(var i=0;i<CHECKS.length;i++){
      var c = CHECKS[i];
      mark(c.id, "run");
      var res;
      try { res = await c.run(); } catch(e) { res = {bad:false, evidence:"\u062E\u0637\u0623 \u0641\u064A \u0627\u0644\u0641\u062D\u0635: " + (e && e.message || e)}; }
      res.title = c.title; res.fix = c.fix; res.sev = res.sev || c.sev; res.id = c.id;
      results.push(res);
      mark(c.id, res.bad ? "bad" : "ok");
    }

    var flagged = results.filter(function(r){ return r.bad; });
    if(flagged.length){
      document.getElementById("ph2").classList.remove("hide");
      steps2El.classList.remove("hide");
      steps2El.innerHTML = "";
      for(var j=0;j<flagged.length;j++){
        var f = flagged[j];
        var row = el("div","step");
        row.appendChild(el("span","dot"));
        row.appendChild(el("span", null, "\u062A\u062D\u0642\u0642: " + f.title));
        steps2El.appendChild(row);
        var again;
        try { again = await CHECKS.filter(function(c){return c.id === f.id;})[0].run(); } catch(e) { again = {bad:true}; }
        f.confirmed = !!again.bad;
        row.querySelector(".dot").className = "dot " + (f.confirmed ? "bad" : "ok");
        row.appendChild(el("span","muted", f.confirmed ? "\u0627\u062A\u0623\u0643\u062F" : "\u0645\u0638\u0647\u0631\u0634 \u062A\u0627\u0646\u064A \u2014 \u0625\u0646\u0630\u0627\u0631 \u0643\u0627\u0630\u0628"));
      }
    }

    document.getElementById("ph3").classList.remove("hide");
    render();
    document.getElementById("clock").textContent = "\u062E\u0644\u0635 " + new Date().toLocaleTimeString("ar-EG");
    btn.disabled = false;
  }

  copyBtn.addEventListener("click", function(){
    var t = report();
    if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(t).then(function(){ copyBtn.textContent = "\u0627\u062A\u0646\u0633\u062E \u2713"; setTimeout(function(){ copyBtn.textContent = "\u0627\u0646\u0633\u062E \u0627\u0644\u062A\u0642\u0631\u064A\u0631"; }, 1500); }); }
    else { var ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
  });

  document.getElementById("run").addEventListener("click", run);
})();
<\/script>
</body>
</html>
`;

// secaudit.js
var BOT2 = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
var SITE2 = "https://mye-med.pages.dev";
var PASS_HEADERS = [
  "strict-transport-security",
  "content-security-policy",
  "content-security-policy-report-only",
  "x-content-type-options",
  "referrer-policy",
  "permissions-policy"
];
var denyPage = /* @__PURE__ */ __name(() => new Response(
  '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="font-family:system-ui,sans-serif;background:#0f1520;color:#e6e6e6;text-align:center;padding:40px" dir="rtl"><h2>\u0633\u062C\u0651\u0644 \u062F\u062E\u0648\u0644 \u0627\u0644\u0644\u0648\u062D\u0629 \u0627\u0644\u0623\u0648\u0644</h2><p><a style="color:#7ab8ff" href="/">\u0627\u0641\u062A\u062D \u0627\u0644\u0644\u0648\u062D\u0629 \u0648\u0627\u062F\u062E\u0644 \u0628\u0627\u0644\u0628\u0627\u0633\u0648\u0631\u062F\u060C \u0648\u0628\u0639\u062F\u064A\u0646 \u0627\u0631\u062C\u0639 \u0647\u0646\u0627</a></p>',
  { status: 401, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } }
), "denyPage");
async function onRequest3(c) {
  const rq = c.request, u = new URL(rq.url);
  const signed = await fetch(BOT2 + "cfg", { headers: { cookie: rq.headers.get("cookie") || "" } }).then((r) => r.ok).catch(() => false);
  if (!signed)
    return denyPage();
  const probe = u.searchParams.get("probe");
  if (probe !== null) {
    const target = probe.startsWith("http") ? probe : SITE2 + probe;
    let t;
    try {
      t = new URL(target);
    } catch (e) {
      return new Response("bad url", { status: 400 });
    }
    if (t.origin !== SITE2)
      return new Response("blocked", { status: 400 });
    const r = await fetch(t.toString(), { redirect: "follow", headers: { "user-agent": "mye-med-panel-audit" } }).catch(() => null);
    if (!r)
      return new Response("upstream failed", { status: 502 });
    const body = await r.text();
    const h = new Headers();
    h.set("content-type", r.headers.get("content-type") || "text/plain; charset=utf-8");
    for (const k of PASS_HEADERS) {
      const v = r.headers.get(k);
      if (v)
        h.set(k, v);
    }
    h.set("x-final-url", r.url);
    h.set("cache-control", "no-store");
    return new Response(body, { status: r.status, headers: h });
  }
  return new Response(secaudit_html_default, {
    status: 200,
    headers: {
      "content-type": "text/html; charset=utf-8",
      "cache-control": "no-store",
      "x-robots-tag": "noindex, nofollow",
      "x-frame-options": "DENY",
      "referrer-policy": "no-referrer"
    }
  });
}
__name(onRequest3, "onRequest");


// api/rterrs.js  (runtime errors: admin listing, proxied to the mye-errors worker)
var ERRW = "https://mye-errors.mye-med.workers.dev";
function rtOut(body, status) {
  return new Response(JSON.stringify(body), { status: status || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
}
__name(rtOut, "rtOut");
async function rtProxy(c, path, opts) {
  const u = new URL(c.request.url);
  const qs = u.searchParams.toString();
  const init = Object.assign({ method: "GET" }, opts || {});
  init.headers = { cookie: c.request.headers.get("cookie") || "", "content-type": "application/json" };
  let r, j;
  try {
    r = await fetch(ERRW + path + (qs ? "?" + qs : ""), init);
    j = await r.json();
  } catch (e) {
    return rtOut({ ok: false, error: "unreachable" }, 502);
  }
  return rtOut(j, r.status);
}
__name(rtProxy, "rtProxy");
async function rterrsGet(c) {
  if (!await authed(c))
    return rtOut({ ok: false, error: "auth" }, 401);
  return rtProxy(c, "/list");
}
__name(rterrsGet, "rterrsGet");
async function rterrDetail(c) {
  if (!await authed(c))
    return rtOut({ ok: false, error: "auth" }, 401);
  return rtProxy(c, "/item");
}
__name(rterrDetail, "rterrDetail");
async function rterrStatus(c) {
  if (!await authed(c))
    return rtOut({ ok: false, error: "auth" }, 401);
  const body = await c.request.text();
  return rtProxy(c, "/status", { method: "POST", body });
}
__name(rterrStatus, "rterrStatus");

// api/qreps.js
var QSTATUSES = { new: 1, done: 1, ignored: 1 };
function qout(body, status) {
  return new Response(JSON.stringify(body), { status: status || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
}
__name(qout, "qout");
async function qauthed(c) {
  try {
    const r = await fetch("https://medmaster-bot.mye-med.workers.dev/admin/api/cfg", { headers: { cookie: c.request.headers.get("cookie") || "" } });
    return r.ok;
  } catch (e) { return false; }
}
__name(qauthed, "qauthed");
async function qrepsGet(c) {
  if (!await qauthed(c)) return qout({ ok: false, error: "auth" }, 401);
  const kv = c.env && c.env.QREPKV;
  const st = c.env && c.env.ERRKV;
  if (!kv) return qout({ ok: false, error: "storage" }, 503);
  const names = [];
  let cursor = void 0;
  for (let i = 0; i < 4; i++) {
    const page = await kv.list({ prefix: "qrep:", limit: 1e3, cursor });
    for (const k of page.keys) names.push(k.name);
    if (!page.list_complete) cursor = page.cursor; else break;
  }
  names.sort().reverse();
  const marks = {};
  if (st) {
    try {
      const lp = await st.list({ prefix: "qst:", limit: 1e3 });
      for (const k of lp.keys) marks[k.name.slice(4)] = (k.metadata && k.metadata.s) || "";
    } catch (e) {}
  }
  const items = [];
  for (const n of names.slice(0, 300)) {
    let v = null;
    try { v = await kv.get(n, "json"); } catch (e) {}
    if (!v) continue;
    v.key = n;
    v.status = marks[v.id] || "new";
    items.push(v);
  }
  items.sort((a, b) => String(b.ts).localeCompare(String(a.ts)));
  return qout({ ok: true, count: names.length, items }, 200);
}
__name(qrepsGet, "qrepsGet");
async function qrepsPost(c) {
  if (!await qauthed(c)) return qout({ ok: false, error: "auth" }, 401);
  const st = c.env && c.env.ERRKV;
  if (!st) return qout({ ok: false, error: "storage" }, 503);
  let d;
  try { d = await c.request.json(); } catch (e) { return qout({ ok: false, error: "json" }, 400); }
  const id = String((d && d.id) || "");
  const status = String((d && d.status) || "");
  if (!/^[\w-]{1,40}$/.test(id)) return qout({ ok: false, error: "id" }, 400);
  if (!QSTATUSES[status]) return qout({ ok: false, error: "status" }, 400);
  try { await st.put("qst:" + id, status, { metadata: { s: status } }); } catch (e) { return qout({ ok: false, error: "store" }, 500); }
  return qout({ ok: true }, 200);
}
__name(qrepsPost, "qrepsPost");

// api/partpaid.js  (added 2026-12-13: paid toggle, intent only)
var PAID_W = "https://medmaster-bot.mye-med.workers.dev/admin/api/";
function ppOut(body, status) {
  return new Response(JSON.stringify(body), { status: status || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
}
__name(ppOut, "ppOut");
async function ppReauth(pass) {
  try {
    const r = await fetch(PAID_W + "login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ pass: String(pass || "") }) });
    if (!r.ok) return false;
    const j = await r.json().catch(() => ({}));
    return !j.need2fa;
  } catch (e) {
    return false;
  }
}
__name(ppReauth, "ppReauth");
async function partpaidGet(c) {
  if (!await authed(c)) return ppOut({ ok: false, error: "auth" }, 401);
  const kv = c.env && c.env.PAIDKV;
  if (!kv) return ppOut({ ok: false, error: "storage" }, 503);
  const paid = [];
  let cursor;
  for (let i = 0; i < 5; i++) {
    const page = await kv.list({ prefix: "part:", limit: 1e3, cursor });
    for (const k of page.keys) {
      const m = k.metadata || {};
      paid.push({ key: k.name.slice(5), state: m.state || "", at: m.at || 0 });
    }
    if (page.list_complete) break;
    cursor = page.cursor;
  }
  // the queue itself: a job that sits queued for over an hour is not "in the queue", it is late
  const jobs = [];
  const now = Math.floor(Date.now() / 1e3);
  let jc;
  for (let i = 0; i < 5; i++) {
    const page = await kv.list({ prefix: "deploy:", limit: 1e3, cursor: jc });
    for (const k of page.keys) {
      let j = null;
      try { j = JSON.parse(await kv.get(k.name)); } catch (e) { j = null; }
      if (!j || typeof j !== "object") continue;
      const age = j.created ? now - j.created : null;
      jobs.push({ id: j.id || k.name.slice(7), key: j.key, action: j.action, state: j.state, created: j.created || 0, age, late: j.state === "queued" && age !== null && age > 3600 });
    }
    if (page.list_complete) break;
    jc = page.cursor;
  }
  jobs.sort((a, b) => (b.created || 0) - (a.created || 0));
  return ppOut({ ok: true, paid, jobs: jobs.slice(0, 20) });
}
__name(partpaidGet, "partpaidGet");
async function partpaidPost(c) {
  if (!await authed(c)) return ppOut({ ok: false, error: "auth" }, 401);
  const kv = c.env && c.env.PAIDKV;
  if (!kv) return ppOut({ ok: false, error: "storage" }, 503);
  let b;
  try { b = await c.request.json(); } catch (e) { return ppOut({ ok: false, error: "bad-json" }, 400); }
  const key = String(b.key || "").trim();
  const paid = b.paid === true;
  if (!/^[a-z]{2,12}\/\d{1,2}\/\d{1,2}$/.test(key)) return ppOut({ ok: false, error: "bad-key" }, 400);
  if (!await ppReauth(b.pass)) return ppOut({ ok: false, error: "reauth" }, 403);
  const cur = await kv.get("part:" + key);
  if (paid && cur === "paid") return ppOut({ ok: true, state: "paid", unchanged: true });
  if (!paid && (cur === null || cur === "free")) return ppOut({ ok: true, state: "free", unchanged: true });
  const state = paid ? "queued-paid" : "queued-free";
  await kv.put("part:" + key, state, { metadata: { state, at: Date.now() } });
  const id = crypto.randomUUID().replace(/-/g, "").slice(0, 12);
  await kv.put("deploy:" + id, JSON.stringify({ id, key, action: paid ? "paid" : "free", state: "queued", created: Math.floor(Date.now() / 1e3), note: "panel toggle" }));
  return ppOut({ ok: true, state, job: id });
}
__name(partpaidPost, "partpaidPost");

// ../.wrangler/tmp/pages-AMOKZL/functionsRoutes-0.5895259477969059.mjs
var routes = [
  {
    routePath: "/api/errrep",
    mountPath: "/api",
    method: "OPTIONS",
    middlewares: [],
    modules: [onRequestOptions]
  },
  {
    routePath: "/api/errrep",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost]
  },
  {
    routePath: "/api/errreps",
    mountPath: "/api",
    method: "GET",
    middlewares: [],
    modules: [onRequestGet]
  },
  {
    routePath: "/api/errreps",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost2]
  },
  {
    routePath: "/api/qreps",
    mountPath: "/api",
    method: "GET",
    middlewares: [],
    modules: [qrepsGet]
  },
  {
    routePath: "/api/qreps",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [qrepsPost]
  },
  {
    routePath: "/api/partpaid",
    mountPath: "/api",
    method: "GET",
    middlewares: [],
    modules: [partpaidGet]
  },
  {
    routePath: "/api/partpaid",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [partpaidPost]
  },
  {
    routePath: "/api/rterr",
    mountPath: "/api",
    method: "GET",
    middlewares: [],
    modules: [rterrDetail]
  },
  {
    routePath: "/api/rterrs",
    mountPath: "/api",
    method: "GET",
    middlewares: [],
    modules: [rterrsGet]
  },
  {
    routePath: "/api/rterr-status",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [rterrStatus]
  },
  {
    routePath: "/api/:path*",
    mountPath: "/api",
    method: "",
    middlewares: [],
    modules: [onRequest]
  },
  {
    routePath: "/tools-audit/:path*",
    mountPath: "/tools-audit",
    method: "",
    middlewares: [],
    modules: [onRequest2]
  },
  {
    routePath: "/secaudit",
    mountPath: "/",
    method: "",
    middlewares: [],
    modules: [onRequest3]
  }
];

// ../../../home/sandbox/.npm/_npx/0eedb5afd4158ff3/node_modules/path-to-regexp/dist.es2015/index.js
function lexer(str) {
  var tokens = [];
  var i = 0;
  while (i < str.length) {
    var char = str[i];
    if (char === "*" || char === "+" || char === "?") {
      tokens.push({ type: "MODIFIER", index: i, value: str[i++] });
      continue;
    }
    if (char === "\\") {
      tokens.push({ type: "ESCAPED_CHAR", index: i++, value: str[i++] });
      continue;
    }
    if (char === "{") {
      tokens.push({ type: "OPEN", index: i, value: str[i++] });
      continue;
    }
    if (char === "}") {
      tokens.push({ type: "CLOSE", index: i, value: str[i++] });
      continue;
    }
    if (char === ":") {
      var name = "";
      var j = i + 1;
      while (j < str.length) {
        var code = str.charCodeAt(j);
        if (
          // `0-9`
          code >= 48 && code <= 57 || // `A-Z`
          code >= 65 && code <= 90 || // `a-z`
          code >= 97 && code <= 122 || // `_`
          code === 95
        ) {
          name += str[j++];
          continue;
        }
        break;
      }
      if (!name)
        throw new TypeError("Missing parameter name at ".concat(i));
      tokens.push({ type: "NAME", index: i, value: name });
      i = j;
      continue;
    }
    if (char === "(") {
      var count = 1;
      var pattern = "";
      var j = i + 1;
      if (str[j] === "?") {
        throw new TypeError('Pattern cannot start with "?" at '.concat(j));
      }
      while (j < str.length) {
        if (str[j] === "\\") {
          pattern += str[j++] + str[j++];
          continue;
        }
        if (str[j] === ")") {
          count--;
          if (count === 0) {
            j++;
            break;
          }
        } else if (str[j] === "(") {
          count++;
          if (str[j + 1] !== "?") {
            throw new TypeError("Capturing groups are not allowed at ".concat(j));
          }
        }
        pattern += str[j++];
      }
      if (count)
        throw new TypeError("Unbalanced pattern at ".concat(i));
      if (!pattern)
        throw new TypeError("Missing pattern at ".concat(i));
      tokens.push({ type: "PATTERN", index: i, value: pattern });
      i = j;
      continue;
    }
    tokens.push({ type: "CHAR", index: i, value: str[i++] });
  }
  tokens.push({ type: "END", index: i, value: "" });
  return tokens;
}
__name(lexer, "lexer");
function parse(str, options) {
  if (options === void 0) {
    options = {};
  }
  var tokens = lexer(str);
  var _a = options.prefixes, prefixes = _a === void 0 ? "./" : _a, _b = options.delimiter, delimiter = _b === void 0 ? "/#?" : _b;
  var result = [];
  var key = 0;
  var i = 0;
  var path = "";
  var tryConsume = /* @__PURE__ */ __name(function(type) {
    if (i < tokens.length && tokens[i].type === type)
      return tokens[i++].value;
  }, "tryConsume");
  var mustConsume = /* @__PURE__ */ __name(function(type) {
    var value2 = tryConsume(type);
    if (value2 !== void 0)
      return value2;
    var _a2 = tokens[i], nextType = _a2.type, index = _a2.index;
    throw new TypeError("Unexpected ".concat(nextType, " at ").concat(index, ", expected ").concat(type));
  }, "mustConsume");
  var consumeText = /* @__PURE__ */ __name(function() {
    var result2 = "";
    var value2;
    while (value2 = tryConsume("CHAR") || tryConsume("ESCAPED_CHAR")) {
      result2 += value2;
    }
    return result2;
  }, "consumeText");
  var isSafe = /* @__PURE__ */ __name(function(value2) {
    for (var _i = 0, delimiter_1 = delimiter; _i < delimiter_1.length; _i++) {
      var char2 = delimiter_1[_i];
      if (value2.indexOf(char2) > -1)
        return true;
    }
    return false;
  }, "isSafe");
  var safePattern = /* @__PURE__ */ __name(function(prefix2) {
    var prev = result[result.length - 1];
    var prevText = prefix2 || (prev && typeof prev === "string" ? prev : "");
    if (prev && !prevText) {
      throw new TypeError('Must have text between two parameters, missing text after "'.concat(prev.name, '"'));
    }
    if (!prevText || isSafe(prevText))
      return "[^".concat(escapeString(delimiter), "]+?");
    return "(?:(?!".concat(escapeString(prevText), ")[^").concat(escapeString(delimiter), "])+?");
  }, "safePattern");
  while (i < tokens.length) {
    var char = tryConsume("CHAR");
    var name = tryConsume("NAME");
    var pattern = tryConsume("PATTERN");
    if (name || pattern) {
      var prefix = char || "";
      if (prefixes.indexOf(prefix) === -1) {
        path += prefix;
        prefix = "";
      }
      if (path) {
        result.push(path);
        path = "";
      }
      result.push({
        name: name || key++,
        prefix,
        suffix: "",
        pattern: pattern || safePattern(prefix),
        modifier: tryConsume("MODIFIER") || ""
      });
      continue;
    }
    var value = char || tryConsume("ESCAPED_CHAR");
    if (value) {
      path += value;
      continue;
    }
    if (path) {
      result.push(path);
      path = "";
    }
    var open = tryConsume("OPEN");
    if (open) {
      var prefix = consumeText();
      var name_1 = tryConsume("NAME") || "";
      var pattern_1 = tryConsume("PATTERN") || "";
      var suffix = consumeText();
      mustConsume("CLOSE");
      result.push({
        name: name_1 || (pattern_1 ? key++ : ""),
        pattern: name_1 && !pattern_1 ? safePattern(prefix) : pattern_1,
        prefix,
        suffix,
        modifier: tryConsume("MODIFIER") || ""
      });
      continue;
    }
    mustConsume("END");
  }
  return result;
}
__name(parse, "parse");
function match(str, options) {
  var keys = [];
  var re = pathToRegexp(str, keys, options);
  return regexpToFunction(re, keys, options);
}
__name(match, "match");
function regexpToFunction(re, keys, options) {
  if (options === void 0) {
    options = {};
  }
  var _a = options.decode, decode = _a === void 0 ? function(x) {
    return x;
  } : _a;
  return function(pathname) {
    var m = re.exec(pathname);
    if (!m)
      return false;
    var path = m[0], index = m.index;
    var params = /* @__PURE__ */ Object.create(null);
    var _loop_1 = /* @__PURE__ */ __name(function(i2) {
      if (m[i2] === void 0)
        return "continue";
      var key = keys[i2 - 1];
      if (key.modifier === "*" || key.modifier === "+") {
        params[key.name] = m[i2].split(key.prefix + key.suffix).map(function(value) {
          return decode(value, key);
        });
      } else {
        params[key.name] = decode(m[i2], key);
      }
    }, "_loop_1");
    for (var i = 1; i < m.length; i++) {
      _loop_1(i);
    }
    return { path, index, params };
  };
}
__name(regexpToFunction, "regexpToFunction");
function escapeString(str) {
  return str.replace(/([.+*?=^!:${}()[\]|/\\])/g, "\\$1");
}
__name(escapeString, "escapeString");
function flags(options) {
  return options && options.sensitive ? "" : "i";
}
__name(flags, "flags");
function regexpToRegexp(path, keys) {
  if (!keys)
    return path;
  var groupsRegex = /\((?:\?<(.*?)>)?(?!\?)/g;
  var index = 0;
  var execResult = groupsRegex.exec(path.source);
  while (execResult) {
    keys.push({
      // Use parenthesized substring match if available, index otherwise
      name: execResult[1] || index++,
      prefix: "",
      suffix: "",
      modifier: "",
      pattern: ""
    });
    execResult = groupsRegex.exec(path.source);
  }
  return path;
}
__name(regexpToRegexp, "regexpToRegexp");
function arrayToRegexp(paths, keys, options) {
  var parts = paths.map(function(path) {
    return pathToRegexp(path, keys, options).source;
  });
  return new RegExp("(?:".concat(parts.join("|"), ")"), flags(options));
}
__name(arrayToRegexp, "arrayToRegexp");
function stringToRegexp(path, keys, options) {
  return tokensToRegexp(parse(path, options), keys, options);
}
__name(stringToRegexp, "stringToRegexp");
function tokensToRegexp(tokens, keys, options) {
  if (options === void 0) {
    options = {};
  }
  var _a = options.strict, strict = _a === void 0 ? false : _a, _b = options.start, start = _b === void 0 ? true : _b, _c = options.end, end = _c === void 0 ? true : _c, _d = options.encode, encode = _d === void 0 ? function(x) {
    return x;
  } : _d, _e = options.delimiter, delimiter = _e === void 0 ? "/#?" : _e, _f = options.endsWith, endsWith = _f === void 0 ? "" : _f;
  var endsWithRe = "[".concat(escapeString(endsWith), "]|$");
  var delimiterRe = "[".concat(escapeString(delimiter), "]");
  var route = start ? "^" : "";
  for (var _i = 0, tokens_1 = tokens; _i < tokens_1.length; _i++) {
    var token = tokens_1[_i];
    if (typeof token === "string") {
      route += escapeString(encode(token));
    } else {
      var prefix = escapeString(encode(token.prefix));
      var suffix = escapeString(encode(token.suffix));
      if (token.pattern) {
        if (keys)
          keys.push(token);
        if (prefix || suffix) {
          if (token.modifier === "+" || token.modifier === "*") {
            var mod = token.modifier === "*" ? "?" : "";
            route += "(?:".concat(prefix, "((?:").concat(token.pattern, ")(?:").concat(suffix).concat(prefix, "(?:").concat(token.pattern, "))*)").concat(suffix, ")").concat(mod);
          } else {
            route += "(?:".concat(prefix, "(").concat(token.pattern, ")").concat(suffix, ")").concat(token.modifier);
          }
        } else {
          if (token.modifier === "+" || token.modifier === "*") {
            throw new TypeError('Can not repeat "'.concat(token.name, '" without a prefix and suffix'));
          }
          route += "(".concat(token.pattern, ")").concat(token.modifier);
        }
      } else {
        route += "(?:".concat(prefix).concat(suffix, ")").concat(token.modifier);
      }
    }
  }
  if (end) {
    if (!strict)
      route += "".concat(delimiterRe, "?");
    route += !options.endsWith ? "$" : "(?=".concat(endsWithRe, ")");
  } else {
    var endToken = tokens[tokens.length - 1];
    var isEndDelimited = typeof endToken === "string" ? delimiterRe.indexOf(endToken[endToken.length - 1]) > -1 : endToken === void 0;
    if (!strict) {
      route += "(?:".concat(delimiterRe, "(?=").concat(endsWithRe, "))?");
    }
    if (!isEndDelimited) {
      route += "(?=".concat(delimiterRe, "|").concat(endsWithRe, ")");
    }
  }
  return new RegExp(route, flags(options));
}
__name(tokensToRegexp, "tokensToRegexp");
function pathToRegexp(path, keys, options) {
  if (path instanceof RegExp)
    return regexpToRegexp(path, keys);
  if (Array.isArray(path))
    return arrayToRegexp(path, keys, options);
  return stringToRegexp(path, keys, options);
}
__name(pathToRegexp, "pathToRegexp");

// ../../../home/sandbox/.npm/_npx/0eedb5afd4158ff3/node_modules/wrangler/templates/pages-template-worker.ts
var escapeRegex = /[.+?^${}()|[\]\\]/g;
function* executeRequest(request) {
  const requestPath = new URL(request.url).pathname;
  for (const route of [...routes].reverse()) {
    if (route.method && route.method !== request.method) {
      continue;
    }
    const routeMatcher = match(route.routePath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const mountMatcher = match(route.mountPath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const matchResult = routeMatcher(requestPath);
    const mountMatchResult = mountMatcher(requestPath);
    if (matchResult && mountMatchResult) {
      for (const handler of route.middlewares.flat()) {
        yield {
          handler,
          params: matchResult.params,
          path: mountMatchResult.path
        };
      }
    }
  }
  for (const route of routes) {
    if (route.method && route.method !== request.method) {
      continue;
    }
    const routeMatcher = match(route.routePath.replace(escapeRegex, "\\$&"), {
      end: true
    });
    const mountMatcher = match(route.mountPath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const matchResult = routeMatcher(requestPath);
    const mountMatchResult = mountMatcher(requestPath);
    if (matchResult && mountMatchResult && route.modules.length) {
      for (const handler of route.modules.flat()) {
        yield {
          handler,
          params: matchResult.params,
          path: matchResult.path
        };
      }
      break;
    }
  }
}
__name(executeRequest, "executeRequest");

var pages_template_worker_default = {
  async fetch(originalRequest, env, workerContext) {
    __PANEL_PK = (env && env.PANEL_INTERNAL) || "";
    let request = originalRequest;
    const handlerIterator = executeRequest(request);
    let data = {};
    let isFailOpen = false;
    const next = /* @__PURE__ */ __name(async (input, init) => {
      if (input !== void 0) {
        let url = input;
        if (typeof input === "string") {
          url = new URL(input, request.url).toString();
        }
        request = new Request(url, init);
      }
      const result = handlerIterator.next();
      if (result.done === false) {
        const { handler, params, path } = result.value;
        const context = {
          request: new Request(request.clone()),
          functionPath: path,
          next,
          params,
          get data() {
            return data;
          },
          set data(value) {
            if (typeof value !== "object" || value === null) {
              throw new Error("context.data must be an object");
            }
            data = value;
          },
          env,
          waitUntil: workerContext.waitUntil.bind(workerContext),
          passThroughOnException: () => {
            isFailOpen = true;
          }
        };
        const response = await handler(context);
        if (!(response instanceof Response)) {
          throw new Error("Your Pages function should return a Response");
        }
        return cloneResponse(response);
      } else if ("ASSETS") {
        const response = await env["ASSETS"].fetch(request);
        return cloneResponse(response);
      } else {
        const response = await fetch(request);
        return cloneResponse(response);
      }
    }, "next");
    try {
      return await next();
    } catch (error) {
      if (isFailOpen) {
        const response = await env["ASSETS"].fetch(request);
        return cloneResponse(response);
      }
      throw error;
    }
  }
};
var cloneResponse = /* @__PURE__ */ __name((response) => (
  // https://fetch.spec.whatwg.org/#null-body-status
  new Response(
    [101, 204, 205, 304].includes(response.status) ? null : response.body,
    response
  )
), "cloneResponse");
export {
  pages_template_worker_default as default
};
/* --- security wrapper: headers + same-origin + CSRF (item 03) --- */
var __innerFetch = pages_template_worker_default.fetch;
var __CSRF = "mye_csrf";
function __secHeaders(h) {
  h.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  h.set("X-Content-Type-Options", "nosniff");
  h.set("Referrer-Policy", "no-referrer");
  h.set("X-Frame-Options", "DENY");
  h.set("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
  h.set("Permissions-Policy", "geolocation=(), camera=(), microphone=()");
  h.delete("Access-Control-Allow-Origin");
  return h;
}
pages_template_worker_default.fetch = async function (request, env, workerContext) {
  const url = new URL(request.url);
  const method = (request.method || "GET").toUpperCase();
  const jsonDeny = (body, status) => new Response(JSON.stringify(body), { status: status, headers: __secHeaders(new Headers({ "content-type": "application/json" })) });
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    const origin = request.headers.get("Origin") || "";
    if (origin && origin !== url.origin) return jsonDeny({ ok: false, error: "origin" }, 403);
    if (url.pathname !== "/api/login") {
      const cookie = request.headers.get("Cookie") || "";
      const m = cookie.match(/(?:^|;\s*)mye_csrf=([^;]+)/);
      const token = request.headers.get("X-Mye-Csrf") || "";
      if (!m || !token || m[1] !== token) return jsonDeny({ ok: false, error: "csrf" }, 403);
    }
  }
  const res = await __innerFetch(request, env, workerContext);
  const h = __secHeaders(new Headers(res.headers));
  const ct = h.get("content-type") || "";
  const hasTok = (request.headers.get("Cookie") || "").indexOf(__CSRF + "=") >= 0;
  if (ct.indexOf("text/html") >= 0 && !hasTok) {
    const tok = crypto.randomUUID();
    h.append("Set-Cookie", __CSRF + "=" + tok + "; Path=/; Secure; SameSite=Strict; Max-Age=604800");
  }
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
};
