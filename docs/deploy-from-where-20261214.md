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

## The branch is load-bearing (15 Dec 2026)

Two lanes disagreeing about whether the repo has the /dl gate cost an hour tonight, and both were
right about their own tree. The repo's default branch is `main`, and `main` does not carry the
Functions the site runs.

Measured 15 Dec 2026, verbatim:

    $ git ls-tree -r origin/main --name-only site/functions
    site/functions/apk/[[path]].js
    site/functions/exe/[[path]].js
    site/functions/gha.js
    site/functions/lv.js
    site/functions/media/manifest.js
    site/functions/paid-packs/[[path]].js
    site/functions/pv.js

Seven files, no `dl`, no `_middleware.js`, no `pf`, no `packs`. On `origin/build` the same command
lists sixteen, `site/functions/dl/[[path]].js` among them, byte-identical to the file in the deploy
tree (sha256 `6121677eea62f2609a5d08bb912a343e4a8798de2919182fa5d4ed552c06c140` both sides). The two
branches have diverged in both directions; see `branches-what-reads-what.md` for which lane reads
which.

**A clone, a fresh fetch or a `git checkout` with no branch named gives you `main`.** Anything that
builds a site bundle from a checkout without naming `build` gets a site with no paid-lesson gate, no
lesson reader and no pack handler. That is the trap, and it will catch the next person who reads a
README instead of this file.

Three rules follow, and the first two are enforced rather than remembered:

1. **The deploy tree's root is the site tree, not the repo root.** The repo keeps the site under
   `site/`; `functions/`, `packs/`, `dl/`, `version.json` and `practical/data.json` sit at the root of
   the tree that is uploaded. A checkout of either branch is not a deployable tree.
2. **`publish.sh` refuses before upload** (exit 28) unless the tree carries `functions/dl/[[path]].js`,
   `functions/_middleware.js`, `functions/pf/[[path]].js` and `functions/packs/[[path]].js`, and
   (exit 29) unless it has `version.json`, `practical/data.json`, at least 1,000 pack zips and at least
   100 files in `dl/`. A seven-Function checkout fails the first; a partial checkout fails the second.
3. **Prove the bytes before you trust a tree.** Every file in `<tree>/functions` must hash-match
   `git show origin/build:site/functions/<rel>`. Three differences are expected and are not drift in
   shipped code: `_middleware.js` carries the restore marker `MYE_FUNCTIONS_BUILD` in the deployed tree
   only, `dlc.js` differs by a comment block, and `dlc.test.mjs` is repo-only.

## The deployed tree can run ahead of the repo, and that is a revert waiting to happen

A fix deployed from the tree before it is committed leaves the repo describing a site that is older
than the one students are using. On 15 Dec the live tree carried the `/pf` Range support and the
`/exe/latest.yml` exclude in `_routes.json`, and `origin/build` carried neither: a publish from
`origin/build` as it stood would have taken lesson resume away again and 404'd the Windows update feed
behind a Function. Neither symptom would have been connected to a deploy for days.

Both were committed from the deployed tree byte for byte (`1081b83`) before anything published.

**Commit what is live before publishing anything.** A publish built from a repo that is behind the
site is a revert, and it will not look like one.

Also: a push to `build` starts the Windows CI run (`.github/workflows/win-build.yml`), so a doc-only
commit on this branch is not free.
