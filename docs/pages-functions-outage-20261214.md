# Pages Functions outage, 14 Dec 2026 - and the scaffolding standing in for them

Status when written: OPEN. No Pages Functions worker exists on the account.

## What broke

From about 10:21 to 11:00 EET every dynamic route on mye-med.pages.dev returned the
static 404: /pf, /dl, /apk, /exe, /paid-packs. The static tree kept serving.

The cause is not in this repo. Every Pages project on the account
(mye-med, mye-med-assets, mye-ctl, and the rest) has lost its
`pages-worker--<project>-<env>` worker. `wrangler pages deployment list` still reports
`uses_functions: true` and "Uploading Functions bundle", and `wrangler deploy` still
prints "Deployment complete". Nothing in the deploy pipeline can see the difference:
a deployment can succeed while every Function it uploaded is not running.

## What the outage exposes

With Functions down, the static tree answers the paths the Functions used to guard:

- `/packs/<subject>-ch<N>-p<M>.zip` - the whole part, including the paid subjects
  (msk, pgnutrition). This is worse than a single lesson file.
- `/paid-packs/*` - the paid library's lesson PDFs and zips.
- `/dl/<subject>-ch<N>-p<M>-L<n>.pdf` - the per-lesson PDFs.

## The scaffolding now in `_redirects`

Date: 14 Dec 2026. Written because the paid library was downloadable by anyone who
guessed a path. Every file stays in the tree and in the deployment; nothing is deleted.
Undo is removing a line and deploying.

    /dl/msk-*            /dl/_blocked 302
    /paid-packs/*        /dl/_blocked 302
    /packs/msk-*         /dl/_blocked 302
    /packs/pgnutrition-* /dl/_blocked 302
    /pf/*                /packs/:splat 200

Two things to know before touching it:

1. **Pages silently drops a `_redirects` rule whose status it does not support.** A 404
   rule was ignored and the deploy still reported success. Only 302 to a path that does
   not exist was honoured. If a block rule stops working, suspect the status code first.
2. **The `/pf/*` rewrite is scaffolding, not architecture.** It maps the old dynamic
   route onto the static copies of the same part. It must be deleted the moment
   `functions/pf/[[path]].js` serves again: at best it is inert once Functions outrank
   `_redirects`, at worst it shadows the function and serves an older copy of a part.
   It also only covers parts whose files happen to exist unpacked in the tree
   (462 of the 1,532 parts referenced by content-index.json at the time of writing);
   the rest exist only inside the pack zips, which is what the function unpacked on
   demand.

## Silent degradation is how a dead endpoint stays invisible

The /pf function also answered `/pf/<key>/__langs` with a JSON language map, and the reader
calls it before marking a part EN-only. With Functions down that call returns 404, and the
app reads a non-ok response as "no answer" and carries on. Nothing logs, nothing fails, the
only symptom is a feature quietly not happening. Any endpoint whose failure the client
treats as an empty answer needs to say so somewhere a person can see it.

## The check this incident says we were missing

Three deployments reported success, the project object said Functions were on, and the
only way anyone found out was fetching a paid file from outside and seeing 200.
The pipeline must assert, after every deploy, that a paid path does not answer 200.
That check belongs in `pages_deploy.sh` and it outranks everything else queued.

## The sentence to keep

The pipeline reported success three times while every Function was dead, and the thing that
caught it was one person fetching a paid file from outside and seeing 200.

Implemented 14 Dec 2026 in tools/deploy/pages_deploy.sh: `paid_refuse` fails the deploy if
/paid-packs/<paid-part>.zip, /dl/<paid-part>-L1.pdf, /packs/<paid-part>.zip or
/packs/video-links/msk.json answer 200, and the same run requires /packs/anat-ch1-p1.zip,
/packs/index/phys.json, /dl/surg-ch1-p1-L1.pdf and / to answer 200, so the deploy cannot
pass by blocking everything. Proven both ways: passes against the live site, and forced onto
a free part it fails with "PAID FILE SERVED". The sample part is read from
data/paid-parts.json so the check follows the data instead of a hardcoded id.
