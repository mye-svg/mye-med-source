# Deploy notes: three shapes of one mistake

Every incident on 13 Dec 2026 was the same sentence wearing different clothes:

> An operation broader than the thing it was meant to change.

Read this before writing a replace, a copy loop, or a deploy.

## 1. A name pattern is not a file's identity

Selecting files out of a downloads folder by `phys-ch1-p1-L<n>*.pdf` picked up
older attachments with the same lesson numbers. Fifteen of eighteen files were
wrong; only the md5 and page-count check caught them before the copy.

**Rule:** select an attachment by the blob hash in its filename, or by the exact
path in the message. A lesson number in a name is not unique across a day.

## 2. A reported hash that disagrees is a stop, not a detail

Five rebuilt lessons arrived with hashes that did not match the files in hand.
The mismatch was explained away as a compression reflow and the batch shipped.

**Rule:** if a lane's reported hash does not match the file, the batch stops and
the question goes back to the lane. A rationalised mismatch is how wrong content
reaches a student.

## 3. `str.replace` on a row field is a bulk edit

Repointing one broken row was done as a string replace of
`Lessons/L8_EN.pdf`. That name is generic and appears **958 times** in
`packs/content-index.json` — every part with a lesson 8 named that way — so the
replace rewrote 958 unrelated rows. It was caught before the deploy and restored
from backup plus the live copy.

**Rule:** row edits load the JSON, address the row structurally
(`subjects.<subj>.chapters.<c>.parts.<p>.files`), replace that element, and write
back. Never `str.replace` on a field that is not unique. After any row edit,
print the count of the old value before and after and confirm only the intended
number changed.

## The checks that exist because of these

- `check_paid_off_free_path.py` — a paid part must not be downloadable from the free path.
- `check_img_assets.py` — every `img` a practical card advertises must return 200 before a deploy ships.
- `check_dl_gate.py`, `check_new_parts.py`, `check_part_merged.py` — pack and lesson gates inside `pages_deploy.sh`.
- `row-resolution.csv` (17,268 of 17,268 rows resolve inside their own pack, 13 Dec 2026) — the baseline to re-run against.

Deploy only through `tools/deploy/pages_deploy.sh`. It `cd`s into the tree,
refuses a tree without `functions/`, and fails if no functions bundle was
uploaded — the three things that turn a successful-looking deploy into a site
with no proxied routes.

## A new pack must carry a title for every lesson

**Condition, not a suggestion.** A pack that arrives new is refused unless its
`lessons.json` carries a non-empty `title_en` for every lesson row it serves.
`check_new_parts.py` enforces it inside `pages_deploy.sh`; the failure reads
`NEW PART BLOCKED: <pack>: no lessons.json` or `lessons.json has no title for
lesson(s) N`.

**Why.** Without a title nothing can tell a row that serves the right lesson from
one that serves the wrong lesson — the check compares the row's title with the
lesson's own first line. On 13 Dec 2026, of **1,995 packs with lesson rows,
993 had no `lessons.json` at all and a further 301 had one with untitled rows:
1,294 packs (65%) where a wrong lesson could not be detected.** The worst
subjects were pgpedonc 45/45, imed 40/40, pgortho 36/36, pgsurg 36/36, phys
35/35, pguro 34/34, bio 33/33, ctsurg 30/30.

**No backfill.** The titles are not what a student reads, and the effort belongs
in the rebuild. Rebuilt packs carry titles, so the condition ratchets as the
rebuild lands. `/downloads/packs-without-titles.json` holds the 1,294 packs and
the reason for each; re-measure it as the rebuild progresses and watch the
number fall.

## 2026-12-13 — merged part PDFs do not track their lessons

A rebuilt lesson changes the lesson file and the pack; it never changes the pack's
merged PDF. anat ch4 p1 was rebuilt twice (L03 26 pages, L04 31 pages) and all three
merged documents in that pack stayed byte-identical, 46 / 128 / 11 pages, while the 16
EN lessons now total 218. The part route serves `merged_EN.pdf` (content-index
partpdfs "anat/4/1/EN"), so the part page shows a document that predates the rebuild.
Never verify a part rebuild by the part page. Verify the lesson route.

Survey of all 2,139 packs (merged doc page count vs the lesson sum, confirmed against a
distinctive body line from lesson 1 on 60 packs per class): 1,652 packs carry a merged
document that is a concatenation of their lessons, 459 carry a separate explanation
document, 14 ambiguous, 12 have no merged PDF, 2 have no EN lessons. The split follows
subject families, and it can differ by language inside one pack — anat ch4 p1's AR merged
is the exact concatenation of its AR lessons while its EN merged documents are separate.
Data: /downloads/merged-document-survey.csv.

content-index partpdfs also disagrees with the file it names for 1,026 of 1,472 parts:
604 wrong page numbers (anat/4/1/EN says 9, the file is 128), 408 with no pages field,
14 naming a file that is not in the pack. /downloads/content-index-partpdf-pages.csv.

## 2026-12-13 — a title read from line 1 of a page is not a title

Rebuilding phys ch1 p1's lessons.json, the first version took the page header
("MYE_N PHYSIOLOGY · CARDIOVASCULAR · PART 1 · LESSO…") as the lesson title for L11–L18,
because those pages open with the running header. Eight titles were replaced with titles
derived from the file names before the pack deployed. Any title extraction from a lesson
must skip the running header and check that the result is not the document's own header.

## 2026-12-13 — the merged document is rebuilt by the deploy, not asked of the lane

Rule: a pack whose Lessons/ content changes in a deploy has its merged document rebuilt from
those lessons before the gate runs, and the gate refuses a changed pack whose merged EN
document is more than three pages off the sum of its lessons, or whose content-index
partpdfs entry does not state the page count the document actually has. Packs nobody
touched keep the part document they have today, separate or concatenated: this is a ratchet,
not a migration, so nothing a student sees moves until that part is rebuilt.

Where: tools/deploy/merge_lessons.py (the merge and the index update), called from
pages_deploy.sh before check_new_parts.py; the gate itself is in check_new_parts.py. A
merge that does not come out the right size is not written (exit 27 stops the deploy). After
a successful deploy the script records every pack's Lessons/ signature into
/tmp/mye/published-manifest.json, so the next deploy catches an undeclared change too.

Proved both ways on anat ch4 p1 before it shipped: with the stale document the gate refused
(128 pages against 218, index saying 9); with the merge done but the index still saying 217
it refused the index alone; after the merge it passed. Live result: merged_EN.pdf 128 → 218
pages, partpdfs anat/4/1/EN 9 → 218, page 1 opens with Lesson 1 and the last page is
Lesson 16's, and the 46-page, 54-page AR and 11-page documents in the pack are untouched.

## 2026-12-13 — a page count cannot see a merge in the wrong order

A merge done in the wrong lesson order has exactly the right number of pages and passes every
other check we have. So the gate now also reads two pages: the merged document's first page
must carry the first substantive line of the first lesson in lessons.json, and its last page
must carry the last substantive line of the last lesson. One extraction at each end, no
comparison of the whole document. check_new_parts.py, merged_order().

Proved on anat ch4 p1: a merge of the same 16 lessons in reverse order blocked
("its first page does not open the first lesson in lessons.json"), the correct merge passed,
and the pack was restored byte-identical to what is deployed (merged_EN sha 37dc6f4b).
