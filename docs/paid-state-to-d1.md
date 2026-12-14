# Moving activation codes and payment approvals off KV (shape, 14 Dec 2026)

Status: PLAN. Nothing built. Goes in the window after the one that ships the counter.

## Why

KV on the Workers Free plan allows 1,000 writes to different keys per day. The download counter
wrote three keys per download, and this account has now spent that ceiling twice: 33,962 writes on
13 Dec and 7,186 by 09:00 on 14 Dec. Past the ceiling the write fails with error 10048 while reads
keep working, so the visible symptom is a student paying and the activation write silently not
landing.

## What is actually in the code today

There is no binding called `PAIDKV` anywhere in this repository. `bot/wrangler.toml` binds `KV` to
namespace `86cadc82bde646d089bcf54799da57d3` (medmaster-bot-kv), and the payment and activation keys
live there: `pay:cfg`, `pay:no:*`, `pay:ok:*`, `pay:nr:*`, `pay:lastnotify`, `pay:img:*`. The panel
project (`mye-ctl-02372ecdc6cf`) has no source in this repository, so if the panel writes KV directly
under its own binding name, that code has to be changed too - and that is the one thing this plan
cannot see.

## The shape

Same pattern as the counter, so it is reversible by removing one binding rather than by a cutover:

1. **Tables** in the D1 database (`mye-downloads` or a second database; the free plan allows 10):

       CREATE TABLE IF NOT EXISTS codes (
         code TEXT PRIMARY KEY, kind TEXT, created_at TEXT, issued_by TEXT,
         used_at TEXT, used_by TEXT, note TEXT);
       CREATE TABLE IF NOT EXISTS approvals (
         id TEXT PRIMARY KEY, phone TEXT, plan TEXT, amount INTEGER, status TEXT,
         created_at TEXT, decided_at TEXT, decided_by TEXT, ref TEXT);

2. **Writes go to exactly one store** - D1 when the binding exists, KV when it does not. Never both,
   or the two diverge and nobody can say which is true.
3. **Reads try D1 first, then KV**, so a code issued before the move still redeems after it.
4. **Backfill once**, idempotent: read `pay:no:*` and `pay:ok:*` from KV and `INSERT OR IGNORE` a row
   each. KV stays untouched as the record until D1 has served real traffic for a day.
5. **Revert** = remove the D1 binding. The code falls back to KV exactly as it behaves today.

## What the move buys, in ceilings

| | KV free | D1 free |
|---|---|---|
| Writes | 1,000 different keys/day | 100,000 rows written/day |
| Reads | 100,000/day | 5,000,000 rows read/day |
| Storage | 1 GB/account | 500 MB per database, 5 GB/account |

Source: developers.cloudflare.com/kv/platform/limits/ and
developers.cloudflare.com/d1/platform/pricing/.

One constraint to respect: the free plan allows 50 queries per Worker invocation, so a flow that
writes several rows should batch them into one statement.

## The proof, both directions

- a code issued into D1 redeems once, and a second redemption is refused;
- a code that exists only in KV still redeems (the read fallback);
- an approval written in D1 is read back by the panel;
- with the D1 binding removed, the same flow still works on KV.
