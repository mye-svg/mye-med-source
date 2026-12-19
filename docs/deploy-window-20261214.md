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
- Static bytes that no Function owns are still routed through one, because `_routes.json` includes
  `/*` and only 21 paths were excluded. That is now fixed: 68 excludes are staged in both the
  tree's `_routes.json` and `tools/deploy/_routes.canonical.json` (identical, 69 rules), every one
  checked to exist in the tree and to collide with no Functions directory. `/packs/*`,
  `/paid-packs/*`, `/dl/*`, `/apk/*` and `/pf/*` stay routed because they have Functions that must
  run. The pages (`index.html`, `a.html`, `boot.html`) stay routed for now: excluding them is the
  largest single saving left, but their CSP would come from `_headers` instead of the middleware
  and that deserves its own deploy and a render check, not a slot in this window.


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

## Added to the window after it was written (14 Dec, 16:00-16:20 EET)

Everything here is staged in the deploy tree and ships in the same deploy as the four items above.

5. Mutashabihat v5: packs/quran/mut.json replaced (1,999,421 B, sha256 7811c0a3...), the file it
   replaces kept at /tmp/mye/mut-live-20261214.json. The fetch in index.html, a.html and boot.html
   is versioned to /packs/quran/mut.json?v=5 and var STRONG_N is 2297 in all three - it was 2198 in
   index.html and 4509 in the other two, which made light mode empty on those pages.
   Verified before staging: all 5,311 texts byte-identical to q-all.json's Uthmani field, every
   group key present in v, no pair lost (all 10,382 current pairs still present somewhere).
6. Atlas: layers.js replaced (973,129 B, md5 e8efeab4..., previous kept at
   /tmp/mye/layers-live-20261214.js) and cand/layers/descriptions.json created (190,156 B,
   md5 bea85b58...). No versioned URL needed - /layers.js is max-age=0, must-revalidate and sw.js
   does not mention it. 636 of the 1,437 cards that open empty today get text.
7. The catalogue index, rewritten from the packs: content-index.json, 6,406,660 bytes. 1,278 of
   2,006 parts now match their pack exactly against 727 before; 2,161 lesson rows added across 523
   parts, 2,038 of them carrying "Lesson N" because the pack's member name carries no title. The
   index as it was is committed at tools/index/backup/content-index-20261214.json.gz. The 337 parts
   whose catalogue promises lessons the pack does not hold are untouched and wait on the owner.
8. Fifteen card credits corrected where the plate is original work and the record still named a
   photographer, plus practical/plate-patches.json (103 entries) as the record the patch pipeline
   must append to. tools/index/check_plate_credits.py reports 0 disagreements on the tree.

## Checks that must run in the window, once each

    tools/index/check_pack_members.py --tree <tree> --baseline tools/index/member-baseline.json
    tools/index/check_plate_credits.py --tree <tree>

Both exit 0 on the staged tree today. A miss after the deploy means the deploy carried a different
tree from the one that was checked, which is worth knowing before anything else is called done.

## Android 9.0.89, after the app is downloadable again (owner-authorised)

Order matters. Nothing here starts until /apk/mye-med-android-9.0.86.apk answers again.

1. The packages are signed with the SAME certificate, measured by extracting the v2 signer from
   both: sha256 B3:5EB2:52:F8:8C:24:8E:18:1A:E1:3F:0D:BD:AF:56:80:8B:4B:CE:D9:E2:3E:F2:6E:63:80:86:73:2B:0D:01,
   CN "MOHAMMED YOUSSEF", issued 27 Nov 2026. So the update installs over the installed app and
   needs no rebuild. 845c0267 is not a stale key at all: it is the SHA-256 of the SPKI of the RSA-3072
   manifest key, i.e. the key the site serves as version.json.rsa.pub and the key the
   published Android build pins in ContentUpdater.MANIFEST_PUBKEY_FP. It verifies the
   served version.json.rsa.sig over version.json's exact bytes (checked 19 Dec 2026).
   The Ed25519 key the site serves as version.json.pub is 209159e3, and on 19 Dec 2026
   its signature was stale - version.json was rewritten at 00:26 and the Ed25519 pair
   was still from 17 Dec 21:44. Signing now lives in tools/deploy/manifest_sign.py and
   pages_deploy.sh refuses to upload when either signature does not verify.
2. Publish the fields and sign, in one command, never by hand:
     python3 tools/deploy/release_android.py --tree /tmp/msk22 --version 9.0.89 --version-code 106 --apply
   It computes sha256/md5/size from the release asset, refuses a versionCode that is not above the
   current one, writes the fields, signs version.json with both keys over the exact bytes it wrote,
   exports both public keys (209159e3 for Ed25519, 27df86af for RSA-3072) and verifies both
   signatures again before exiting. Proved with --apply against a scratch copy of the tree.
3. python3 tools/deploy/verify_manifest_hashes.py - it downloads what version.json points at and
   refuses a release whose hashes do not match.
4. Deploy, then report the four fields and the verification output in the same message as the
   publish, not before it.
5. changelog_android_en/ar still describe 9.0.86 and are NOT rewritten here: the Arabic is the
   owner's and the English should say what changed in 9.0.89.

## 16:46 EET - credit addendum: merged but NOT applied

`/downloads/card-credit-clearing-patch-a18c3f77.json`, version `91e1cf39ba6d6d30`, class
`credit_cleared_for_original_plate`, 254 cards. It merges into `practical/plate-patches.json` cleanly
(103 -> 300 entries, 197 added, 57 updated, no duplicate card ids, every one of the 254 ending with an
empty `by` and `credit`, 253 of them clearing a real photographer's name).

It is NOT applied, and the staged tree stays at 103 patch entries with `check_plate_credits.py`
exiting 0. Merging the patch alone makes the gate exit 1 with **106 disagreements**, because the patch
file then says "recorded as original work" for cards whose rows in `practical/d/<subject>.json` and
`practical/data.json` still say "CC BY 2.0 by Ed Uthman". A patch record with no card row behind it is
the disagreement the gate exists to catch.

Applying it is a card-data pass: structural edits to rows in both files, 254 cards, 106 of which
currently disagree, with the gate and the licence tally before and after. It runs after the window, on
the dup-image lane's machine-readable row edits where they exist.

## Functions requests per day, for the closeout

7 Dec 86,925 | 8 Dec 81,093 | 9 Dec 62,113 | 10 Dec 67,363 | 11 Dec 80,316 | 12 Dec 84,269 |
13 Dec 103,740 (over the cap) | 14 Dec 111,112 (froze). A week between 60 and 110 thousand a day,
crossing the cap on the 13th: structural, not a bad day. The update check reads a static
`version.json`, so the traffic is the media proxy - `/gha`, `/lv`, `/media` - where
`LocalServer.java` serving 206 partial responses makes one play many invocations.

## 16:55 EET - standing instruction: no device work

Nothing touches Mohammed's Infinix phone: no install, no test, no adb, no settings change. If a build
needs to be tried on a device, that stops and goes to main. Applies to this window and after it.
