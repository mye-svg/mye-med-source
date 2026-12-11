# Pending security change: put /tools-audit behind the panel's login

Status: **not applied**. Written 2026-12-11 after a security audit of MYE_N.
Decision (owner side, 2026-12-11): keep the page open for now rather than take a
worker deploy today, and land this the next time the bot worker is deployed for a
real reason.

## What is wrong today

`site/functions/tools-audit/[[path]].js` answers `/tools-audit`, `/tools-audit/api/scan`
and `/tools-audit/api/fix` with no authentication at all. Its own header comment says it
is "reached through the admin panel proxy (x-ctl-auth)", but no such proxy exists: the
panel is a static page that links to the URL in a plain anchor, and nothing sends that
header. Anyone who guesses the path can read the content audit (card/part counts, broken
image names, phantom keys) and download a repair plan.

Read-only: `/api/fix` returns a JSON patch for download, it writes nothing. No user data,
no paid codes, no admin functions are exposed. That is why it is deferred rather than hot-fixed.

## Why a shared secret in the panel would not work

The panel has no server side (no `functions/` directory, `mye-ctl-02372ecdc6cf.pages.dev`
is static HTML behind a JS password gate). A secret embedded there is readable by anyone
who opens the panel's source. The secret has to live on a server, and the only server that
already authenticates the panel is the bot worker (`medmaster-bot`), which serves the panel
itself at `/admin/...` and gates `/admin/api/*` with the `ptok` cookie
(HttpOnly, Secure, SameSite=Strict).

Because the working panel is served by the worker on the same origin, a route there gets the
cookie for free. That is the shape below.

## The change, in three parts

### 1. Worker route (`bot/worker.js`)

Insert immediately **before** `if (_url.pathname.startsWith("/admin")) return panelHandle(req, env, _url);`

```js
if (_url.pathname === "/admin/api/audit" || _url.pathname.startsWith("/admin/api/audit/")) {
  if (!panelCookieOk(req, await panelTok(env))) {
    return new Response(JSON.stringify({ ok: false }), { status: 401, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  const rest = _url.pathname.slice("/admin/api/audit".length);
  const up = await fetch("https://mye-med.pages.dev/tools-audit" + rest + _url.search, {
    method: req.method === "POST" ? "POST" : "GET",
    headers: { "x-ctl-auth": String(env.AUDIT_KEY || ""), "content-type": req.headers.get("content-type") || "application/json" },
    body: req.method === "POST" ? await req.text() : undefined
  });
  return new Response(up.body, {
    status: up.status,
    headers: { "content-type": up.headers.get("content-type") || "text/html; charset=utf-8", "cache-control": "no-store" }
  });
}
```

`panelCookieOk` and `panelTok` are already module-scope functions in that file.

### 2. Pages function guard (`site/functions/tools-audit/[[path]].js`)

First two lines of `export async function onRequest(context) {`

```js
  const key = context.env && context.env.AUDIT_KEY;
  if (!key || context.request.headers.get("x-ctl-auth") !== key) return new Response("not found", { status: 404 });
```

404 rather than 401 so an outsider cannot tell the page exists.

Also change the two fetch calls in the page script from absolute to relative, so they work
through the proxy path as well as directly:

- `fetch('/tools-audit/api/scan'` -> `fetch('./api/scan'`
- `fetch('/tools-audit/api/fix'`  -> `fetch('./api/fix'`

(Loaded at `/admin/api/audit`, `./api/scan` resolves to `/admin/api/audit/api/scan`, the
proxy strips `/admin/api/audit` and the Pages function sees `/tools-audit/api/scan`.)

### 3. Panel link

In the panel HTML served by the worker, change the audit anchor from `/tools-audit` to
`/admin/api/audit` (same origin, so the `ptok` cookie is sent).

## New secrets (same value in both places)

```
openssl rand -hex 32
```

- Pages project `mye-med` -> environment variable `AUDIT_KEY` (production **and** preview)
- Worker `medmaster-bot` -> secret `AUDIT_KEY`

## Deploy order (matters)

1. Set `AUDIT_KEY` on the Pages project, apply parts 2 and 3 of this patch, deploy Pages.
   From now the public `/tools-audit` answers 404 and the panel link is not updated yet, so
   the audit is briefly reachable from nowhere.
2. Set the `AUDIT_KEY` secret on the worker, then deploy the worker with part 1.
3. Deploy the panel HTML with the new link.
4. Verify (below). If any step fails, restore.

## Verify

- Outside, signed out: `curl -s -o /dev/null -w '%{http_code}' https://mye-med.pages.dev/tools-audit` -> `404`
- Panel, signed in: open the audit page from the panel; the scan table fills, and the fix
  button produces `repair.json`. Check both, not just the 404.
- Bot still alive: send the bot a real message and confirm a reply, and
  `getWebhookInfo` shows no `last_error_message`.

## Restore

- Worker: keep a copy of the current script before deploying (`GET /accounts/<acc>/workers/scripts/medmaster-bot`
  or the local `bot/worker.js` at the deployed revision) and `PUT` it back unchanged; the
  route disappears with it. Bindings do not change in this patch.
- Pages: remove the guard lines and redeploy.
- Panel: point the anchor back at `/tools-audit`.

## Until this lands

The page stays read-only and open. Nothing else on the site depends on it, and it exposes
no user data, no payment data and no admin action.
