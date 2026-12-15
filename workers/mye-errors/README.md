# mye-errors

Runtime error store behind the panel's «🛠 الأخطاء اللي بتحصل فعلًا» page.

- `POST /report` — public intake. Body: `{fp,k,msg,stack,file,line,col,path,ver,surf,lang,ts}`.
  Grouped by `fp` (a client hash of message + top frames), so one row is one distinct
  failure with a count, not one row per occurrence. Origin-checked (mye-med.pages.dev and
  its previews only), payload-capped at 6 KB, and scrubbed again server-side.
- `GET /list`, `GET /item?fp=`, `POST /status {fp,status}` — admin. Admin is the panel's
  own `/api/errreps`: a 200 there means a live panel session, so this worker never holds
  a second copy of the panel's secret.
- `GET /health`.

Deploy: `wrangler deploy` from this folder, or PUT the script through the API with the
D1 binding in metadata. Table `rt_errors` is created on first write.

Client side: `site/js/err.js` (redacts on the device before anything leaves it).
Panel side: `panel/_worker.js` (`/api/rterrs`, `/api/rterr`, `/api/rterr-status` proxies).

## POST /fix — open a fix from a panel row

Admin only: it uses the same cookie oracle as `/list` (the panel's `/api/errreps`
answering 200). Body: `{"fp":"<fingerprint>"}`.

It writes a fix request to the `panel-fixes` branch of `mye-svg/mye-med-source`,
one markdown file per fingerprint (`panel-fixes/<fp>.md`), records it in the
`rt_fixes` table, and sets the row's status to `fixing`. A second press returns
the existing fix instead of writing another. `/list` carries `fix_url` so the
panel shows "إصلاح مفتوح ↗" instead of the button.

It is not a GitHub issue because the tokens available here have contents write
and not Issues. The `panel-fixes` branch is watched by no workflow, so writing
to it cannot start a deploy.

Required secret: `GH_TOKEN`, a token with contents write on this repo.
