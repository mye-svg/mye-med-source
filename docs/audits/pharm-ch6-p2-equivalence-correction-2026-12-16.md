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
