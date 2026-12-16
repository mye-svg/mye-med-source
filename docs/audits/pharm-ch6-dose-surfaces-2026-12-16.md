# Pharmacology chapter 6 - which surfaces print doses, and is the live file the one we think

Measured 16 Dec 2026, 06:21-06:25. No deploy, no change to any served file.

## Why

The chapter was built from 27 FDA prescribing-information labels fetched through a tool that
truncates at 50,000 characters, so its labelled doses may rest on partial label text. Before
any decision about the chapter, which surfaces carry those doses had to be known.

## The live file

Fetched from production, not read from a build record:

    https://mye-med.pages.dev/notes/MYE-pharm-ch6-endocrine-drugs.pdf
    200, application/pdf, 3,183,072 bytes, 161 pages
    sha256 d3dc388d1867e8e750bfebf6194962b2c74e70119d118e5321125f1baae571d7

Identical bytes at https://mye-med.pages.dev/dl/MYE-pharm-ch6-endocrine-drugs.pdf (200).
notes/books.json on the wire lists chapter 6 at 161 pages, "3.0 MB", same filename.

The tree's delivery note documented the 14 Dec build (162 pages / 3,211,891 / 4e69fb72) as
the delivered file. A 15 Dec 09:42 build replaced it. The note has been corrected in place
(/tmp/msk22/notes/MYE-pharm-ch6-delivery-notes.md) and now records all three generations.

## Method

Downloaded all six pack-side surfaces from production (three zips, three library part PDFs),
extracted every PDF in each zip with pdftotext -layout, and counted lines that contain both a
drug name from the chapter's drug list and a number followed by mg, mcg, micrograms, units or
U. Counts, not judgement: this says where a dose is printed, not whether it is right.

## Result

    surface                                lines   distinct drugs
    notes chapter (2 identical copies)        83   29
    course pack p1 (zip + library part 1)     29    5  insulin, glucagon, levothyroxine, metformin, methimazole
    course pack p2 (zip + library part 2)     65    5  prednisone, prednisolone, methylprednisolone, dexamethasone, hydrocortisone
    course pack p3 (zip + library part 3)      0    0

Probes for the five things the chapter prints:

* insulin starting dose - PRESENT in the packs: "The gentlest start is basal insulin at
  bedtime (often 10 units or 0.1-0.2 units/kg)" in p1 lesson L02, in p1's merged and
  explanation files, and in library part 1.
* titration interval - PRESENT in the packs: "titrated by 2 units every 3 days" in p1.
  The chapter itself says no more often than every three to four days.
* sulfonylurea dose - ABSENT from every pack. The packs name gliclazide, glimepiride,
  glipizide and glibenclamide as a class and print no mg dose for any of them. The labelled
  figures (glimepiride 1-2 mg start, 8 mg maximum, repaglinide 0.5 mg) are in the chapter only.
* SGLT2 dose - ABSENT from every pack. The packs name dapagliflozin, empagliflozin and
  canagliflozin; the labelled 5/10 mg, 10/25 mg and 100/300 mg are in the chapter only.
* vasopressin/desmopressin dose - ABSENT from every pack. The packs discuss desmopressin's V2
  action and its hyponatraemia risk with no number. The only numeric dose found anywhere
  outside the chapter is none: 0.1-0.8 mg a day and 0.05 mg appear in the chapter alone.

The library part PDFs are renderings of the packs, not slices of the chapter: 88 per cent of
pack p1's sampled sentences appear in library part 1, and 0 per cent of the chapter's do.

Limitation: a dose split across table cells could escape the line-based count. The
sulfonylurea and SGLT2 findings were also checked by reading every mention of glimepiride,
dapagliflozin, empagliflozin and desmopressin in the pack text, and none carries a dose.

## Answer key, re-checked on the live build

The delivery note's central claim is about the answer key, so the live file was measured
against the two files it succeeded. Definition: a step is ascending when the next answer is
the following letter (A->B, ..., E->A). Period is exact equality at a fixed lag.

    13 Dec 154p (ef2db071): 59/59 ascending, best period 5 at 100% (A B C D E repeating)
    14 Dec 162p (4e69fb72): 15/59 ascending, best period 3 at 32%, 12 answers per letter
    15 Dec 161p (d3dc388d, LIVE): 15/59 ascending, best period 3 at 32%, 12 per letter,
                                  answer sequence identical to the 14 Dec build

The fix survived the 15 Dec rebuild. One correction to the note: the old file's cycle was
period 5, not period 3 as the note said; the 59/59 figure was right.
