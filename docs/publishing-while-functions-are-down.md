# Publishing while the Functions layer is down

Written 16 Dec 2026 during the second Pages Functions outage, after pharmacology ch6 landed
with the gates unable to run. Not a general procedure: it is the substitute for the gates
when the gates themselves cannot work.

## Why the gates cannot run

Several gates fetch the served document (`/pf/<subj>/ch<c>/p<p>/en`) and compare it with the
pack. While Functions answer 404, those gates report every part as broken and `publish.sh
--stage gates` refuses the tree. That refusal is correct and says nothing about the content.

## What replaces them

The recovery path (`pages_deploy.sh <tree> mye-med --manual`, with `MYE_PUBLISH_RUN=1`) still
runs the route smoke check. It is the only path that can ship while the gates are blind, so
the checks that would have caught a bad file have to be made by hand, after the fact, from
the served bytes:

1. Deploy one artefact per deploy, in its own tool call, with the full time window. A chained
   gates+seal+deploy call that hits the 120-second limit can land static files with no
   Functions bundle - that is how the 16 Dec outage started.
2. Fetch the artefact back from its public URL with a cache-buster and compare:
   - status 200,
   - byte count,
   - sha256 equal to the hash the lane reported (never accept a file because its page count
     or size matches; three supersedes in one day kept the page count),
   - page count read from the served bytes, not from the index,
   - for a library chapter, the catalogue entry served fresh (`notes/books.json`) carries the
     new page count AND the new size string (`s`, e.g. 3.3 MB). Both are validated: the
     deploy's BOOKS CHECK refuses a row whose s disagrees with the file, which caught a stale
     12.9 MB on pathology ch1 within a minute of the first attempt.
3. Keep the replaced file under `/tmp/mye/revert/` before overwriting it, and name it in the
   same message as the change.

## Which artefact, which shape

- Library chapter files (the notes book, browsed by chapter): a loose file under `notes/` is
  the right shape. It is static and serves during an outage.
- Lesson parts: publish the pack, never a loose PDF. A loose PDF in `dl/` is findable through
  the download listing and cannot be opened by the app's reader, which is worse than not
  publishing it. A part is published when it has a pack `/pf/` can serve.

## What still must wait

Nothing that changes behaviour - `app.js`, `index.html`, the reader, route changes - goes out
until `/pf` and `/apk` are verified back from the served URL.

## CSS edits need the ?v= bump, or returning browsers never see them

index.html requests the stylesheets with a version query (/css/stylec2.css?v=76). Editing the
file and deploying changes what the URL serves, but a browser that already fetched ?v=76 keeps
its copy. On 16 Dec a drama-title rule was deployed twice and measured as unchanged both times,
because the page was still loading ?v=76; bumping it to ?v=77 made the same rule apply at once
(1.04:1 to 17.29:1). Bump the query on every stylesheet edit, and when measuring, check which
versioned URL the page actually loaded before concluding a rule did not win.
