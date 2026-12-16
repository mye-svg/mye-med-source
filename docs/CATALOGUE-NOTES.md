# Catalogue notes

## content-index.json: duplicate lesson numbers (measured 16 Dec 2026)

Scope: 2,005 parts carry lesson rows, 18,995 rows in total. **13 parts carry a repeated `n`,
46 extra rows in the whole file.**

The thirteen: forensic 1/1 (4 extra), phys 2/1 (6), parasit 1/1, 1/2, 2/1, 2/2, 3/1, 3/2, 4/1
(4, 4, 4, 4, 3, 4, 4), pat 1/1 and 2/1 (2 each), pgchest 2/3 (1), pgchest 3/1 (4).

**The duplicates are the same lesson recorded twice with different word counts, not extra
lessons.** parasit 1/1 n=15 "Blastocystis, Microsporidia..." appears at 547 words and again at
659; pat 1/1 n=17 "Ischaemia-Reperfusion Injury..." at 543 and again at 651. One of the two
records describes a file that no longer exists: a **stale record, not a duplicate one**.

pgchest 3/1 is a numbering offset, not lost content: new n=1 "Recognising interstitial disease"
is old n=2 "Recognising Interstitial Lung Disease" (13,066 words), n=2 is old n=3 (12,619), n=3
is old n=4 (14,362), n=4 is old n=5 (12,527). The newer set adds two lessons the old set lacks:
n=5 "Non-fibrotic interstitial disease" and n=6 "Monitoring and prognosis". Keeping either set
alone loses something: the new one has no word counts, the old one is missing two lessons.

Consumers: the app fetches packs/index/<subject>.json first (cache no-cache) and falls back to
the content-index (PACKIDX) only when that fails. packs/index/*.json has **0 duplicate numbers
across 2,032 parts**.

Fallback tested 16 Dec with /packs/index/ returning 404 in the live page: subjIndex('parasit')
returned the same 14-row part as the live index, no duplicates, so that fallback path is not
where the duplicated rows surface. The search path was **not** verified: the same network block
that starves the subject index also left the search page at "Searching...", so that consumer
still needs its own test with only the subject indexes blocked.

**Rule for any future dedup: keep the row whose file exists.** Title recency is not evidence.

## Retraction and the search consumer (16 Dec, later)

My first reading said search returned "No results" in a clean page and might be dead. **That was
my harness, not the app.** Search works: fresh page, nothing blocked, the app's own box
(`#sinput`), "anatomy" returns "LESSONS AND CHAPTERS (14)". The first keystroke shows
"Searching..." while the index loads, and my earlier runs also typed into the wrong input.

Search does **not** index lesson titles. "Blastocystis", a title that exists twice in
content-index, returns "No results"; "Ischaemia-Reperfusion" returns 3 videos and 8
related-by-meaning items and no lesson row.

So the 46 duplicated rows surface in neither tested path - part list (falls back clean, 14 rows
for parasit 1/1) nor search (lesson titles not indexed). Treat them as a **stale artefact in a
fallback file**, not a student-visible fault. Do not deduplicate: if no consumer reads those
arrays, the honest fix is regenerating content-index.json.

## Lesson-title search hit rate (measured 16 Dec, clean page, real search box)

Ten exact lesson titles, one per subject, typed into `#sinput`:

- **10 of 10 returned the pack that contains the lesson; 0 of 10 returned the lesson row.**
- Example: "Atrophy and hypertrophy" -> LESSON PACKS (1) "Cell Injury, Cell Death and
  Adaptations", 16 lessons, plus 2 videos and 5 related packs; no row for the lesson itself.
- Closest to a lesson hit: "Mechanics of breathing" -> "Part 1: Mechanics, Volumes and
  Ventilation INTERACTIVE LESSON · PHYS/2/1" (an interactive-lesson object, not the lesson row).
- Two of the ten still read "Searching..." at 2.4 s after typing (cold index). Slow index, not
  a missing one - but a student who types fast sees it often. **Cold-index time not yet
  measured.**

Decision (owner, 16 Dec): pack-level results are good enough for now. **Fix the data first,
then index lesson titles** - indexing titles from content-index's lesson arrays before
regenerating that file would put the 46 stale rows in front of a student for the first time.

When titles do go in: check that title hits do not bury the pack result, because today
"related by meaning" is doing the work the title index would do.

## NAMED REPLACEMENT: pgclinicalpathology ch4 p1 (recorded 16 Dec, not yet made)

Two packs exist for one part and the site serves the older one.

**Deployed today** - `packs/pgclinicalpathology-ch4-p1.zip`, live 200, 207,725 bytes,
sha256 `ce75ee8b53506d59...`, byte-identical to the deploy tree copy. Inside: 5 entries;
`lessons.json` has **1 row** - n=1 "Malignant Haematology", `Lessons/L1_EN.pdf`, 1,523 words;
`Lessons/L1_EN.pdf`, `1_Explanation_EN.pdf` and `merged_EN.pdf` are byte-identical
(80,577 bytes, sha `a225a960...`); `manifest.json` built **2026-12-10**, `chapter_pdf: true`,
source "chapter-level PDF already published on the site; this part is that PDF, not a lesson
split". Deployed index row agrees: 1 lesson, 5 pages, 80,577 bytes.

**Not yet deployed** - the pathology lane's rebuilt pack for the same part: **16 lesson rows**,
row 5 is "Haemostasis I: primary haemostasis and platelets" (L5 of 16, numbered by that pack's
own catalogue). "Malignant Haematology" does not appear in it at all. L1-L4 are still being
written (L6 is next, already sourced); the lane holds L5 at
`/downloads/MYE_N Clinical Pathology ch4 p1 L5 - Haemostasis I primary haemostasis and platelets-8275f330.pdf`
(33 pp, sha `a0cae1c08df9aa818e07707db00f2ca66c3bb118fa833fd9d17c0648e7b625d8`, kit 6.380).

**Nothing is stale.** The deployed pack carries the lesson its catalogue row names. When the
16-row build ships it **replaces** Malignant Haematology - a content removal by replacement, so
it needs the owner's word, named in the same message as the deploy (standing rule: nothing is
deleted without his approval).

## Numbers that were never true (running list, 16 Dec 2026)

Each of these is a value in a catalogue that no measurement ever produced. The pattern is the
same every time: a number that was copied forward, guessed, or generated before the thing it
describes existed.

- `content-index.json`, msk ch1 p2 L14: `words_en` **633**. The deployed PDF is 9,547 words; the
  replacement built today is **10,081**. 633 was never a count of anything.
- `content-index.json`, duplicated rows: the same lesson recorded at **547 and 659** words
  (parasit 1/1 n=15) and **543 and 651** (pat 1/1 n=17). One of each pair describes a file that
  no longer exists.
- `/lessons.json` `count`: **177** while the array held **180**. Fixed 16 Dec (deploy 88c4dd12);
  the live file now reports 180 and holds 180.
- `lessons.json` for anat-ch8-p1: **9 pages, 2,888-3,392 words** for sixteen rows whose PDFs are
  **5-7 pages, 1,919-2,850 words**.

Conclusion to act on later: these are not repairable one at a time with confidence. The rows
need a **rebuild from source** (page count and word count measured off the shipped PDF), not
another round of repairs - a repaired number is still a number nobody measured.

**Fifth instance, 16 Dec - and the conclusion it forces.** msk ch1 p2 is the same part, two rows,
two placeholders: L14 said **633** words (real count 9,547, then 10,081, then 10,154) and L15 said
**619** (real count 10,844 before the rebuild, 11,433 after). A number that appears twice in one
part and is wrong both times was not carried forward - it was **written without being measured**.

So content-index's word counts cannot be trusted anywhere, and the rows are **not repairable one
at a time**: the honest fix is to recount every row from the served files in bulk, once the
Functions are back and the files can be read. Do not patch individual counts in the meantime.

**Third number, 16 Dec - the field is generated, not stale.** msk ch1 p2 again: L14 **633**
(real 10,154), L15 **619** (real 11,433), L16 **581** (real 11,625). Three consecutive rows of
one part, all three wrong, all three far below the real count. Nobody types 581 for an
eleven-thousand-word lesson: whatever writes `words_en` fills it with something that is not a
measurement.

**Queued work (not tonight): recount every `words_en` row of content-index.json from the PDFs in
the deploy tree** - the files are on disk, so this does not need the Functions. Report how many
rows disagreed and by how much, because the same generator may have filled other fields the same
way, and a measured number is the only way to find out.
