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

## 2026-12-13 — the title rule was inert for two reasons, both now fixed

The rule "a rebuilt pack must carry a title for every lesson" had never actually judged a pack:

- `pack_titles()` read each entry's lesson number from `n`. Rebuilt packs number their entries
  `lesson`, so every rebuilt pack looked like it had one entry numbered 0 and no titles at all.
  It now accepts either key.
- `lesson_row_numbers()` matched `Lessons/L<digits>` at the start of the name. Only some packs
  name lessons that way; anat carries `Lessons/Anatomy_Ch4_Part1_L01_EN.pdf`, so the list of
  lessons to check came back empty and there was nothing to be missing a title. It now reads the
  numbers from lessons.json and falls back to any `L<number>` in the file name.

Both were invisible while no baseline existed, because the loop skips a pack whose recorded
Lessons/ signature is unknown. The baseline recorded at 15:17 today turned the rule on, and the
first rebuilt pack through it was blocked by the `n` bug - which is how it was found.

Proved after the fix: a rebuilt pack with lesson 5's title blanked and one lesson's bytes changed
was refused ("lessons.json has no title for lesson(s) 5"); restored, it passes.

## 2026-12-13 — four part documents left behind before the merge existed

The merge is a ratchet: it only fires when a pack's Lessons/ change in that deploy. Four parts
were rebuilt earlier today, before the merge existed, so their part route still served the old
document. Found by comparing every part's served part document with the sum of its EN lessons,
for packs whose lessons average 12+ pages (a rebuilt pack, not the original 8-page design):

| part | part document before | lessons | after |
|---|---|---|---|
| phys/1/1 | 9 pages | 18, 382 pages | 382 |
| msk/1/2 | 5 pages | 18, 406 pages | 406 |
| surg/1/1 | 5 pages | 10, 160 pages | 160 |
| anat/2/1 | 128 pages | 16, 342 pages | 342 |

All four merged, indexed and deployed in a8adf571, read back through /pf. No other part is in
that state: 4 of 1,472, and the test that found them is the one the gate now runs.

## 2026-12-13 — a paid pack that carried no lessons.json

msk ch1 p2 and msk ch1 p3 arrived without lessons.json, and the title rule refuses a rebuilt pack
without one. Both were given a lessons.json built from the titles the catalogue already publishes
(packs/index/msk.json), with pages and words measured from the files in the pack - no title was
invented and none was edited. msk ch1 p3's L07-L18 are still one-page stubs, so its part document
is 133 pages: six real lessons and twelve stubs, which is the part's actual state.

## 2026-12-13 — Actions minutes: what spent them

Every workflow run on mye-med-source after 10:14 was refused before it started - "The job was not
started because recent account payments have failed or your spending limit needs to be increased" -
including the two Android builds (runs #54 and #55). The workflows, triggers and path filters were
all correct; the account's included Actions usage was gone.

December 1-13: Actions Linux 1,914.33 min ($11.49), Windows 65 min ($0.65), storage 465.52 GB-hr
($0.16) - $12.29 gross against $12.29 of included usage, billed $0. By repository: mye-med-media
$10.79, mye-med-source $1.34, mye-med-installers $0.17. mye-med-media has no scheduled workflow;
its 136 build-native runs at 17-30 minutes each were all dispatched by hand, plus appa-verify #3 at
1h30 and #6 at 50m. So the account ran out of minutes on repeated manual native builds in another
repository, and the Android build students need was the thing refused.

A native build is dispatched deliberately, one at a time, not to see whether something works.

## 2026-12-13 — the membership gate: a lesson file with no row is worse than a stub

tools/deploy/check_index_parity.py, wired into pages_deploy.sh (exit 28). For every pack, in both
languages: every Lessons/*.pdf must be named by a shard row, and every shard row naming a
Lessons/... path must name a file the pack carries. Membership, not counts - the four records use
three different shapes (lesson rows, a file list, and /dl/ paths on 20 parts), so a rule of "four
equal numbers" blocked 1,742 part-languages for bookkeeping and would have been switched off.

Rules that keep it honest:
- a part whose rows are all /dl/ paths is served through that door; the pack copy is a second
  door to the same lesson, so only the /dl/ files' existence is checked;
- a language the part does not serve at all (pack carries AR, shard has no AR row) is counted,
  never blocked - that is a product decision, not an invisible file;
- content-index gaps are counted, not blocked, for the same shape reason.

Proved both ways on anat ch4 p1: adding one lesson PDF with no row was refused ("1 lesson file(s)
in the pack that no row names"); removing L16 while its row stayed was refused ("1 row(s) name a
file the pack does not carry"); restored, it passes. Tree today: 198 part-languages out of parity,
92 of them with invisible files (608 files), 106 carrying a language the part does not serve.

## 2026-12-13 — the part-document sweep is 50 parts, not 442

Every part whose document was shorter than its lessons was classified by asking the live
document one question: does it contain its first lesson's opening text? 392 do not - they are the
deliberate separate explanation documents, and they stay untouched. 50 do, and those are stale
concatenations to rebuild. /downloads/short-part-class.csv has all 442 with their class.

Twenty of the 442 were merged in the build tree before the test ran; all twenty were restored to
their live bytes and their content-index page counts before anything deployed. The live site never
changed.

The 111 "rows that name a missing file" in the earlier count was wrong: the path-level check finds
zero. The looser count compared counts rather than paths, and the number is dropped.

## 2026-12-13 — MYE_ALLOW_THIN was added and removed the same day

The page floor refused the first sweep batch, because those packs' lessons are stubs and nobody
had touched them. A variable was added to lift the floor for exactly that case. It is gone: a
switch that turns a gate off is a hole, and holes get left set. A part document is rebuilt when
its lessons are rebuilt, which is what the merge ratchet already does; the 50 stale documents wait
for that rather than for an exception.

## 2026-12-13 — the membership gate catches the plastics fault on live data

Its first real use refused 6 of 9 anes parts: each pack carries Lessons/L07_EN.pdf to L10_EN.pdf
that no row names. So indexing is a precondition for sweeping a part that carries invisible files,
which reverses the order those two jobs were planned in. Index first, sweep second.

## 2026-12-13 — the packager writes the same lesson twice, and writes files it never indexes

Root of both the duplicate copies and part of the invisible-file count: a pack can carry
Lessons/L02_..._EN.pdf and Lessons/L02_..._AR_v2.pdf for the same lesson, and can carry lesson
PDFs whose names never reach lessons.json, the shard or content-index. 202 of the orphan files
found are second copies of lessons that already have a row; 93 more are lessons with no row whose
own first line is not a usable title.

This belongs in the packager as a gate, not in a cleanup every few weeks: a pack must not write a
lesson file it does not index, and must not write a second copy of a lesson it already carries.
Nothing was deleted - removing a duplicate copy is Mohamed's decision.

## 2026-12-13 — the orphan indexer mis-filed Arabic lessons as English

tools/deploy/index_orphans.py classified a lesson as English unless its name ended exactly
"_AR.pdf", so files named L01_AR_v2.pdf were indexed as English rows carrying Arabic titles. 55
rows were written and then removed from the shard and content-index (commit a9c9dbe's tool, fixed
in the same run; the files themselves were never touched). Any tool that splits lessons by
language must match _AR anywhere in the name, not only at the end.

## 2026-12-13 — a declared rebuild always rebuilds the part document

msk ch1 p3's L07 was replaced by a corrected file of the same length (20 pages before and after).
The merge only rebuilt when the page count changed, so the part document kept the old text under
the right number of pages - invisible to every size check we have. merge_lessons.py now rebuilds
the document for any part declared in MYE_REBUILT_PARTS, whatever its length (commit 5f36059).

## 2026-12-13 — the unreferenced second copies: left alone, on purpose

202 files across 31 parts are a second copy of a lesson that is already served, under a name that
is truncated mid-word (cvs/1/1 carries L15_..._Referred_Pa_EN.pdf beside the indexed
L15_..._Referred_Pain_EN.pdf), generic (L08_EN.pdf) or suffixed v2 (L02_AR_v2.pdf). None is
byte-identical to the file it shadows. Nothing a student opens depends on any of them, so they
stay where they are: this is not a deletion question for Mohamed, it is a note that they exist and
where. By subject: pall 65, cvs 40, phys 38, anat 35, msk 18, nucmed 6. The list is
/downloads/orphan-duplicates.csv.

The truncated name is the same packager fault as writing files it never indexes: one gate on the
packager - every lesson file it writes must be named in full and indexed - covers both.

## 2026-12-13 — an empty field is not a filled field

Six cards whose question asks for a photograph carried `img` as an empty string rather than
carrying no `img` key at all, so a check that tested whether the field existed counted them as
having a picture. A check over this data must test the value, not its presence: `img` is filled
only when it is a non-empty string. Same family as reading a title from line 1 of a page — the
check passed on the wrong property.

## 2026-12-13 — practical images: 15 cards ask for a picture and have none

The three named cards from the 12:48 measurement are filled and verified against the served bytes
(rheum-c6-m101 1870x2811 / 335,601 bytes, pgimed-c1-v505 680x443 / 52,092, pgpediatricsurgery-c1-n043
739x754 / 165,016). The library is not at zero. 15 cards remain, in three shapes:

1. Six with `img` an empty string, question pointing at a clinical image: micro-c0-p3-m201,
   pgdermatology-c11-p11-m201, pgdermatology-c12-p12-m201, pgdermatology-c13-p13-m201,
   pgdiagnosticradiology-c13-p13-m201, pguro-c2-p2-m201. These are photographs; they belong to the
   images lane.
2. Eight with no `img` field at all, question directing the student to a figure: pgep-c3-p2-m001
   (pacing-code table), pgep-c4-p5-m001 and pgep-c5-p4-m001 (four boxes), pgep-c5-p3-m001 and
   pgtransfusion-c1-p4-m100 and pgtransfusion-c4-p1-m100 (timelines), pgtransfusion-c3-p5-m100 and
   pgtransfusion-c6-p1-m100 (four boxes). Each sits in a part where the next card says "the card
   above shows the loop" and does carry the image, so the figure card is the empty one. These need
   a drawn figure, not a photograph, and they are unanswerable as they stand.
3. One needing a photographed object: pganes-t1-m078 ("This single-dose vial holds one intravenous
   induction agent. Name the agent").

Two more ask about a picture but are answerable as text because the stem describes it, so they are
not counted: ophth-c12-m115 (cherry-red spot described in the stem) and plastics-c4-m032 (Arabic,
the pen drawing on the forehead).

The measurement is over the live shards and data.json: 36,604 cards, 17,063 with a non-empty img,
19,541 without. Every img URL that is set resolves — 80 sampled at random and all 432
picture-asking cards with an image returned 200 — so the gap is the 15 cards, not broken files.

## 6. A store the app loads is not a field the app reads

On 14 Dec 2026 five stores described the same part's page count and disagreed:
`packs/index/<subject>.json` rows, `packs/index/partpdfs.json`,
`packs/content-index.json`, the root `content-index.json`, and
`data/content-standard.json`. Three of them claimed 13, 36 and 75 pages for one
part whose pack serves 550.

The question that decided the urgency was not which number was right, it was
which one a student sees. Tracing it: `js/app.js` sets `PACKBASE="packs/"` and
fetches `packs/content-index.json` into `PACKIDX`, then reads only
`PACKIDX.subjects` and `PACKIDX.flags`. It never reads `PACKIDX.partpdfs`. No
JavaScript or HTML file in the tree mentions `partpdfs` at all, and nothing
reads the root `content-index.json`.

**Rule:** before repairing a derived store, grep for who reads the field, not
just who reads the file. "The app loads this file" and "the app shows this
number" are different claims, and only the second one is urgent. Recomputing a
store from the packs is housekeeping; it needs the packs, not a rebuild.

**Corollary, learned the same night:** a regex that parses a pack name must
allow a hyphen in the subject. `int-med-ch1-p3.zip` silently vanished from a
census because the pattern was `[A-Za-z0-9]+`, which made a part that the site
serves look like an orphaned row set.

## 7. Pages caps every static file at 25 MiB, not just the zips

A 545-page merged document inside a pack pushed `packs/anat-ch1-p1.zip` to
34.9 MiB and wrangler refused the deploy: "Pages only supports files up to
25 MiB in size". Moving the merge out of the zip did not help on its own: the
loose file was 55 MiB and was refused for the same reason. The limit is per
static file, wherever it sits.

The shape that works is the one `functions/pf/[[path]].js` already documents:
the merge lives beside the zip at `packs/<s>/ch<C>/p<P>/merged_EN.pdf`, the zip
carries only the lessons, and `/pf` prefers the loose file. Ghostscript at
250 dpi with duplicate images detected took that document from 55.0 MiB to
11.11 MiB with the page count unchanged and the text still text, and the three
image-heaviest pages (a drawn diagram, a scanned atlas plate, a greyscale
ultrasound with a table) still read cleanly at print size.

`check_merged_identity.py` did not know that shape and refused every pack using
it - seven packs were already using it. It now judges the loose merge and still
fails a pack that has neither, which was proven by hiding the loose file and
watching the gate refuse.

**Rule:** a gate that refuses the mechanism the code provides will keep doing
it. When a platform limit forces a structural change, the gate is part of the
change, and it needs a case that must still fail.

## 8. A row carries the path of the file it means

On 14 Dec 2026, 1,324 lesson rows named a lesson number their pack had no file
for. They were not missing lessons: in 245 of the 281 parts the part held exactly
as many files as rows, and the row's `en` field pointed at the right file. Only
the `n` number disagreed - pgneurology ch5 p2 had rows numbered 1 to 6 pointing
at `Lessons/L7_EN.pdf` through `L12_EN.pdf`.

That made the repair exact rather than a guess: set each row's number from the
lesson number in its own path, never by matching titles. 1,480 rows were
corrected across 25 stores, and the field is present on every row in the tree
(17,225 rows, none without `en`), so the rule holds for any future pass.

Two things to know before repeating it:

* A part whose pack holds two files with the same lesson number cannot be
  repaired this way - the number is not the identity there. 62 rows in 32 parts
  are left alone for that reason, and a duplicate lesson number inside a pack is
  a pack-level fault that no row repair can settle.
* A repair that makes two rows share a lesson number has broken something. Four
  parts were reverted for exactly that after the first pass. Check for duplicates
  before and after, not only after.

190 rows still name an `en` path that is not in their pack. Those are the
genuine "listed but not served" rows: a lesson nobody wrote, which is a content
gap to fill rather than a row to delete.

**A row with no file is a claim about the pack, and the pack is the authority on
what the part contains - not the row.** On 14 Dec 2026 the renal lane showed that
five rows listed as "missing lessons" in phys ch3 p3 were restatements of lessons
already built in that part: two exact title matches, one a truncation of a built
title, two the same topics in the same sequence. Writing them would have produced
five duplicate lessons. Before calling a row missing, compare its title against
the titles the part's own lesson PDFs carry - exact, truncated, or strong word
overlap - and call the rest unclear rather than missing.

## 9. A removal and a re-key are one state, and the count is read back from the site

On 14 Dec 2026 the qbank held 407 records with no question text - 393 in phys,
9 in bio, 5 in community. They were empty stubs, and they inflated the bank:
the real total is **143,363 questions across 77 subject files, not 143,770**.
The 407 were removed, and the same deploy carried a periodic-key re-key of 117
chapters across 10 subject files: 6,157 answer positions moved, every answer's
option text followed its option, and the per-position distributions of all ten
files were identical before and after.

Deployed as one state (removal and re-key together) at deployment `7b521b8e`.
Read back over HTTP from `mye-med.pages.dev` with a cache-buster:

* `pgclinicalhematology.json`: 1,296 questions, 961 answer positions moved,
  1,296 explanations intact and unchanged, 0 mismatches on answer text, option
  set, or explanation.
* `index.json` sums to 143,363 across 76 subject entries.

Three index counts and two chapter counts were stale against the files after the
removal (phys 5414 to 5021, bio 3668 to 3659, community 2394 to 2389; phys ch1
648 to 610, ch2 648 to 588). They are recomputed from the files, not adjusted by
hand - a stale count shows a student "question 400 of 407" on a 400-question
chapter.

**Two files stay skewed and a shuffle cannot fix a skew.** `pganes` answers B on
474 of 1,296 questions and runs of the same answer reach 30; `pger` answers B on
316 of 648 and reaches 59. Re-keying lifted their agreement with the previous
question from 0.344 to 0.345 and 0.462 to 0.462 - a shuffle changes which answer
a question has, never how often the bank answers B. That is a content fix, not a
deploy fix.

## 10. A row must be true about the file behind it, and the gate that says so now exists

`publish.sh` has called `tools/index/check_lessons.py` since the pipeline was written.
That file did not exist, so the catalogue guard could never pass and every deploy went
through `pages_deploy.sh --manual` with the gates skipped. The guard is written now:
for every row in `lessons.json` it checks the file exists, its byte count and page count
match the row, the row's title equals the title the file prints on page 1, and the
file's sha256 equals the accepted build recorded in `data/accepted-builds.json`.

The first run found what the missing guard had been letting through:

* 61 of 177 rows carried the wrong byte or page count for their file - phys-ch3-p3-L14
  claimed 333,756 bytes and 39 pages for a file of 2,624,191 bytes and 29 pages.
* 16 rows disagreed with the page-1 title, six of them in phys ch3 p3 where the row
  described a different lesson than the PDF ("Disorders of water and sodium
  concentration" for a file printing "Renal handling of water and the concentration of
  the urine"), two with an empty title, and several chopped mid-word at 48 characters.
* 5 rows name a file that is not in the tree at all: msk ch1 p2 L9 to L13. They answer
  401 without a session and 404 with one. The repair is the files or the rows, and both
  are the owner's call.
* 16 files print a clipped page-1 header, so the full title never appears on the page.
  The row keeps the full title and the gate reports the files every run: shortening a
  row to match a broken header would make the catalogue agree with a fault.

**The rule for the sync script.** `sync_lesson_rows.py` used to fill a title only when a
row had none, which is how six rows kept a title their file never printed. It now takes
the title from the file every time, reports a clipped header instead of copying it, and
reports a file with no row instead of inventing one - a row is a promise, and a promise
is not made on a guess.

**A 401 is not a missing file.** /dl/ answers 401 before it looks for the asset, so five
rows pointing at absent files look healthy to an anonymous probe. Only a check against
the tree can tell a gated file from a missing one.

## 11. phys ch4 p3 published: seven lessons, and a hash where a size could not tell

On 14 Dec 2026 phys ch4 p3 went live as seven lesson rows, L06 to L12, each read back
from the site: 200, the row's byte count, the row's page count, and the sha256 of the
bytes that came back equal to the accepted build. 7 of 7.

Two of the seven were replaced mid-publish. L06 was 1,989,971 bytes before and after
the rebuild - the same size, the same 36 pages, a different file (246993c5 to 53202905)
- so only the digest could tell the two apart. L09 changed by 104 bytes (938b6164 to
8351fb64). That is the case for recording a hash and not a size: a size says a file
exists, a hash says which file.

**Bracketed citation codes are text.** L07 and L08 cite by word ([HYPO], [PREC],
[GROW], [RECEPT], [ENDO], [HCG], [FETO]) where most of the library cites [R1], [R2].
The app has no citation regex, no footnote renderer and no superscript markup, and a
served lesson is a PDF handed to the viewer - the app never reads a lesson's text. The
files carry no link annotations either. So a word code and a letter code render
identically for a student. The loss is ours: the census coverage check looks for the
single-letter form, so eight lessons in this part cannot show a coverage line. That is
recorded on the part as `coverage_note` in `packs/index/phys.json`, so a later reader
does not take the missing line for an unmeasured lesson.

**Queue, for a re-cut pass, not a row edit:** 16 files print a clipped page-1 title
(anat ch1 p1 L5, L13, L14; phys ch1 p1 L1, L2, L6, L13, L17; phys ch2 p3 L1, L3, L5,
L7, L10, L12, L14, L17); 7 pharm ch8 p1 files print no standard header at all; phys
ch3 p3 L15, L16, L17 print "- 3 -" where the other fourteen print "- RENAL -".

L13 joined the part on the same night (deploy ae6dd0e3): "Sex determination and
differentiation", 1,764,203 bytes, 30 pages, sha 3ff82932, read back from the site the
same way. Eight rows in phys ch4 p3, 180 in the store.

**The part page claims eighteen, and the number is the spine, not what is served.**
`packs/index/phys.json` is served to the app and carries 18 rows for that part, and the
part page renders its list from those rows. Eight are the full builds above. The other
ten are not dead: they point into the pack and answer 200 - L01 at 2,120,108 bytes and
27 pages is a real build, while L02 to L05 and L14 to L18 are the 10 December stubs at
27 to 28 KB and two pages each. So a student can open eighteen lessons and nothing on
the page says which of them is two pages long. No row was invented for a stub, and no
index row was removed: which of the two honest repairs to make is the owner's call.

**Page-count census, 14 Dec 2026.** The live store (180 rows) holds nothing under six
pages: 0 under 6, 21 at 6 to 19, 159 at 20 or more. The packs behind the part views hold
16,152 lesson files under six pages out of 17,151 (1 page 7,951; 2 pages 6,801; 3 pages
1,181; 4 pages 101; 5 pages 118), spread over 1,717 of the 2,011 packs, median 501 words.
So the stub problem is not in the catalogue; it is in what a part page shows. A student
cannot tell a 36-page lesson from a two-page stub on that page, and nothing in the data
or the UI marks the difference.

## The panel's Windows build button (recorded 14 Dec 2026, not changed yet)

The button should go, but not for the reason first given, and the next person should have the accurate
version before touching it.

- **The build button's own write path is sound.** `panel/_worker.js`, the `build/run` endpoint, writes
  `desktop/ci/build-request.json` to `BUILD_REPO = "mye-svg/mye-med-source"` on `BUILD_BRANCH = "build"`
  (lines 596-597, write at 627). That repository exists, and a push to `build` is exactly what
  `.github/workflows/win-build.yml` triggers on. So the button is not pointed at a missing repository.
- **`mye-svg/mye-med-media` does not exist, and six places in the panel name it:** `_worker.js` lines
  229, 414 and 822, and `panel/lib/ghadmin.js`, `panel/lib/media.js`, `panel/lib/ops.js`. Those are the
  panel's media and ops surfaces, not the build button. They are the controls that cannot work.
- **The button is still redundant.** The Windows build runs on push to `build`, and the owner said
  "اعمل انت" - the agent runs it. A control that duplicates an automatic path and asks the owner to
  press it is the thing to remove, not to re-point. If a trigger is wanted at all, a link to the
  workflow's runs page is honest and cannot silently do nothing.
- **The deployed panel may not be the panel in the repo.** The repo copy is on `main`; the live panel is
  `mye-ctl-02372ecdc6cf.pages.dev`. Read the live copy before editing either.

Do not go looking for `mye-svg/mye-med-media`: it is not a repository, it is a name the panel was
written against.

**A panel control that points at something that does not exist fails silently, in the owner's own hands,
with no error he can act on.** He has no log and no way to tell a broken button from a slow one. That is
the worst place for a silent failure, and it is why a control that cannot work is worse than no control.

Open after the window: one line each for the six `mye-med-media` references - what the control does and
what it tries to reach - and then a decision, not a blind fix. If that repository existed under another
name the fix is a rename; if it never existed, those controls are aspirational and go, or point at
whatever does the job now. The build button is removed, not re-pointed.

## A check that fails is telling you about its own expectation first (15 Dec 2026)

Two checks in one night reported a problem that was not there, and both times the fault was
the expectation, not the system:

- The credits page was compared against card ids by substring, so `imed-c1-m006` was "found"
  inside `pgimed-c1-m006` and a real gap would have been skipped.
- The DOM pass read a card id and its title as one string, because in the rendered DOM the id
  runs straight into the title with no separator, and it reported 33 stale rows on a page with
  none.
- verify_routes.py called /apk (400 with no file name), /lv (401 with no valid tag) and
  /report (403 to a GET) broken, when a Function answering with a refusal is the route working;
  the static 404 is what a broken route looks like.

The rule: before believing a red, say what the check expected, and whether that expectation came
from the system or from whoever wrote the check. A matcher reading a boundary that is not there
produces a fault that looks exactly like a real one.

## A check that only runs on one of the two deploy paths is missing on the other (15 Dec 2026)

`pages_deploy.sh` declares `DLSNAP` and `DLPROBE` inside `run_gates()`, and the script runs with
`set -u`. The `--deploy-only` path skips `run_gates` entirely, so at the `/dl` read-back the script
died with

    tools/deploy/pages_deploy.sh: line 274: DLPROBE: unbound variable

and exited 1 **after the upload had already succeeded**. On 15 Dec that happened on the 9.0.89
manifest deploy: three files uploaded, deployment complete, routes verified, four smoke checks
passed, and then the script reported failure. The `/dl` probe never ran. Anyone reading only the
exit status would have called a good deploy broken, and anyone trusting the exit status would have
believed the next broken deploy was fine.

Fixed by declaring both at top level, beside `WR`, where both paths can see them. The deeper gap
stays: in `--deploy-only` no probe list is generated at all (that is `gen_dl_map.py`, which writes
`data/dl-map.json` and so belongs to the gates), which means the deploy-only path never reads back a
newly added `/dl` file. Until it does, a `--deploy-only` publish of a new `/dl` file needs that file
fetched by hand and its status read.

Related noise, same cause: the deploy-only path also prints

    python3: can't open file '/tmp/msk22/tools/deploy/gen_dl_map.py'
    python3: can't open file '/tmp/msk22/tools/deploy/merge_lessons.py'

because a post-deploy step resolves `$(dirname "$0")` after the script has cd'd into the tree. It
does not change the exit status, and it should not be read as "the map was regenerated".

## Replacing a notes PDF means replacing its row in books.json (15 Dec 2026)

`notes/books.json` describes each book chapter with `p` (pages), `s` (a size string) and `f` (the
file). None of it is derived from the file at deploy time. So a PDF that is replaced at the same name
leaves its old description behind, and the reader shows a page count for a document that no longer
has that many pages.

On 15 Dec `notes/MYE-pharm-ch2-v2.pdf` was replaced with a 110-page build while `books.json` still
said `"p": 111`, the page count of the build it replaced. The served PDF and the served metadata
disagreed by a page, and nothing in the pipeline compares them.

**The rule: replacing a notes PDF is one operation that includes its row.** Before the deploy, set
`p` to the new document's own page count (measure it: `pdfinfo <file>`), and check `s` while you are
there if it was written by hand rather than computed. Then read the served `books.json` back with the
PDF, not instead of it.

The check that would catch this automatically does not exist. It would be one loop over
`notes/books.json`: for every row, open the file at `f`, compare its page count to `p`. Worth writing
the first time a book chapter is replaced in a batch.

## Open: checks that measure a file they chose instead of the file that is served (15 Dec 2026)

Two checks resolve a file by name from a set rather than by what the catalogue says, and both are
recorded here rather than fixed at 3am.

1. **`tools/index/check_served.py`, `merged_source()`** resolves a part's merged document with
   `sorted(glob('packs/<subj>-ch<ch>-p<p>*.zip'))` and takes `zs[-1]`, the lexicographic last - which
   is the hash suffix, not the date. If two builds of one part ever coexist in `packs/`, the
   catalogue guard measures whichever sorts last, not the one the catalogue serves, and then vouches
   for the wrong file. That is worse than not checking. The fix is to take the pack name from the
   catalogue row (`partpdfs[...]['file']`) and only fall back to a glob when the row is silent,
   refusing when the glob matches more than one file.
2. **`pages_deploy.sh --deploy-only`** generates no `/dl` probe list at all, because that list comes
   from `gen_dl_map.py` inside `run_gates()`. So a deploy-only publish of a newly added `/dl` file
   never reads it back. Until it does, fetch the new file by hand and read its status.

The pattern to watch for: a check that picks its own subject. A check is only worth its name if it
reads the same thing the reader gets.

## 15 Dec 2026 08:48-08:51 EET - lesson titles resynced, pack/index parity gate added

- packs/index/<subject>.json: 1,304 lesson titles across 245 parts re-synced from each pack's
  own lessons.json (46 subject files, backups *.before-titles in the tree). anes/1/2 listed
  "lessons" as its first lesson; it now matches the pack. 5 pack titles were refused because
  they are cut off mid-phrase.
- New gate tools/deploy/check_pack_index_parity.py, top level next to check_books.py so
  --deploy-only cannot skip it; exits 33. Known drift in data/index-parity-known.json.
  First run: 2010 parts, 1809 agree, 105 known (52 lesson-count, 50 rows numbered != 1..N,
  3 refused titles), 96 parts with no lessons.json.
- /api/lessons-index.json is read by nothing (no reference in the tree, the bot, the app or
  the panel). Do not regenerate it; the app reads packs/index/<subject>.json.
- Mistake to remember: api/lessons-index.new.json was left in the tree for the first deploy,
  so it went live for two minutes and needed a second deploy to remove. Delete a dead file
  from the tree before deploying, not after.

## 15 Dec 2026 08:53-08:54 EET - every pack/index lesson row rebuilt from its pack

- 299 parts rebuilt: 52 changed lesson count (39 down, 13 up), 247 kept the count and had
  numbering or order drift. 243 of those 247 numbered their lessons from something other
  than 1 (52 from 7, 50 from 13, 28 from 8, 27 from 2), so lesson k opened a later lesson.
  All now 1..N in the pack's order, with the pack's own file paths.
- 5 titles left alone: the pack's title is cut off mid-phrase (anat/8/1 L17, phys/4/3 L6/L8/L18,
  resp/4/2 L7). Fix those at source, not in the row.
- Verified against the served PDFs where the document uses "Lesson N:" headings:
  pganes/1/11 6/6, pganes/1/12 6/6, pall/1/1 10/10. anes, cvs and pgchest documents have no
  such headings, so the same check cannot run there.
- Parity gate after: 2,010 parts checked, 1,911 agree, 3 known, 0 unknown (was 1,809 / 105).
- Introduced and fixed: msk/1/2's rebuilt rows carried an `ar` path the phantom check could not
  resolve (msk/1/2/AR/L2). Cleared to match its siblings; PHANTOM back to 0 before the deploy.

## 15 Dec 2026 09:05:38 EET - Sakina batch 2 (122) + the error reporter put back in the tree

- data/sakina-videos.json 117 -> 122, five entries appended in the manifest's own shape, nothing
  removed. Ten assets uploaded to the sakina-v1 release under clean names; all ten live URLs
  return the right content type and real bytes, and the fs episode decodes from its served URL.
- The runtime error reporter was proved at 02:20 and gone by 09:00. Cause: the tag lived only in
  the published index.html, and site/js/err.js existed only on origin/main, so the build branch
  had neither. A correct 9.0.89 publish replaced index.html and deleted /js/err.js from production.
- Fixed in the tree, not on top of a deploy: site/js/err.js committed on build (3e86a41), the tag
  inserted before </body> in /tmp/msk22/index.html, and a new gate tools/deploy/check_err_reporter.py
  (exit 34, top level) refuses any deploy whose tree lacks either (7a1a4ee).
- Verified live: /js/err.js 200 application/javascript 8,846 bytes md5 d8ad46e0, and / 662,284 bytes
  carrying the tag.
- Hazard confirmed by the errors lane: a hand-built manifest deployment ships with no Functions
  bundle and still reports success (their preview served the paid PDF at /dl and 500'd on /).
  Never publish this project from a manifest; it must come from a tree that carries functions/.

## 15 Dec 2026 09:43-09:48 EET - pharm ch6 chapter replaced, PSYCH 1/11 published

- notes/MYE-pharm-ch6-endocrine-drugs.pdf replaced with the corrected 161-page build:
  3,183,072 bytes, sha256 d3dc388d1867e8e750bfebf6194962b2c74e70119d118e5321125f1baae571d7.
  books.json p 162 -> 161, s 3.2 -> 3.0 MB; books gate 26 rows OK. Old file at
  /tmp/rollback-pharm-ch6. /dl/ has no ch6 entry and never has: the download door does not
  carry this chapter, only the notes door.
- pgpsych 1/11 published from six lane zips: part door 200, 170 pages; L1..L6 all 200 with
  26/26/29/28/28/33 pages. Hand-work needed, and the reason to change the tooling:
  1. the lane's zips carry one `lesson.json` per zip, which neither lesson_nums.py (wants
     `<stem>.json`) nor lesson_titles.py (wants `*-L{n}-lesson-*.json`) accepts;
  2. the pack carried L2..L7 against a source numbered 1..6, so publish_part.sh refused and the
     six members had to be renamed down by one (backup /tmp/rollback-psych11);
  3. the pack's own lessons.json still listed 5 lessons with `en` at L2..L7, so merge_lessons
     built a 144-page merged; rewriting lessons.json from the source and re-running gave 170;
  4. the index row's `files` list still named L2..L7 and had to be replaced with the members.

## phys ch6 p3: its served part document is not a merge of its own lessons

Measured 15 Dec 2026 while testing tools/deploy/assemble_part.py: /packs/phys-ch6-p3.zip
carries 18 lesson stubs of 2 pages each (36 pages) and its merged_EN.pdf is 5 pages. An
assembly of those same 18 lessons merges to 36 pages, so the served document is not a
short merge of this pack's lessons - it is a merge of something else.

Not chased. The lane's rebuilt lessons replace the document when they arrive, and
assemble_part.py builds the honest merge at that point. Recorded so nobody reads the
5-page file as "the merge lost content" and rebuilds it by hand.

## A deploy that carries no lesson is allowed by name (15 Dec 2026)

`pages_deploy.sh --deploy-only` now refuses unless a PASS gate verdict exists for this tree
(exit 24 when there is none, 25 when the verdict is FAIL, 26 when the content changed since
the gate ran, with the failing gate named in the output). The path that made this necessary
was `--manual --deploy-only`, which skipped the gates entirely and never read the verdict.

A deploy that carries no lesson does not need a lesson gate. Those are allowed by name:

    MYE_DEPLOY_CLASS=data    # site-only data merge
    MYE_DEPLOY_CLASS=media   # media upload
    MYE_DEPLOY_CLASS=notes   # notes-book chapter

and each prints `DEPLOY CLASS: <class> - no lesson gate required for this deploy`. An
unknown class is refused at exit 27, so a typo cannot become a bypass.

`MYE_MANUAL_RECOVERY=1` is the separate, louder hatch for a real recovery deploy; it prints
`GATE BYPASSED: MYE_MANUAL_RECOVERY=1 - this deploy did NOT check a gate verdict`. It is not
a substitute for a class, and a class is not a substitute for it: one says "no lesson gate
applies", the other says "I bypassed the gate".

`publish_part.sh` calls `pages_deploy.sh --manual`, so a rebuilt part now needs a verdict too.
That is the rule working, not an accident: a part publish is a lesson publish.

Still missing, and named here so it is not mistaken for done: the verdict carries one PASS
for the whole tree, so it cannot yet say "lesson X failed" and cannot tell a FAIL from an
EXPECTED skip or the 6.299 undeclared-plate class at the lesson level.

## Part documents: what the merged reader must be (15 Dec 2026)

A part document has one job: to be the document for that part. Two ways it fails, measured by
page count against the lesson members the same zip carries, never against an expected size:

- **shorter than its members** - the student gets less than the part holds. This is the defect
  `todo-01M9SND5VE0E589SXZVA81FWRX` exists for.
- **longer than its members** - the merged carries content the part does not ship.

The stub guard in `merge_lessons.py` is load-bearing and must stay: it refuses to replace an
existing document with a pile of stub lessons ("its 10 lesson(s) average 1.4 pages, so the
lessons are stubs; the existing 12-page document is kept"), and it refuses to create one from
stubs at all. Without it, "fixing" a short merge means overwriting a real document with stubs.
A future lane must not treat that refusal as a blocker to route around.

**Known shape, not a defect, 15 Dec 2026:** 149 parts have a merged_EN longer than their own
English members because the last part of those chapters carries a chapter-wide reader (anat/1/3
is 507 pages against 144 pages in 18 lessons) while the other parts of the same chapter have no
merged_EN at all. Removing it would delete pages a student can read. If that reader was meant to
be a chapter document it belongs at chapter level; that is a catalogue decision, taken once,
deliberately - not a re-merge.

Measured classes on 15 Dec, distinct parts: 48 EN merges shorter than their members (mostly stub
parts where the merged is already the larger document), 149 longer, 9 with no merged_EN, and 44
Arabic merges shorter than their Arabic members.

A census that cannot be falsified by the operation it prescribes is not a census: any count of
short merges must survive one real re-merge before it is reported. The 104 that did not survive
one was wrong because it counted Arabic lessons into an English document.

**A manifest that lies about the file it names (15 Dec 2026).** `hist-ch3-p1` and `hist-ch4-p1`
carry a `lessons.json` whose `en` field points at `_AR.pdf` files: nine of hist ch3 p1's fourteen
"English" lessons are Arabic documents. A merge that trusts the manifest's `en` field therefore
puts Arabic pages inside an English part document. It happened here on 15 Dec (44 pages and 42
pages before it was caught, both in the tree, neither deployed) and the rule now is that the
merge refuses an `en` value that does not end in `_EN.pdf` instead of believing it. A field is a
claim about a file; when the file disagrees, the file wins.

**The same lesson twice under two names (15 Dec 2026).** Eight packs ship every lesson twice:
`hist-ch4-p2`, `hist-ch4-p3`, and `micro-ch1-p1` through `micro-ch6-p1`. One family is named
`Microbiology_ChN_PartM_LNN_EN.pdf` (created 25 Nov 2026), the other `LNN_<title>_EN.pdf`
(created 3 Dec 2026). Taking membership from disk without a per-lesson-number check merged both
and doubled the document: micro ch1 p1 went from 35 pages to 81. The check now keeps one member
per lesson number, prefers the newer file, breaks ties on the manifest, and prints every copy it
skipped. In the two hist parts the two families are the same text word for word (28 pairs, all
identical), which is why the served 66 and 72 pages were 33 and 36 pages read twice.

**A partial manifest is not a lost lesson.** 21 packs list some of their lesson files and not
others. Re-merging all 21 from disk membership returned 17 of them page-for-page identical to
what was already served: the omission lived in the manifest, and the documents had been built
from the files. The lesson: measure the document, not the index that describes it.

## The front door was nailed shut: why a day of deploys used the recovery hatch (15 Dec 2026)

Read this before concluding that the hatch was laziness. For a day, every deploy went through
`pages_deploy.sh --manual --deploy-only` because the supported route could not succeed. Five
separate faults, each fatal on its own, none of them the deploy's content:

1. `publish.sh` moved the gate verdict away (`mv "$VERDICT" "$VERDICT.used.<ts>"`) *before*
   calling `pages_deploy.sh`, which then looked for that same path, found nothing and refused
   with "no gate verdict - run publish.sh". The deploy stage could never work. The verdict is
   now retired after the deploy, so it stays single use without hiding it from the step that
   has to read it.
2. `preview.sh` pointed at an npx cache path that no longer existed, so it cd'd into the tree,
   ran nothing and printed no URL: a preview that silently did not happen.
3. Nothing in the repo wrote `/tmp/preview-fingerprint.json`, and `gate_run.sh` refuses without
   it (exit 24). The pipeline had a step whose only output was a file no script created.
   `preview.sh` now writes it, with `fpr.sh`'s whole line, because that is what `pages_deploy`
   compares the verdict against.
4. `check_served.py` was called with no `--baseline`, so all 76 pre-existing findings counted
   as new and the gate could never pass. A gate that can never pass is not a gate; it is a
   reason to use the hatch. The baseline is now passed and printed with its own path, mtime,
   sha256 and count, and anything absent from it still refuses.
5. The seal's stat list included `.wrangler/cache/pages.json`, which every wrangler run
   rewrites, so the seal refused 586 files the deploy itself had touched.

**The sandbox kills detached processes.** `setsid nohup ... &` returns, and the child is
terminated the moment the call ends ("detached child processes were terminated after bash
returned"). So the two-minute tool-call limit is the sandbox's, not just the call's, and
"start it and walk away" is not available here. What is available is making the steps fit:
`fpr.sh` hashed 16,426 files one at a time (57 s, most of what pushed `gate_run.sh` over the
limit) and now hashes eight at a time (34 s), with the digest for the same tree proven
unchanged (32764f80 before and after) so the speed changed and the measurement did not.

**A verdict must be readable by the person who acts on it.** `gate.py` built its media samples
as `BASE + img`, and an `img` field that is already a whole URL on the separate media origin
produced `https://<preview>https://mye-med-assets.pages.dev/practical/img/...` in the
UNVERIFIED list: a check nobody can look up, which is the one thing a verdict must not do.

## A part document may live beside the zip, not inside it (15 Dec 2026)

Pages refuses any file over 25 MiB, and the refusal blocks the whole tree: one oversized pack
stopped a preview deploy of everything else. Two parts crossed the cap when their merged
document was rebuilt (community ch3 p3 24.7 to 35.6 MiB, surg ch1 p1 22.6 to 34.9 MiB).

The decision, taken by main on 15 Dec: do not shrink the document to fit the host. For a part
whose merged is too large, the merged lives beside the zip at packs/<subj>/ch<C>/p<P>/merged_EN.pdf
and is removed from the zip. functions/pf/[[path]].js already supports this - when the zip has
no merged for the requested language it serves the loose file (the `looseFirst` path) - so the
route is unchanged for a student. Both parts verified after the change: /pf/community/ch3/p3/en
280 pages, /pf/surg/ch1/p1/en 279 pages, zips now 13.7 and 11.8 MiB.

A fresh preview answers 404 for roughly its first minute; a 404 on a preview is not a broken
part until the second fetch. Measured again at the second fetch both routes were correct.

Standing note: the loose copy must be kept in step with the zip member, which merge_lessons now
does for every part it merges (sync_loose). A loose copy nothing rebuilds goes stale - 22 of 494
parts were carrying one shorter than their own lessons.

## A part number is not a prefix

check_served.py compared each part with the document the site serves by globbing
`packs/<subj>-ch<C>-p<P>*.zip` and taking the last match. For part 1 that glob also matched
p11, p12 and p13, so part 1 was measured against part 13's document. Its second fault was
picking a hashed staging copy over the published pack of the same part, and a legacy-named
member over the exact `merged_EN.pdf` beside it.

Measured on 15 Dec 2026 before the fix: 74 parts reported "this pack is not the document the
site serves" out of 1,998 checked. After anchoring the part number and preferring the
published pack, then the exact name, 1,977 match, 21 are paid, and 0 size findings remain.
The whole 87-row size class in the served baseline was this comparison, not drift: no part
ever served a different document. Only one real finding is left in the catalogue
(phys ch4 p3, three row titles match no lesson in the pack).

Positive control, so the gate is known to still fire: a fake pack of 51 bytes for a real part
still fails with SERVED SIZE 564264 != pack 51. A check that cannot fail proves nothing.

**Rule:** anchor a part number when it becomes a filename pattern. Then two more, because the
same fault has two halves: prefer the published artifact over the staging copy of it, and the
exact name over a legacy one. A check that reads a staging file, or a legacy-named one, is
reporting on something a student will never see.

The evidence for the change to gate state is in the repo, not in /tmp, because /tmp is not
there tomorrow: docs/baselines/served-baseline-2026-12-15-pre-globfix.json holds the 88-row
baseline the fix replaced (87 of them this comparison), and
docs/baselines/served-baseline-2026-12-15-post-globfix.json holds the 1-row baseline that
replaced it. The live file publish.sh reads is still /tmp/mye/served-baseline.json.

## A tracked defect is named every run, not suppressed and not blocking

pgcard ch1 p13 serves a merged document of 218 pages against 206 pages of its own six lessons: twelve
pages of two-page draft lessons appended after the full lessons, marked not clinically verified, one of
them discussing endoscopy inside a catheter-ablation block. Production is byte-identical to the tree, so
no deploy changes it, and refusing every unrelated change until it is fixed would get the gate routed
around within a week.

`docs/audits/known-issues.json` holds it with its todo id. `check_new_parts.py --known` prints it on
every run as `KNOWN (tracked, not blocking): ... [todo-...]` and does not count it as a blocker. Nothing
goes in that file without a todo id, and the line disappears when the defect does.

## The two gate suites are complementary, and a ceiling made that visible

publish.sh runs: preflight, fpr, credit_audit, verify_manifest_hashes, scope_cards, check_served,
check_lessons, check_prices, check_parts, tree_manifest. pages_deploy --gates-only runs: check_new_parts,
check_merged_size, check_index_parity, check_merged_identity, check_practical_parity, check_img_assets,
gen_dl_map. The lists are disjoint - not one script appears in both - so the stage is long because both
run inside one invocation, not because either duplicates the other.

What surfaced it was a 118-second call ceiling turning a ~140-second stage into a timeout. The lesson is
not "delete the duplicate"; it is "measure before assuming a long stage is wasteful", because the fix for
a real duplication (delete it) and the fix for two complementary suites (split the invocation, recording
both halves) are opposite, and guessing wrong either drops checks or adds bookkeeping to a fault.

## A wildcard rule in `_redirects` beats an exact rule whenever a static file sits at the path

Measured on 16 Dec 2026 while retiring the duplicate msk lesson `msk-ch1-p3-L27.pdf`. Three cases, one rule:

| wildcard matches the path | static file at the path | what answers |
| --- | --- | --- |
| no  | yes | the exact rule (301 to the new name) |
| yes | yes | the wildcard (302 to `/dl/_blocked`), even with the exact rule on the line above it |
| yes | no  | the exact rule (301 to the new name) |

The measurements, in the order they happened:

1. `/dl/PAT-ch3-Neoplasia.pdf` 301 -> `/dl/MYE-pat-ch3-Neoplasia.pdf` while the old file was still in `dl/`.
   No wildcard matches `/dl/PAT-*`, so the exact rule fired with the static file present. Deployment b9c5cab1.
2. `/dl/msk-ch1-p3-L27.pdf` answered 302 to `/dl/_blocked` with the exact 301 on the line above `/dl/msk-*` and the
   duplicate still in `dl/`. The wildcard won. Deployment 4b84af6e.
3. `/dl/msk-ch1-p3-L27.pdf` answered 301 to `/dl/msk-ch1-p3-L9.pdf` once the duplicate was moved out of the tree.
   Same rule, same line, nothing else changed. Deployment 46d54398.
4. Controlled re-test: a temporary exact 301 for `/dl/msk-ch1-p3-L9.pdf` (a path with a static file) placed above
   `/dl/msk-*` still answered 302 to `/dl/_blocked`. Deployment d64d6f91; the rule was removed and redeployed as
   8cd2c6e4, and L9 went back to 302 to `/dl/_blocked` with L27 still 301 to L9.

So: line order does not decide it, and a static file does not by itself shadow a redirect. A wildcard beats an exact
rule for any path that has a static asset behind it, and the exact rule only takes over once nothing is served there.

The wildcards in `_redirects` as of 16 Dec 2026 that this applies to: `/dl/msk-*`, `/paid-packs/*`, `/packs/msk-*`,
`/packs/pgnutrition-*`, `/pf/msk/*`, `/pf/pgnutrition/*`, `/pf/*`, `/packs/library/Modules%20and%20Rounds/MSK/*`.

Why this is worth a section: it fails silently. The rule is in the tree, the deploy reports success, and the path keeps
answering with the wildcard's status. Nobody discovers it from a green deploy. An exact rule under one of these wildcards
needs its target path to be free of a static file, or it needs the wildcard to be narrowed first.

## notes/MYE-pharm-ch3.pdf — UNATTRIBUTED (recorded 16 Dec 2026)

- Arrived on the build box at **2026-12-12 20:38** (mtime), 3,069,024 bytes,
  sha256 `7fd6134862732cb09ff7026ae7c72e28df3f19041aad1253224097fe18cea3f7`.
- Producer signature: headless Chrome print through Ghostscript 9.55 with normalised dates.
  That is the same pipeline the physiology rewrites came out of, so the signature does not
  separate the lanes.
- Not attributable from deploy history: the Cloudflare deployments API returns 75 deployments
  for this project, oldest 2026-12-16T06:49:30Z. The 12 December window is **gone, not empty**.
- No build record on the box names it (tooling repo, site build.json, build records).
- Two hours after the physiology batch that landed 18:26-18:27 the same evening.

Treat as unattributed. Do not guess a lane.

## Packing a part: there is no "fresh pack" path (recorded 20 Dec 2026)

Asked by the pathology lane, answered twice, so it goes here once.

- **A part that already has a served pack** is rebuilt from the served baseline, never from the catalogue row and never
  from an empty directory. Take the served `packs/<subj>-ch<N>-p<M>.zip` as the input, replace or add the members, and
  refresh `lessons.json` pages/bytes from the members themselves. Example: `pat-ch4-p1.zip` 11,191,945 B, sha
  `9888cd4f9fa86a38` was the baseline for the sixteen-lesson rebuild.
- **A part with no served pack** has no baseline to copy, so it uses the assemble-and-check_pack route: assemble the
  members, write `lessons.json`, run `check_pack`, then install the zip. That is the only path for a new part.
- **Never trust `lessons.json` for pages, bytes or words.** The packer copies the stub's numbers on add-only packs. Read
  `pdfinfo` / `pdftotext` off the member. Nine of sixteen rows in pat ch4 p1 carried stub page counts.
- **Manifest counts drift from the archive.** A `MANIFEST.txt` "members: N" line counts the set before any hand
  removal, and a stray `lessons.json` row can name a chapter explanation that duplicates a root file. Compare the
  archive listing to the manifest before believing either.
- Word counts differ by method: `pdftotext | wc -w` on the member read L02/L03 of pat ch4 p1 at 6,446/6,205 where the
  lane reported 5,865/5,668. State the method when a word count is used as a ship bar.

## A 301 on the canonical path hides every file-level check (recorded 20 Dec 2026)

`/notes/MYE-pharm-ch2.pdf` was replaced in the tree with a 141-page build and the served URL kept returning the old
142-page file. The tree file was correct the whole time: `_redirects` line 33 maps that exact path to
`/notes/MYE-pharm-ch2-v2.pdf` with a 301, so the canonical name was never served. Cache-busting, a preview deploy and a
re-hash of the tree file all agreed with each other and all pointed away from the cause.

Rule: when a served path disagrees with its tree file, fetch `_redirects` for the literal path first, then compare a
nonexistent sibling's 404 body to prove the origin. Fix the redirect **target**, keep the canonical name so existing
links keep working, and back up the target's old bytes before replacing them.
