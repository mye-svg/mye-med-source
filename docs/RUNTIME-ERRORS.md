# Runtime errors: capture, store, and the panel page

The panel's «بلاغات» page only knows what a student chose to report. This lane is the other half:
the failures nobody reported, captured automatically and grouped so one row is one distinct
failure rather than one row per hit.

Written 2026-12-14, the day it shipped.

## The path

```
page (js/err.js)  →  https://mye-errors.mye-med.workers.dev/report  →  D1 rt_errors
                                                                         ↓
panel page «🛠 الأخطاء اللي بتحصل فعلًا»  →  panel /api/rterrs|rterr|rterr-status  →  worker /list|/item|/status
```

- **No Pages Function is on this path.** The page posts cross-origin, straight to the worker, and
  the worker allowlists `mye-med.pages.dev` and its preview hosts by `Origin`. This was deliberate:
  the receiver must not share a failure domain with the site's own Functions, and on 2026-12-14 the
  account's free request quota proved that point by taking every Function down for hours.
- **The worker is `workers/mye-errors/`** (source in this repo, deployed by PUT of the module plus
  the D1 binding in metadata). Table `rt_errors` is created on first write.
- **Storage is D1, never KV.** The account's KV write budget is 1,000/day, shared with the panel's
  own reports, and it was already exhausted on the day this was built. D1 gives 100k row-writes/day.
- **Admin is the panel's own session.** `GET /api/errreps` answering 200 means a live panel session,
  so the worker asks the panel instead of holding a second copy of any secret.

## What the client sends

`{v, fp, k, msg, stack, file, line, col, path, ver, surf, lang, ts}` — and nothing else.

`fp` is a client hash of `kind | message | first 240 chars of stack | file:line`. The same failure
from fifty students is one row with `count: 50`, and a `versions` / `surfaces` map shows whether a
new build introduced it or an old one kept it.

## What it deliberately never sends

No account, name, email, phone, user id or device id. No lesson text, page content or typed input.
No cookies, no `localStorage`. Query strings are stripped from every URL. Emails, phone-shaped digit
runs, long hex and long tokens become `[email]`, `[number]`, `[hash]`, `[token]` **on the device,
before the request is built**, and again in the worker in case an old client is still out there.
Verified by sending a message containing an address and a phone number and reading the stored row
back as `[email] … [number]`.

## Surviving a bad connection

The report queues in `localStorage` and retries with a widening backoff (30 s, 2 m, 8 m, 30 m),
drops after 6 tries or 24 h, and flushes on `online`, on tab-visible, and by `sendBeacon` on
`pagehide`. Caps: 8 per session, 25 per day per browser, 15 in the queue, 6 KB per report. A page
stuck in a loop cannot flood the store.

## What a captured error looks like in the panel

Message, page path, surface (الموقع / ويندوز / أندرويد / البوت), version, count, first and last
seen, and the top of the stack behind «التفاصيل والستاك». Per row: بيتصلح, ✓ اتصلح, تجاهل. Filters
by status and by surface.

## Not built yet

- The bot worker does not report yet.
- The Android app is native Java and needs its own small reporter (the web client does not run there);
  the Windows app loads the live site, so it is already covered by `js/err.js`.
- The one-click «افتح إصلاح» action.

## Where it is deployed

- Worker: `mye-errors` (workers.dev subdomain on the MYE MED account).
- Panel: deployed with the panel project, source in `panel/`.
- Site: `js/err.js` plus one `<script>` tag in `index.html`. **Not yet published to production** — see
  `docs/DEPLOY-FUNCTIONS-GAP.md`. It is proven on the `errors-preview` deployment of the site.
