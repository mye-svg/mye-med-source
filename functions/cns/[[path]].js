// Serve the CNS 2 practical revision as a stable link.
//
// The document is 51,432,004 bytes and Cloudflare Pages refuses a deploy when any single file
// is over 25 MiB, so it cannot live in the static tree - the same constraint that made /exe and
// /apk stream their artefacts from a release asset instead. This route does exactly that for one
// named document on the cns2-v2 release.
//
//   /cns/CNS-2-Practical-all-images-notes-v2.pdf   -> the PDF, inline, range-capable
//   /cns/                                          -> the same PDF (the only document here)
//
// Anything else under /cns/ is a 404: a route that answers for any name is a route that hides a
// typo, and the name is the only thing a link has to be right about.
const REPO = "mye-svg/mye-med";
const TAG = "cns2-v2";
const NAME = "CNS-2-Practical-all-images-notes-v2.pdf";
let CACHE = { at: 0, id: null };

async function assetId(tok) {
  if (CACHE.id && Date.now() - CACHE.at < 300000) return CACHE.id;
  const r = await fetch("https://api.github.com/repos/" + REPO + "/releases/tags/" + TAG, {
    headers: { authorization: "Bearer " + tok, accept: "application/vnd.github+json", "user-agent": "mye-med" }
  });
  if (!r.ok) return null;
  const j = await r.json();
  const a = (j.assets || []).find((x) => x.name === NAME);
  if (!a) return null;
  CACHE = { at: Date.now(), id: a.id };
  return a.id;
}

export async function onRequest({ request, env }) {
  const u = new URL(request.url);
  const p = u.pathname.replace(/^\/cns\/?/, "");
  if (p) {
    const asked = decodeURIComponent(p.split("/").pop());
    if (asked !== NAME) return new Response("Not found", { status: 404 });
  }
  const rng = request.headers.get("range");
  const toks = [env && env.GH_MEDIA_TOKEN, env && env.GH_MED_TOKEN].filter(Boolean);
  let up = null;
  for (const tk of toks) {
    const id = await assetId(tk);
    if (!id) continue;
    const h = new Headers({ authorization: "Bearer " + tk, accept: "application/octet-stream", "user-agent": "mye-med" });
    if (rng) h.set("range", rng);
    const first = await fetch("https://api.github.com/repos/" + REPO + "/releases/assets/" + id, { headers: h, redirect: "manual" });
    const loc = first.headers.get("location");
    if (!loc) { if ([401, 403, 404].includes(first.status)) continue; up = first; }
    else { const h2 = new Headers(); if (rng) h2.set("range", rng); up = await fetch(loc, { headers: h2, redirect: "follow" }); }
    break;
  }
  if (!up || [401, 404].includes(up.status)) return new Response("Not found", { status: 404 });
  const o = new Headers();
  for (const k of ["content-length", "content-range", "etag", "last-modified"]) {
    const v = up.headers.get(k); if (v) o.set(k, v);
  }
  o.set("content-type", "application/pdf");
  o.set("content-disposition", 'inline; filename="' + NAME + '"');
  o.set("accept-ranges", "bytes");
  o.set("cache-control", "public, max-age=3600");
  o.set("x-robots-tag", "noindex, noarchive");
  return new Response(request.method === "HEAD" ? null : up.body, { status: up.status, headers: o });
}
