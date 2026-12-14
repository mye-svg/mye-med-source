# `.assetsignore` is not honoured by this pipeline

Measured 14 Dec 2026, after the 10:20 deploy (production 869e2500):

- `.assetsignore` in the deploy tree lists `practical/img/` and `.wrangler/`.
- The deployment's own file map still contains **1,172** paths under `/practical/img/` and **17** under `/.wrangler/`.
- `https://mye-med.pages.dev/.assetsignore` serves both lines as content.

So the file ships, and nothing reads it. Any lane that relies on it for exclusion is relying on
nothing, and the failure is silent: the deploy succeeds and the excluded files are published anyway.

**What works instead:** exclusion from the tree. A file that is not in the directory handed to
`wrangler pages deploy` is not in the deployment. On 14 Dec 2026 the 17 `.wrangler/` paths were moved
to `/tmp/removed-from-site-103611/.wrangler` (reversible with a single `mv`) so that the next deploy
drops them from the site; `tools/deploy/live_files.py --allow-missing` lists them by name as approved
removals rather than as deletions.

The 1,172 `practical/img/` files are supposed to be in the deployment. The line claiming otherwise is
the defect, not the files.
