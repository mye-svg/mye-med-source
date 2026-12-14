# Deploy from the tree, never from a checkout

Written 14 Dec 2026, after the paywall question was asked and answered.

## The rule

**Only /tmp/msk22 is a deployable source.** `tools/deploy/mirror.conf` pins
`MYE_MIRROR_DEFAULT=/tmp/msk22`, and `pages_deploy.sh` runs wrangler from inside that directory so
wrangler resolves `functions/` from the working directory.

## Why a checkout is not

`/tmp/src` (the git repo, any branch) has **no `functions/` directory at all**. The deploy tree carries
the whole Functions bundle:

- `functions/dl/[[path]].js` - the paid-lesson gate: fail closed with no map, 404 for a name not in
  `data/dl-map.json`, 401 without an active session for a paid part, logged refusals.
- `functions/packs/[[path]].js`, `functions/paid-packs/[[path]].js`, `functions/pf/[[path]].js`,
  `functions/media/`, `functions/apk/`, `functions/exe/`, `functions/lv.js`, `functions/report.js`,
  `_middleware.js`.

A Pages deploy replaces the whole Functions bundle. Deploying a checkout therefore **deletes every
Function on the site**, and the paid library goes back to being static files anyone can fetch by name.

## The second line, which does survive a bad deploy

`_redirects` in the tree blocks the paid paths before anything else runs, so the leak is not immediate
even without Functions:

    /dl/msk-*             /dl/_blocked 302
    /paid-packs/*         /dl/_blocked 302
    /packs/msk-*          /dl/_blocked 302
    /packs/pgnutrition-*  /dl/_blocked 302

Proof while Functions were down (14 Dec, 19:02 EET): `/dl/msk-ch1-p1-L1.pdf` -> 302 `Location:
/dl/_blocked`; `/paid-packs/msk-ch1-p1.zip` -> 302; `/packs/msk-ch1-p1.zip` -> 302. There are 51
`msk-*` files in `/dl/` and no `pgnutrition` files there.

That line is a stopgap with its own removal condition, written at the top of `_redirects`. It is not
a substitute for the Functions.

## Before any deploy, prove the source

    ls functions/ | head        # in the directory you are about to deploy
    grep -c '^/dl/msk' _redirects

If `functions/` is missing or empty, stop: you are about to unpublish the paywall. Nothing in the tree
will warn you, and the deploy will report success.
