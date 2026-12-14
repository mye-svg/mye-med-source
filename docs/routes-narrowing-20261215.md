# Narrowing the Functions router, 15 Dec 2026

## The fault

`_routes.json` was `include: ["/*"]` with 68 `exclude` entries. In Pages that means every
request that is not one of those 68 prefixes is handed to the Functions worker: the worker
runs, `_middleware.js` copies the response and adds headers, and only then is the static file
served. So a plain page view, a service-worker fetch, an `/apk` download and a `/packs` zip
were all one Function invocation each.

The account is on Workers Free: 100,000 requests per UTC day, shared by every Worker and every
Pages Function, reset at 00:00 UTC. Measured invocations:

| day | Pages Functions invocations |
| --- | --- |
| 2026-12-13 | 102,073 |
| 2026-12-14 | 109,181 |

On 14 Dec the running total passed 100,000 between 08:30Z (98,774) and 09:15Z (109,181), so the
Functions stopped serving at about 09:00-09:15 UTC (11:00-11:15 EET) and every Function-backed
route has answered Cloudflare's 1027 page since. Static files kept serving, which is why the
site looked up while `/apk`, `/pf`, `/exe`, `/gha` returned the static 404.

## The audit

32 top-level entries in the deployed tree were routed through the Function; 66 were excluded.

Of the 32, only these need code to run:

    /apk/*  /dl/*  /dlc  /exe/*  /gha  /lv  /media/manifest  /packs/*  /paid-packs/*
    /pf/*   /pv    /report  /tools-audit/*

The other 19 are static files that were paying for an invocation:

    404.html a.html auth-bridge.html boot.html content-removal.html cookies.html drugs.html
    ext-signin.html hop.html index.html layers.html notes.html player-mock.html privacy.html
    pro.html refund.html stickers.html sub.html terms.html tools.html vh.html
    sw.js report.js (stale copy) _headers _redirects _routes.json .assetsignore

The root `/` was routed for one reason, recorded in `functions/index.js`: the security headers
had to come from `_middleware.js` because the author believed `_headers` does not apply to
routed responses. It applies to static ones. Proved on the live site during the outage, when
`/` was served static: `content-security-policy`, `strict-transport-security`,
`permissions-policy`, `referrer-policy`, `x-content-type-options`,
`cross-origin-opener-policy` and `x-permitted-cross-domain-policies` were all present, from
`_headers`. So `/` no longer needs the router either.

## The change

`tools/deploy/_routes.canonical.json` is now an include list of 13 entries, no excludes, and
`site/_routes.json` carries the same list. `check_routes.py --write` copies it into the build
tree and the deploy refuses when the tree and the canonical list disagree.

Nothing about paid protection changed. `_redirects` runs before any Function, so the 302 blocks
on the paid names behave exactly as before, and `/dl/*`, `/packs/*`, `/paid-packs/*` and `/pf/*`
all stay routed, so the session gate on each of them still runs.

Cache headers were already in `_headers` for the heavy static paths (`/js/app-*.js` and
`/qp/*` immutable, `/packs/*` private 1800, `/dl/*` immutable, `/practical/*` no-cache,
`/index.html` and `/` revalidate). With those paths now excluded, a repeat fetch is answered by
the edge and costs no invocation.

## What is left to prove, after the 00:00 UTC reset

1. `verify_routes.py` - one request per route, root headers present, no paid path 200.
2. The invocation count per hour against the same hour of 14 Dec, and the projected daily
   ceiling from that.

## The CSP question this raised

Moving the HTML pages off the router also moved them from `_middleware.js`'s CSP to the one in
`_headers`, and the two are not identical: `_headers` allows no third-party script host except
Google's sign-in origins, while `_middleware` allows any `https:` script. Checked against every
HTML page in the tree: there is no external `<script src>` and no external stylesheet at all
(the only external hosts are links, plus Google sign-in, fonts and iframes, all permitted by
`frame-src https:`). So the tighter CSP is safe for these pages, and it is the one the site has
been serving all day while the Functions were down.

## Self-maintaining

`check_routes.py` now derives every route from the `functions/` tree and refuses the deploy when
one of them has no include entry. `functions/index.js` ("/") is the single documented exception,
listed in `STATIC_BY_DESIGN`. A new Functions file can no longer be added without its route.
