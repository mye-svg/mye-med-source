# The repo cannot reproduce the running deployment (site Functions)

Found 2026-12-14 while adding runtime error reporting. Not a theory: this is what the live site
answers, and what the repo holds.

## The gap

The live site gates `/dl/` — the paid lesson PDFs — with a Pages Function that is **not in this
repository**. `site/functions/` holds `apk/`, `exe/`, `gha.js`, `lv.js`, `media/manifest.js`,
`paid-packs/[[path]].js`, `pv.js`. There is no `dl/` file, and no `_middleware.js`.

Evidence, taken from outside on 2026-12-14:

```
GET https://mye-med.pages.dev/dl/msk-ch1-p1-L1.pdf
401  {"ok":false,"error":"paid","msg":"الملف ده ضمن قسم مدفوع…","subscribe":"/sub"}
     www-authenticate: Bearer
GET https://mye-med.pages.dev/dl/nope.pdf
404  Not found          ← the gate knows which files exist, so it is code, not a static rule
```

Reproduce it in five seconds — the repository side:

```
$ git ls-tree -r origin/main --name-only site/functions
site/functions/apk/[[path]].js
site/functions/exe/[[path]].js
site/functions/gha.js
site/functions/lv.js
site/functions/media/manifest.js
site/functions/paid-packs/[[path]].js
site/functions/pv.js          ← seven files, no dl, on every branch and in the whole history
$ git log --all --oneline -- '*functions/dl*'
(empty)
$ grep -rl 'ضمن قسم مدفوع' .
(only this document)
```

And the live side, from outside: `/dl/msk-ch1-p1-L1.pdf` → 401 `{"error":"paid"}`, while
`/dl/nope.pdf` → 404 `Not found` in `text/plain` — a function's 404, not the site's HTML 404 page.
A gate that knows which files exist is code, and that code is not in this repo.

### How to tell a Function's 404 from the site's 404

A Pages 404 is the site's own page: `text/html`, `<html lang="ar" dir="rtl">`. A Function that
declines answers `text/plain` `Not found`, or JSON. Three requests settle whether a path is handled
by code:

| request | answer on 2026-12-14 | what it shows |
| --- | --- | --- |
| `/dl/msk-ch1-p1-L1.pdf` | 401 `{"ok":false,"error":"paid",…}` | something gates a name it knows |
| `/dl/nope.pdf` | 404 `text/plain` `Not found` | the same code answers for a name it does not know |
| `/dl/index.html` | 404 `text/plain` `Not found` | not a static directory either |

An HTML 404 means the site fell through to static. A plain-text or JSON answer means code — and if
that code is not in the repo, the deployment is ahead of it. Run the same three against a preview:
that is how a repo-only bundle gave itself away, answering 404 to `/gha` where production answers
401.

A bundle built from `site/functions/` has no such gate. **Publishing a mirror rebuilt from the repo
would serve those PDFs to anyone.**

## The second half of the same problem

`tools/rebuild_deploy_dir.py` rebuilds the mirror by downloading every file in the current
deployment. On 2026-12-14, **1,785 of the 16,252 files could not be downloaded**: the `/dl/*.pdf`
files (401, behind the gate above) and about fifty HTML paths that answer 308 to their extensionless
form. So the mirror is not only missing Functions — it is also missing files, and step 6's deletion
gate would either stop the publish or, if bypassed, delete them from production.

## What this means in practice

- **Do not publish the site from this repo until the deployed Functions source is recovered into
  `site/functions/`.** The paid content being exposed is worse than any fix being late.
- Recovering it is the fix: read the deployed bundle (Pages API or the dashboard's Functions view),
  copy the `/dl` gate into `site/functions/dl/[[path]].js`, and prove it with the two requests above
  on a preview before anything goes to `main`.
- The `/paid-packs/` gate is in the repo and is not affected; the gap is `/dl/` specifically, and
  anything else that shipped without landing in git. The `errors-preview` deployment on 2026-12-14
  showed exactly what a repo-only bundle does: `/gha` answered 404 there while production answered
  401.

## The safe way to ship a small change while the gap exists

A Pages deployment can be created from a **manifest**: a map of path → content hash, where the blobs
for every unchanged path are already in the project's asset store. Only the changed files need
uploading. This changes exactly what you list and keeps every other file, byte for byte, without
needing a complete local mirror.

```
JWT=$(curl -s -H "Authorization: Bearer $CF" \
  "https://api.cloudflare.com/client/v4/accounts/$ACC/pages/projects/mye-med/upload-token" | jq -r .result.jwt)
# upload only the changed files; the key is the md5 of the file's bytes
curl -s -X POST -H "Authorization: Bearer $JWT" -H 'content-type: application/json' \
  --data-binary @upload.json https://api.cloudflare.com/client/v4/pages/assets/upload
# then create the deployment from old manifest + the new keys, as a multipart form field
curl -s -X POST -H "Authorization: Bearer $CF" \
  -F "branch=<preview-branch>" -F "manifest=<manifest.json" \
  "https://api.cloudflare.com/client/v4/accounts/$ACC/pages/projects/mye-med/deployments"
```

Two hard limits, both learned the hard way on 2026-12-14:

- A deployment created this way **carries no Functions** unless you also pass `_worker.js` (the
  compiled bundle) in the same multipart request. That is fine for a preview and fatal for
  production while the bundle is unrecoverable.
- The manifest hashes are **not** md5 of the served bytes; do not try to recompute them for files you
  did not upload. Keep the existing value from the current deployment's `files` map.
