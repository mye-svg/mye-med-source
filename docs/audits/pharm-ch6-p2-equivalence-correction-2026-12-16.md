# Pharm ch6 p2 - the glucocorticoid equivalence correction, and what applying it would touch

Handover received 16 Dec 2026 06:37 from the pharmacology notes lane through main, as
P2-CORRECTION.md. The lane found the fault and verified the sources; it did not edit the
pack. This file records the fault, measures the blast radius, and states why the edit is not
applied yet.

## The fault

p2 lesson 2 prints the classic equivalence (hydrocortisone 20 mg = prednisolone 5 mg =
methylprednisolone 4 mg = dexamethasone 0.75 mg) with no source stating those four numbers,
and the guideline the pack cites gives 0.25 to 0.5 mg for dexamethasone, which excludes 0.75.

Carrier found by the notes lane: Endotext, Glucocorticoid Therapy and Adrenal Suppression,
NCBI Bookshelf NBK279156, Table 1 - prints all four numbers verbatim. Conflicting authority:
ESE and Endocrine Society joint guideline, JCEM 2024;109(7):1657, doi 10.1210/clinem/dgae250,
which gives ranges and excludes 0.75 mg of dexamethasone.

Proposed edit (the lane's words): keep the table, cite Endotext, and add - "Endotext's table
gives 0.75 mg of dexamethasone for the same equivalent dose, while the 2024 joint guideline
gives a range of 0.25 to 0.5 mg. The two sources differ on that drug, so an equivalence is a
starting point for the arithmetic and not a law."

## Blast radius inside p2.zip (measured 16 Dec 06:37)

Files carrying the four numbers, by count of matches:

    Lessons/L02_..._EN.pdf          2
    Lessons/L02_..._AR.pdf          2   (Arabic text, Western digits)
    merged_EN.pdf                   2
    1_Explanation_EN.pdf            2
    Bank/9_QuestionBank_EN.pdf      4   questions 10 and 167, plus their answer lines
    Bank/4b_Exam2_EN.pdf            1   question 2
    Bank/question_bank.json        15   the data the app reads for the bank
    lessons.json                    3   written-question answers the app shows

Outside the zip: packs/library/Basic Sciences/Pharmacology/Chapter 06/Part 02 - Pharmacology
Chapter 6 Part 2.pdf is a rendering of the pack (87 per cent of pack p2's sampled sentences
appear in it, and it carries the equivalence paragraph and 14 instances of 0.75), so it
regenerates with the pack.

## The part the edit does not cover

Two bank items assert 0.75 as the single right answer - question 10 and question 167, the
second of which is worded "The equivalence dexamethasone 0.75 mg corresponds to". If the
lesson gains a sentence saying the two authorities differ on that drug, the bank still marks
0.75 as the answer with no such qualification. A pack whose lesson says "the sources differ"
and whose bank marks one side of the difference correct is self-contradictory in a way a
student can hit in the same session.

So the edit needs one decision from the lane before it can be applied: keep those items as
they stand (defensible only if the answer text says it follows Endotext), or reword them to
ask what Endotext's table gives.

## Why it is not applied

p2's lesson source is in neither lane's tree. The notes lane states its tree does not hold it.
My census agrees: no lesson.json or sources.json for any pre-standard part exists in this
repo, and 2,001 of 2,007 packs exist only as a finished pack. The pack assembler is here
(mkhtml.py, mkexam.py, topdf.js, gen_publish.sh) and the zip plus its library rendering are
in the deploy tree, so assembly and placement are this lane's. The lesson text is not.

Regenerating L02 from source is therefore impossible today for anyone. The alternatives are
to hand over corrected L02 text in EN and AR and regenerate, or to patch text inside the
generated PDFs, which is not a rebuild and would break layout silently, in two languages.

## What a correct rebuild would change

Inside the zip: L02 EN, L02 AR, merged_EN, 1_Explanation_EN, Bank/9_QuestionBank_EN,
Bank/4b_Exam2_EN, Bank/question_bank.json, lessons.json. On the wire: two files -
packs/pharm-ch6-p2.zip and the library Part 02 PDF.

## Also unresolved, and marked rather than invented

* methylprednisolone 500-1000 mg daily for 3 days - no carrier in either source.
* calcium 1000-1200 mg daily - no carrier in either source.

Both should carry a visible unsourced mark until a carrier is read.

## Is p2's text recoverable, or lost? (measured 16 Dec 06:40)

Not lost. Not a source either.

Every printed word survives in the PDFs' text layers. The PDFs also keep font size, weight,
colour and position for each run: pdftohtml -xml on L02 EN returns 12 font specifications
(title at 29pt, headings at 23pt, body at 19pt, bold marked by a subset prefix, coloured
callouts at 19pt) plus top/left/width/height per text run. So headings, bold and callouts are
mechanically recoverable, not guesswork.

No authored source exists. Searching all of /downloads and /tmp for a distinctive L02 sentence
("Equivalent doses are worth memorizing roughly") returns only PDF extractions and the notes
lane's own handover PDF (pharm-ch6-p2-en.pdf, 41 pages, itself a rendering). There is no
markdown, HTML or JSON carrying this lesson's text anywhere on this machine.

The Arabic side is worse than the English. The L02 AR text layer holds 348 bidi control
characters in a 6,156-character lesson - 5.7 per cent of the characters - with runs split
across lines and padded with spaces. That text has to be cleaned and re-shaped before it can
be typeset, which is a separate pass per lesson.

What is gone for good: the authored HTML/CSS that mkhtml.py produced, footnote markers as
structure rather than characters, figure placement and alt text.

### A route that would work, with an acceptance test

extract text and structure -> reconstruct the page -> re-render with mkhtml.py and topdf.js ->
diff the new PDF against the original page by text, order, font size and page count. The diff
is the acceptance test: a re-render that reproduces the original page is a rebuild, and one
that does not is visible rather than plausible. That turns "rebuildable?" into a measurement
per lesson.

### Correction to the handover

p2 does not print the equivalence as a table. Lesson 2 prints it as one prose sentence:
"Equivalent doses are worth memorizing roughly: hydrocortisone 20 mg equals prednisolone 5 mg
equals methylprednisolone 4 mg equals dexamethasone 0.75 mg." The table the lane describes is
Endotext's Table 1, not anything in the pack. This does not change the fix, and it puts p2 at
the easy end of the rebuild problem: one sentence in prose, no column structure to
reconstruct.

## The acceptance test, proved on L02 EN (16 Dec 06:44)

Ran the round trip on p2 lesson 2, English, 3 pages: extract text and structure, reconstruct
the page, re-render, diff against the original. Working directory /tmp/pharm6check/rt;
nothing touched in the deploy tree.

Method: pdftohtml -xml recovers every text run with its font size, weight, colour and
position. recon.py rebuilds an HTML page from that - blocks classified by size and colour
(band, section heading, sub-heading, note, body), paragraphs split on vertical gaps, inline
bold and coloured runs preserved - and the page is rendered with the same route the packs use
(Chrome via puppeteer, A4, margins 15/15/21/15 mm). diff.py compares page count, word tokens
and order, and the character-weighted font-size mix.

Two calibrations were needed, and they are corpus-level, not per lesson:

* Type scale. pdftohtml reports sizes in pixels at 1.5x points, so CSS pt = units / 1.5. Chrome
  then rounds each font size to a whole pixel, so every size has to be set about 0.8 units
  high. Before that the body came out at 16 units instead of 19; after it, the mix matches.
* Paragraph breaks. First pass merged the whole lesson into one block. The gap histogram shows
  intra-paragraph gaps of 32-34 units and paragraph breaks of 38-41, so the threshold is 37.

Result on the four measures:

    page count        3 original, 3 rebuilt
    text              720 word tokens original, 711 rebuilt, ratio 0.973;
                      word multisets identical - the six token differences are punctuation and
                      hyphen boundary artifacts of the original's own extraction
                      ("activity ." vs "activity.", "500-1000" vs "500- 1000")
    order             same sequence; no reordering
    font size         identical mix, to one decimal place, across all seven sizes:
                      19: 91.4%, 14: 2.3%, 15: 2.2%, 12: 1.2%, 23: 1.2%, 29: 0.9%, 17: 0.8%

What does not reproduce on the first pass, and it is visible rather than subtle:

* Bullet markers. They are drawn shapes, not text: the XML has 0 image elements and no bullet
  character, so a reconstruction has to infer list items from indentation and synthesise them.
* The cream callout box behind the section heading. Also a drawn rectangle.
* Per-page word distribution: 223/276/212 rebuilt against 250/292/178 original, because
  paragraph spacing is a little larger, so content flows onto page 3.
* The band's small line wraps differently ("dosing patterns" moves to a second line).

So the route reproduces text, order, type scale and page count, and the diff localises what it
misses. Bullets and background boxes need shape recovery (path or image extraction) or an
inference from indentation, which is a separate cost per lesson and the reason "recoverable"
is not the same claim as "recoverable cheaply". The Arabic pass adds the bidi cleaning on top.

Marginal cost per lesson after the corpus-level calibration: one extraction, one
reconstruction, one render, one diff - minutes, not hours. The calibration itself does not
repeat per lesson.

## Shape recovery attempt, L02 EN (16 Dec 06:50)

Second pass: read the vector operators instead of only the text XML, so background boxes and
bullets come from the page content stream rather than from an inference about indentation.
mutool draw -F trace gives every fill with its colour and its geometry.

What the original draws on the three pages, deduplicated by colour and bounding box:

    page 1: 2 backgrounds, 15 highlights, 9 markers, 1 other
    page 2: 4 backgrounds, 18 highlights, 6 markers, 2 other
    page 3: 4 backgrounds, 0 highlights, 0 markers, 1 rule, 1 other

Backgrounds are exactly the structural boxes: the header band, the section callout with its
5.2 pt gold left bar, the written-questions panel, and each question box. Highlights are the
pale rectangles behind emphasised phrases. Markers are zero-area fills - a degenerate path at
x = 53.2 pt, 9 pt left of the text - so the original marker carries no geometry at all.

Result of the second pass, on the same five measures:

    page count        3 vs 3
    text              720 vs 712 tokens, word multisets identical
    order             same sequence
    font size         identical mix across all seven sizes
    drawn elements    backgrounds 10 vs 10, per page 2/4/4 on both sides - exact
                      highlights 33 vs 27 (page 1: 15 vs 19, page 2: 18 vs 8)
                      markers 15 vs 0

So background recovery is exact and corpus-level: geometry in, box out, no judgement. The
highlights are recovered but paint at a different granularity - the original draws one
rectangle per highlighted phrase, the reconstruction one per span, so a phrase that crosses a
line break or a block boundary becomes two. The markers are the hard case: the original shape
is degenerate, so a marker has to be synthesised, which is an inference rather than a
recovery, and the synthesised square is not appearing in the output yet.

Visually the second pass is closer and still not the same page: the callout and the panel are
back, the highlights are back, the bullets are not, and the header band's two lines run
together because the reconstructed spacing between them is wrong.

Time spent on the two passes: about 25 minutes, most of it in the reconstruction script rather
than in the calibration. The honest cost answer at this point is that backgrounds and type
scale are corpus-level, highlights need a merge rule that is also corpus-level, and markers
need a per-corpus decision about what shape to synthesise - but the reconstruction's vertical
rhythm (the spacing that decides where pages break) is per-lesson tuning, because it is being
recovered from measured gaps rather than from a style the source declared.

## Verdict, 16 Dec 06:50: the answer is no, and the reason is the page rhythm

Closed here. The question was never whether a page can be rebuilt; it was whether a lesson can
be rebuilt cheaply enough to matter at 10,961 pre-standard lessons.

Corpus-level and matched: type scale (seven sizes, identical mix), paragraph threshold (37
units from the gap histogram), background boxes (10 against 10, per page 2/4/4 on both sides).

Needs one more corpus-level rule: highlights, because the original draws one rectangle per
highlighted phrase and a span-based reconstruction splits a phrase that crosses a line break.

Not cheap, and this is the deciding piece: the vertical rhythm that decides where pages break
is per-lesson tuning. A rebuilt lesson whose pages break in different places is not the same
lesson; it is a lesson that needs layout work per lesson, which is weeks of work however good
the calibration gets. The marker is a detail that cannot change that verdict - it is
synthesised because the original shape is degenerate, and its failure to paint is a
render-layer issue worth chasing only if the verdict had been yes.

## What this establishes for the record

* The site's lessons exist as renderings; the authored text behind them survives only as a
  rendering of itself.
* 10,439 of 10,961 pre-standard lessons sit in parts with no sources.json (95.2 per cent);
  2,001 of 2,007 packs exist only as a pack.
* The PDF text layers carry every printed word, so a lesson's words are not lost even though
  its source is. The Arabic text layer is polluted: 348 bidi control characters in a
  6,156-character lesson, 5.7 per cent, with runs split and padded.
* Text, order, type scale and background boxes are mechanically recoverable. Bullets and the
  page rhythm are not, cheaply.

## The correction's status

The p2 equivalence correction is QUEUED BEHIND A REBUILD THAT WILL NOT HAPPEN, and it is
recorded that way rather than as work in progress. It is not blocked on a lane, a handover or
a decision: applying it needs L02's source, L02's source does not exist, and reconstructing
L02 is not worth the cost. Questions 10, 167 and exam item 2 stay as ruled - reworded to ask
what Endotext's table gives, with the answer naming the source - if and when the pack is ever
rebuilt for another reason.

Nothing was applied, nothing rebuilt, nothing deployed.
