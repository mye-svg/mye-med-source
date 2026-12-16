# The code that runs production is reproduced by the repo; the build products are not, and are not going to be

16 Dec 2026. The open item was "MYE_N production matches no commit". This records what that item
can actually be closed to, measured rather than asserted.

## What was wrong

`site/` is a snapshot of the site committed on 11-13 Dec. The deployed tree `/tmp/msk22` had moved
on, and in every case the tree was what production was serving. Four code files and one Function
middleware were behind, and one of them (`_headers`) was a cache policy that looks like noise:

| file | live (fetched) | repo before this fix |
|---|---|---|
| index.html | 8f23af31, 662,330 B | 22a03d79, 10,648,387 B - a different, older single-file build |
| js/app.js | a4dfdfd3, 1,248,910 B | 7f4b53d5, 1,247,505 B |
| js/trial.js | b9d95af0, 13,981 B | b4b19036, 5,946 B |
| _headers | /dl/ answers cache-control 3600 must-revalidate | still said 31536000 immutable |
| functions/_middleware.js | sends x-mye-functions: 2026-12-15-restore-1 | no bundle identity at all |

Every one was settled by fetching production and comparing hashes, not by reading the tree.

## What is now true

- Every Pages Function that runs on production is byte-identical to the repo, and a deploy whose
  `functions/` came from the repo left that diff empty afterwards, with the bundle identity
  unchanged and the paid gate still answering.
- index.html, js/app.js, js/trial.js, _headers and _routes.json are byte-identical to what
  production serves.

## What is not true, and why it is not going to be today

220 code files (`.js`, `.mjs`, `.css`, `.html`, depth 3, excluding packs and paid-packs) sit in the
deployed tree. 34 matched the repo, 2 differed, and **184 exist only in the tree** - about 90 MiB,
dominated by generated artefacts and vendor libraries (`data/qpdf-3.js` 6.7 MiB,
`practical/credits.html` 4.5 MiB, two `usb/*-qbank-book.html` at 3.5 MiB each, `atlas3d/three.*`).

`sw.js` still differs and stays that way by standing instruction: it is not to be touched, so the
repo cannot reproduce it and that is a decision, not a defect to fix quietly.

Committing the 184 would make "the code is in the repo" true in the narrow sense and would put 90
MiB of generated HTML into history, which is the wrong trade: those files are build products that
happen to end in `.html`. The honest statement is the smaller one:

> The code that decides production's behaviour - the page, the app script, the trial screen, the
> headers, the routes, and every Function - is reproduced by the repo. The build products (packs,
> chapter PDFs, generated question books, credits pages, vendor libraries, `lessons.json`,
> `bot-content.json`) are build products, they are backed up, and their source of truth is the
> working tree, not git.

## What full rebuildability would cost, if it is ever asked for

Not 7 GB in git. It would need a recorded recipe: the inputs, the tool versions, and a run that
produces the tree byte-for-byte. The measurement that decides it is already in hand from the
round-trip work: 95.2 per cent of pre-standard lessons sit in parts with no `sources.json`, and
2,001 of 2,007 packs exist only as a pack, so for most of the corpus there is no input to feed a
recipe. A recipe would reproduce the pipeline, not the content.

## Decision

Closed at the claim above. Not reopened unless Mohammed asks for the build products to be
rebuildable too, which is a day-scale item with a content problem behind it rather than a
repository problem.
