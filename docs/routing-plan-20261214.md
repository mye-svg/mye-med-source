# Routing plan: stop ordinary downloads spending Function invocations

Status: PROPOSAL. Nothing here is deployed. The owner approves plans before builds.

## The input that decides everything, and the fact that two files disagree

Two different `_routes.json` are in play, and they differ on the one line that matters:

| where | exclude list contains `/packs/*` | functions |
|---|---|---|
| `build` (local, the tree every deploy today shipped) | NO | 16 |
| `origin/build` (what the CI bot deploys from) | YES | 16 |
| `origin/main` (what the docs lane reads) | YES | 7 |

So the docs lane is reading a stale mirror: `origin/main` carries 7 Functions and no `pf`
route at all. `/pf` is implemented by `site/functions/pf/[[path]].js` (22,228 bytes), which
exists on `build` and `paywall-source` and in the deploy tree, and not on `origin/main`.

The deployed file cannot be fetched (`/_routes.json` answers 404 - Pages consumes it at build
time), so the routing a deployment runs can only be established by lineage: every deploy
since about 10:20 today came from the local `build` tree, which does **not** exclude
`/packs/*`. That means those deploys moved `/packs/*` **into** the Functions router, so since
then every pack zip - up to 21 MB - and every `/packs/index/*.json` has been a Function
invocation. Before that, CI deploys carried the `/packs/*` exclusion.

Two lineages disagreeing about the same file is the release-engineering bug underneath the
quota question: whoever deploys decides how much traffic costs an invocation. It has to be
resolved before any routing plan ships.

## What we can and cannot measure

Cloudflare's Pages dataset (`pagesFunctionsInvocationsAdaptiveGroups`) exposes only
`scriptName`, `status`, `date`, `datetime`. **There is no path dimension**, so "how many
invocations came from each prefix" cannot be read from analytics. The split has to be
measured another way - and the cheapest instrument is the change itself: ship the routing
change and read the new daily total.

## The constraint that bites first

Wrangler refuses a `_routes.json` whose exclude list holds a splat rule and a more specific
rule at once: "Overlapping rules found. Please make sure that rules ending with a splat
(eg. \"/api/*\") don't overlap any other rules (eg. \"/api/foo\")". So `/packs/*` and
`/packs/index/*` can never both be excluded. With the gate staying routed under `/packs/*`,
`/packs/index/*` is the one that can be excluded, and it is.

## Options

**A. Invert the include list to the real Function routes.** Replace `include: ["/*"]` with the
routes that actually need a Function: `/pf/*`, `/dl/*`, `/dlc`, `/apk/*`, `/exe/*`, `/gha`,
`/lv`, `/pv`, `/report`, `/media/*`, `/packs/*`, `/paid-packs/*`, `/tools-audit/*`, and `/`
(which `functions/index.js` serves). Everything else is static by default, forever.
Cost: one file, one deploy, 14 verification requests. Failure mode: a route left out silently
stops its Function - a forgotten `/dlc` stops counting downloads, a forgotten `/report` stops
reports - so the route list must be generated from `functions/` and each one requested after
the deploy.
Saves: every static path not already excluded, today `/notes/*` (the book PDFs) above all.

**B. Keep the catch-all and exclude the provably free prefixes.** Two lines: `/notes/*` and
`/packs/index/*`. Neither is gated by anything, neither can leak a paid file.
Cost: one line each, no deploy risk. Failure mode: none beyond losing the middleware's
security headers on those paths (the CSP and HSTS headers come from `_headers` there instead).
Saves: the book PDFs and the per-screen catalogue JSON - real, but smaller than A.

**C. Exclude `/packs/*` wholesale.** This is the one the owner already warned about: the paid
gate *lives* at `/packs/*` (`functions/packs/[[path]].js` reads `data/paid-parts.json` and
refuses paid parts). Excluding the prefix removes the gate and re-opens exactly the leak the
outage just demonstrated. Only viable after the gate moves to a route that is not `/packs/*`
(every paid artefact under `/paid-packs/` only), and only after the edge cache entries for the
moved parts expire. Recommend against until then.

**D. Workers Paid.** The 100,000/day limit is a Free-plan limit; the paid plan has no request
limit. This is money and therefore the owner's decision alone. It ends this class of failure
rather than trimming it.

## Recommendation

1. **B at the next reset** - two lines, no risk, buys headroom immediately.
2. **A next**, generated from `functions/` and verified route by route. This is the real fix:
   static files stop costing invocations by construction rather than by a list someone has to
   remember to extend.
3. **C only** after the paid gate no longer lives under `/packs/`.
4. **D is the owner's call** and should be put to him plainly, because it is the only option
   that removes the ceiling instead of managing it.

Also worth turning off regardless: preview deployments. They consumed 62,648 invocations on
8 Dec and 1,827 today, and nothing user-facing depends on them.

## The risk every option carries

Any change here can move a paid file from behind a gate to in front of it. The check that
catches it is the one added today: `paid_refuse` in `tools/deploy/pages_deploy.sh` fails the
deploy if a paid path answers 200. It must run against every routing change before it ships.
