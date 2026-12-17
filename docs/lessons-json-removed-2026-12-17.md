# /lessons.json removed from the served tree (17 Dec 2026)

## What it was
`https://mye-med.pages.dev/lessons.json` was a 42,365-byte file, header
`generated_by: tools/sync_lesson_rows.py`, `count: 180`, with one row per lesson
(id, subject, chapter, part, lesson, title, file, bytes, pages). It was written by
that tool into its build mirror and copied into the site root.

## Why it went
It was not the catalogue and nothing at runtime read it.

- The app enumerates content from `packs/index-core.json` and then the per-subject
  shards `packs/index/<subject>.json`, through `packIndex()` and `subjIndex()` in
  `js/app.js`. A grep of the whole served `app.js` for `lessons.json` returns zero
  matches.
- Every other reference to a file called `lessons.json` in the front end and in
  `data/*.json` is either `packs/pg-lessons.json` (a different file) or a
  `lessons.json` INSIDE a pack zip (a different file with a different job).
- The only real consumer was `src/tools/sync_lesson_rows.py`, which writes it and
  refuses to continue if its own count disagrees with its row count.

The published file carried 180 rows while the index declares 17,360 tappable
lesson rows across 2,010 parts, and `index-core.json`'s own counts block reads
1,997 parts and 16,361 lessons. A root-level file named `lessons.json` carrying a
thirteenth of the catalogue is a trap: it was read as the catalogue twice on
17 Dec, once by another lane and once by the main agent, and both concluded the
app surfaced 180 lessons.

## How to get a lesson inventory now
Query the index, do not publish a second catalogue:

    jq '[.subjects[].chapters[].parts[] | (.files // [])[]
         | select(test("(Lessons?/.*|named/.*_L[0-9]+)_EN\\.pdf$"; "i"))] | length' \
       packs/index/*.json

A second file that nobody reads is a second thing to keep in step.

## State at removal
- Deleted from the deploy tree, deployed 17 Dec 2026 (deployment 386e0ab1).
- 404 on the immutable deployment URL and on `https://mye-med.pages.dev/lessons.json`
  with any cache-buster.
- **The bare URL kept answering 200 from Cloudflare's edge cache** at the time of
  removal: `cf-cache-status: HIT`, `cache-control: public, s-maxage=604800`, age
  ~89,000 s. That entry ages out on or about **24 Dec 2026**. Until then a request
  for the bare URL can still receive the old 180-row file. This is a cache ageing
  out, not a file that came back. This account has no zone that can be purged, so
  it cannot be evicted sooner.
- The file itself is kept at `/tmp/mye/revert7/lessons.json.removed`
  (md5 7879f7d1ff25934638c346fcceea03a2) on the app lane's box for 24 hours only.
  It is reproducible from `tools/sync_lesson_rows.py` in any case.

## Related, same evening: /dl/ stopped serving stale notes
`/dl/` is a Function (`functions/dl/[[path]].js`), not a static folder. Its
notes-redirect block resolved the current chapter name from `notes/books.json`,
but it sat AFTER the dl-map lookup, so a notes chapter with no map entry answered
404 (pharm ch2 served a 537-byte error page instead of a PDF), and production was
still running a build without the block. Both fixed: the check is one
`notesRedirect()` function called in both places, before the fail-closed 404 and
after the paid check. Two `_redirects` wildcards (`/dl/MYE-*`, `/dl/PAT-*` to
`/notes/`) stay as an outage belt, because during a Functions outage `/dl/` falls
through to the static tree, which is how the stale copies were reachable on 14 Dec.

Measured before: 15 of 26 chapters in `books.json` identical between the two
routes, 11 stale, two of those different documents (pat ch2 11,068,485 bytes on
`/dl/` against 2,612,195 on `/notes/`; pat ch5 8,198,632 against 2,320,077).
Measured after: 26 of 26 identical by GET and sha256, with the gate still failing
closed on an unknown name and msk still unreachable.

**These two Function edits live in the deploy tree only.** The repo's copy of
`functions/dl/[[path]].js` is still the pre-fix build; reconciling the repo with
the deploy tree is the open todo "The site deploys from the repo, not from an
uncommitted temp directory".
