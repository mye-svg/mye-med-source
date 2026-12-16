# Pack assembly in the kit's shape: the handover

Written 16 Dec 2026 for the app lane. Two scripts, both in `tools/deploy/`:
`assemble_pack.py` (the stage) and `check_pack_shape.py` (its gate). Nothing here publishes.

The kit this was written and re-gated against is **6.380** (archive sha256
`fac18472…c817a59`, identity `c3506f2d…168c3ab61`).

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

Two more, from the same afternoon:

- **Neither source shipped inside the kit builds with its own kit.** Verified again on 6.380:
  `lesson_example_ch1p1L1.json` fails "figure 6.1: the caption names no section" and "figure 10.1:
  the caption names no section" (the rule changed in 6.13); `regress/fixture/lesson.json` fails
  "part 2: has 0 comparison tables, the rule is one" and the same for part 3. A lane that starts
  from the shipped example gets a refusal it did not cause.
- **`markers` does not read a declared absence.** A lesson that declares `references: none` is
  read as SKIP EXPECTED by `refs`, `licence`, `census`, `numbers` and `reforder`, and as a FAIL by
  `markers` the moment it states a number ("states 43 units and carries no citation marker").
  Every medical lesson states numbers, so for those the declaration is unusable. This is with the
  kit lane; do not work around it in a lesson source.

**The verdict shape moved in 6.380 and the stage moved with it.** 6.380 added `completeness`
values beyond `UNCHECKED` (`UNDECLARED` among them) and a `counts.unchecked` field. The stage
refuses any completeness outside `COMPLETE` or `PARTIAL`, refuses a non-zero unchecked count
whatever the verdict says, and names the failed gates. A verdict derived from a value the gate
could not read is not a verdict about the content.

**A figure-free lesson can now reach PASS.** On 6.97 it could not: the figure gates ran over zero
plates, reported UNCHECKED, and an unchecked gate made the verdict FAIL, so a lesson was refused
for having nothing to measure. 6.380 reads a declared `plates_spec: none` as a declared absence.
If you are on an older kit, that refusal is the kit, not your lesson.

## What the fixture lesson can and cannot answer

The fixture (`tools/deploy/tests/make_fixture_lesson.py`) generates a 14-part lesson source that
kit 6.97 builds and its gates pass, and 6.380 builds with five failures. It is filler: uniform
paragraphs, one plate reused twice, one table per part. What it is good for, and what it is not, is
worth writing down so nobody runs it twice hoping for a different answer.

It **can** show:

- that the kit's verdict is what the stage obeys - the same input assembles with a PASS verdict and
  is refused with a FAIL one, naming the failed gates;
- that a real kit build flows through the assembly and out as a pack, with the member named by the
  kit's rule, the lesson JSON and the verdict inside it, and a merged document equal to the member;
- that the verdict contract can move under the stage without the pack shape moving, which is how
  the `UNDECLARED` completeness value was found.

It **cannot** answer whether the renderer changed between two kits. Its layout is filler, so its
`fill` and `parasplit` numbers are a fact about the filler: the 6.97 build had no split and a clean
fill, the 6.380 build of the same source showed a 22.2 pt split on page 7 and a thin page 46. That
difference is not evidence of a renderer change and re-running the fixture will not turn it into
evidence. The question needs a real lesson, same source, one kit apart.

**That question is now answered, and the answer is that 6.380 did not change the renderer.** The
surgery/pediatrics lane rebuilt L4 on 6.380 from the same source with no content edits and got a
byte-identical PDF: sha256 `d9d81aaf…` (prefix as reported), 35 pages, 2,328,098 bytes, the same
hash as its 6.379 build. `parasplit` read 1,183 line gaps on both kits, PASS on both, with no gap
leaving a sentence unfinished; `fill` had the same denominator, the same banners, the same closing
and exempt pages, and the same percentage on all 35 pages, the only differing line in either file
being the kit sha stamp. The one verdict change was `plateboxes` leaving the run, 40 passes instead
of 41, which is not a regression. So the fixture's page-7 split and thin page 46 came from the
filler, and there is no renderer fault here to chase.

It also cannot say anything about a lane's source shape: it satisfies the validator by
construction. And it will always fail `markers`, because it states numbers and cites nothing by
design - which is how the declared-absence contradiction was found, and which is not a fact about
any real lesson.

## What is not done

- The 55 short merges are not measured or fixed here. `--remerge` is written and proven (a 219-page
  merged over 382 pages of members came back as 382, both doors rewritten, both hashes equal); the
  count and the run belong to the app lane.
- The index rows and the `/dl/` files for a part are not written by this stage. They must move with
  the pack or the migration creates a new disagreement: rows naming members that no longer exist
  are a 404 from a healthy zip. The gate prints the index as UNCHECKED rather than guessing.
- A re-merge cannot make a thin part whole. If the members are stubs, the merged document agrees
  with them and the gate says so as a finding about the content, not a pass.
