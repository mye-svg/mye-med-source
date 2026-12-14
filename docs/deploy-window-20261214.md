# The deploy window after the 14 Dec Pages Functions outage

## Why the site went dark (established 11:31)

The account is on the Workers Free plan, whose daily request limit is 100,000 for the whole
account, resetting at midnight UTC. Pages Functions invocations count toward it and are
counted in a separate dataset from the named workers - pagesFunctionsInvocationsAdaptiveGroups,
not workersInvocationsAdaptive. Measured: 13 Dec 103,740, 14 Dec 111,112 by 11:30, of which
mye-med's production worker alone was 109,181. Past the limit Cloudflare answers 1027 and
fails open: "Requests behave as if no Worker is configured" (workers/platform/limits), which
is exactly what we saw - static assets served, every Function bypassed, deployments still
reporting success.

So the window opens when the quota resets, 00:00 UTC (02:00 EET), not when anything is fixed.

## Spend the fresh quota carefully

Every probe in the window is a Function invocation against a budget that just refilled:
- the gates stage is about 2,032 requests. Run it once, and do not re-run it without changing
  something first.
- reader_coverage.py is 1,532. Run it once, after the deploy.
- /packs/*, /dl/*, /notes/* and /paid-packs/* are not in _routes.json's exclude list, so every
  static download is a Function invocation too. Excluding those four prefixes is the change
  that stops normal traffic from spending the quota, and it needs the owner's word.


Everything below happens in one window, once /apk stops answering the static 404 and
/pf/ serves again. Nothing here runs before that.

## FIRST VERIFICATION AFTER THE DEPLOY: the app is downloadable again

Today nobody can install or update the app: /apk/* and /media/manifest are Functions and the
Functions are dead. That outranks every content item. The moment the window's deploy lands, before
anything else is called done:

    /apk/mye-med-android-9.0.86.apk   must be 200 with content-length 78,036,746
    /media/manifest                   must not be the static 404
    /apk/mye-med-android-9.0.89.apk   must be 200 with content-length 139,041,142

(asset sizes read from the mye-svg/mye-med release assets: android-v9.0.86 and v9.0.89).
If /apk is still 404 after the deploy, stop and report that instead of continuing down the list.

## What ships

1. Pharm ch1 + ch2 and their books.json numbers, one change:
   notes/MYE-pharm-ch1-v3.pdf (1,936,590 B, 101 pages, sha256 77d04010...)
   notes/MYE-pharm-ch2-v2.pdf (2,224,011 B, 111 pages, sha256 38c29349...)
   notes/books.json: ch1 p=101 f=notes/MYE-pharm-ch1-v3.pdf s=1.9 MB;
                     ch2 p=111 f=notes/MYE-pharm-ch2-v2.pdf s=2.2 MB
   The old files stay in the tree. Nothing is deleted.
2. The Sakina batch: ten assets already in release tag sakina-v1, five entries already in
   data/sakina-videos.json (117 videos).
3. The /pf/* stopgap line removed from _redirects. The paid block lines stay.
4. The download counter on D1: functions/dlc.js (commit 542d274) plus a new D1 binding.

The counter is its own commit and its own concern. Reverting it does not touch the pharm
files, and reverting pharm does not touch the counter.

## NOT TONIGHT: the four emergency redirects come out after the paid direction is proven

The 11:12 rules that stopped the leak also stop a paying student: a `_redirects` rule runs before
any Function, so no session check happens at all. They must come out eventually, but NOT in the
02:00 window. The only proof that a paid session opens a paid part is a paid session, and there is
none available at two in the morning: the owner is asleep, and minting a token is a production
write that needs his word. Removing them on an unproven assumption is how the lockout becomes
permanent. So:

1. 02:00 window: everything below runs, and these four rules stay. Anonymous stays refused, which
   is the safe direction, and the paid direction is no worse than the outage already made it.
2. Morning, at a humane hour: one tap from him - open one paid part in the app and say whether it
   arrives.
3. The moment that comes back working, remove the four rules and prove the anonymous direction
   again on the same tree.

The four that come out later:

    /dl/msk-*            -> remove (the /dl function gates it)
    /paid-packs/*        -> remove (functions/paid-packs gates it)
    /packs/msk-*         -> remove (functions/packs isPaid() gates it)
    /packs/pgnutrition-* -> remove (same)

These stay, because no Function covers them: /packs/video-links/msk.json,
/packs/video-links/pgnutrition.json, /packs/qbank/msk.json, /packs/index/msk.json,
/packs/index/msk.json.bak.rows, /packs/index/pgnutrition.json, /packs/les/msk.json,
/packs/les/pgnutrition.json, /packs/library/Modules%20and%20Rounds/MSK/*.

Proof, both directions on the same tree:
- anonymous request to one paid /dl path and one paid pack zip: the refusal must now come from the
  Function (401 from the gate), not from a 302 to /dl/_blocked;
- the same request with a paid session: the file arrives.

The window's success criterion is that pair, not "the deploys succeeded".

## Counter: exact steps

a. Create the database:
   POST /accounts/<acct>/d1/database  {"name":"mye-downloads"}
   Record the uuid.
b. Create the table (wrangler d1 execute, or the HTTP query endpoint):
   CREATE TABLE IF NOT EXISTS dl_count (
     k TEXT PRIMARY KEY,
     n INTEGER NOT NULL DEFAULT 0,
     updated_at TEXT
   );
c. Add the binding WITHOUT touching anything else. GET the project, copy
   deployment_configs.production exactly, add one key, PATCH that one object back:
   d1_databases: {"DL_D1": {"id": "<uuid>"}}
   Then GET again and diff against the saved copy: the only difference must be
   d1_databases. If any other field moved, undo the PATCH before deploying.
d. Deploy. Then prove:
   - one download from the app increments dl:tot:pack by exactly 1 (read the row before
     and after; the reply must say store:"d1");
   - remove the binding (or simulate failure) and confirm the same request answers
     store:"kv" and KV's dl:tot:pack increments. Restore the binding afterwards.

## Reverting the counter in one step

Remove the DL_D1 binding from the project's production config. The code falls back to KV
on its own - no redeploy, no data loss, and counting continues in KV exactly as before.
Do not remove the KV keys or the AUDIT_KV binding until D1 has counted real downloads on
the live site for a full day.

## Option A, last and separate

Prepared in `tools/deploy/_routes.optionA.json` (generated from `site/functions`, 14 routes) and
`tools/deploy/verify_routes.py` (one request per route, no redirect following).

Two things learned while preparing it:
- **`/` stays in the include list.** The root page is a Function today and takes its security
  headers from `_middleware.js`, whose CSP allows `https:` broadly. A static root would take
  `_headers` instead, whose CSP allows only `accounts.google.com` and `gstatic`, so anything the
  homepage loads from another https host would start being blocked. Changing that CSP is its own
  decision, not a side effect of a routing change.
- **The verifier must not follow redirects.** Its first version followed the 302 to
  `/dl/_blocked` and reported 404 for every paid path - which reads as "the block is gone" when
  the block is working. A 302 on a paid path is a correct answer.

Order: run the verifier once with Functions up and option A not yet shipped, save that output,
then ship option A, run it again, and diff. Anything that differs is option A's doing. If a
route fails, revert that commit alone.
