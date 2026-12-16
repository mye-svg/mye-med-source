# Pack assembly in the kit's shape: the handover

Written 16 Dec 2026 for the app lane. Two scripts, both in `tools/deploy/`:
`assemble_pack.py` (the stage) and `check_pack_shape.py` (its gate). Nothing here publishes.

## The one sentence to hold on to

**The stage produces a pack; the app lane produces a publish; a part is not migrated until both
have happened.** A pack written by this stage and not deployed changes nothing a student sees, and
a part reported as migrated while `/pf/` still serves the old document is worse than a part nobody
touched, because it closes the item.

There are two doors to that document. `/pf/<subj>/ch<C>/p<P>/en` serves `merged_EN.pdf` **inside
the pack** first and `packs/<subj>/ch<C>/p<P>/merged_EN.pdf` **second** (`functions/pf/[[path]].js`,
`staticTry`). The loose copy wins whenever both exist, so rewriting the pack alone leaves the old
document live behind a 200. The stage owns both doors when it is given `--tree`; when it is not, it
says the second door was not looked at and exits 4, which is not success.

## Running it

    # assemble a rebuilt part, both doors owned
    tools/deploy/assemble_pack.py --lessons /tmp/physL --subject phys --chapter 1 --part 1 \
        --seed /tmp/msk22/packs/phys-ch1-p1.zip --out /tmp/phys-ch1-p1.zip --tree /tmp/msk22

    # re-merge a pack from the members it already carries, no lesson input
    tools/deploy/assemble_pack.py --remerge --seed /tmp/msk22/packs/anat-ch3-p3.zip \
        --subject anat --chapter 3 --part 3 --out /tmp/anat-ch3-p3.zip --tree /tmp/msk22

    # grade any pack, assembled or published
    tools/deploy/check_pack_shape.py --pack /tmp/phys-ch1-p1.zip --tree /tmp/msk22

Exit codes: **0** written, shape verified, doors agree where owned. **1** refused, nothing written.
**4** written but not ready to publish - a door or a shape check is unowned. `--dry-run` prints
every step and writes nothing.

`--remerge` requires `--tree`. That is deliberate: a re-merge that cannot rewrite the loose copy is
the two-door fault with a newer file behind one of the doors.

## What the stage writes

    Lessons/<subj4>-ch<C>-p<P>-L<n>.pdf      the kit's own member-name rule (build_lesson.py, 6.43)
    Lessons/<subj4>-ch<C>-p<P>-L<n>.json     the lesson.json that built it
    Lessons/<subj4>-ch<C>-p<P>-L<n>-AR.pdf   the Arabic lesson, carried unchanged
    Lessons/<subj4>-ch<C>-p<P>-L<n>.verdict.json   the kit's qa-verdict for that lesson
    lessons.json                             one row per lesson, from meta.lesson and meta.title
    manifest.json                            pack_shape, lessons, lessons_listed, partial,
                                             merged_rebuilt
    merged_EN.pdf                            rebuilt in this run from the members just written
    PACK.md                                  every member carried, replaced and dropped, with sha256
    ...every other seed member, byte for byte

It refuses, and writes nothing on a refusal: a PDF with no JSON beside it; a JSON with no
`meta.lesson` or `meta.title`; a JSON whose subject/chapter/part is not this part; a lesson number
carried twice; numbers that are not 1..N (a gap is not a renumber); two lessons with the same title
or the same bytes; a `qa-verdict.json` whose verdict is not PASS; a seed carrying a lesson the
source does not (a drop); a seed with two members for one number; a merged document whose pages are
not the sum of the members; an `--out` that already exists or lands inside `packs/` or
`paid-packs/`.

## What the gate checks, and what it will not pretend to know

Two verdicts, because they answer two questions. **shape** is this stage's contract: member names,
rows, titles, duplicate bytes, merged page arithmetic, manifest. **overall** also covers the loose
door, the index and the kit's own gates, and it is NOT GREEN whenever one of those went unseen. A
part migrated from the old shape is shape-PASS and overall NOT GREEN at the same time, and the gate
prints both lines rather than one.

It prints what it examined against what exists (`56 members, 18 English lesson members, 10 Arabic`),
and it says UNCHECKED, with the reason, when it could not see: the loose door without `--tree`, the
index without `--index`, the kit's gates without verdicts in the pack, the content itself, a paid
zip it cannot open.

Two rules inside it that were learned the hard way:

- **A merged document is a document, not a file name.** Eight of the ten packs that were counted as
  "no merged_EN.pdf" carry one under another name (`Anatomy_Ch1_PartN_Merged_EN.pdf`,
  `merged_AR_EN.pdf`). The gate looks for any merged member, prefers the English one, and names
  what it found. An Arabic-only pack is UNCHECKED on the English comparison - comparing an Arabic
  document with English lesson members is how an earlier census produced 104 short merges that did
  not survive one real re-merge.
- **A row's `en` field is a claim about a file, and the file wins.** hist ch3 p1 and hist ch4 p1
  carry rows whose `en` points at `_AR.pdf` members; nine of hist ch3 p1's fourteen "English"
  lessons are Arabic documents. A merge that trusts the field puts Arabic pages inside an English
  part document. The gate fails the row.

## The aux-name fault this gate found in the repo (not fixed here)

`tools/index/derive_index_members.py` line 85 tests `AUX.search(base)` - the words
`merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|part_doc` **anywhere** in a
member's basename. A lesson whose title carries one of them stops being a lesson:
`L10_Clinical_correlations_and_exam_pearls_EN.pdf` and
`L18_Cardiac_Physiology_Cases_and_Exam_Revision_EN.pdf` on phys ch1 p1, for two. On that pack it
turns 18 lesson members into 16 and makes the merged document look 41 pages longer than its
lessons - a false append verdict, produced by the gate's own first draft, which copied that regex.

This stage and gate anchor the test at the **start** of the member's name: a name that begins with
one of those words is an auxiliary file, and a name that begins with a lesson number is a lesson
whatever its title says. The index tool still has the fault; the count is 114 lessons across 75
parts, and it is being fixed there, not here.

## Two kit traps that are undocumented and will cost you the same three iterations

1. **A declared-absence verdict has to travel with the lesson.** The stage reads
   `qa-verdict.json` (or `<slug>.verdict.json`) and refuses a lesson the kit's gates did not pass.
   If the verdict is not carried into the pack, the gate can only report the kit's gates as
   UNCHECKED - "content ungraded" - on a lesson that was in fact graded and passed. That is why the
   pack now carries `Lessons/<slug>.verdict.json`.
2. **`plates-spec.md` lives in the lesson directory's PARENT, and its shape is fixed.** The path
   `check_lesson.py` reads is `os.path.dirname(pdf)/../plates-spec.md`, and it parses `## Plate N`
   blocks, each carrying a `Section: X.Y` line. A markdown table of plates parses as zero plates
   and fails with "placed 2 of 0 plates". A lesson with plates but no spec fails "plates-spec.md
   present beside the PDF".

Two more, from the same afternoon, that are defects at the source rather than documentation:

- Neither source shipped inside kit 6.97 builds with kit 6.97. `lesson_example_ch1p1L1.json` fails
  on four figure captions that name no section (the rule changed in 6.13);
  `regress/fixture/lesson.json` fails on "part 2: has 0 comparison tables, the rule is one".
- A lesson that declares `plates_spec: none` still runs the figure gates over zero plates, they
  report UNCHECKED, and in 6.87 an unchecked gate makes the verdict FAIL. A figure-free lesson is
  therefore refused for having nothing to measure. A declared absence should make those gates
  EXPECTED, not UNCHECKED; that is the kit lane's call, not this one's.

## What is not done

- The 55 short merges are not measured or fixed here. `--remerge` is written and proven (a 219-page
  merged over 382 pages of members came back as 382, both doors rewritten, both hashes equal); the
  count and the run belong to the app lane.
- The index rows and the `/dl/` files for a part are not written by this stage. They must move with
  the pack or the migration creates a new disagreement: rows naming members that no longer exist
  are a 404 from a healthy zip. The gate prints the index as UNCHECKED rather than guessing.
- A re-merge cannot make a thin part whole. If the members are stubs, the merged document agrees
  with them and the gate says so as a finding about the content, not a pass.
