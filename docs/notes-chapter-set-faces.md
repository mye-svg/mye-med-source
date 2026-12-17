# Notes chapter set: the shelf rebuild, old page counts and new

The notes chapters were rebuilt to the shelf faces - Liberation Serif for body text,
Liberation Sans for furniture (running heads, footers, tables, captions) - replacing
builds set in Poppins. Poppins sets wider than Liberation Serif, so the same prose
reflows shorter. The page count in `notes/books.json` therefore drops on every
rebuilt chapter, and the drop is a face change, not missing content.

Read this table before treating a shorter chapter as a lost section.

| chapter | before (Poppins) | after (shelf) | pages |
|---|---|---|---|
| ch3 Neoplasia | 162 | 135 | -27 |
| ch5 Diseases of the Immune System | 172 | 144 | -28 |
| ch6 Medical Genetics | 156 | 133 | -23 |
| ch8 GI and Hepatobiliary Pathology | 126 | 107 | -19 |

Each rebuilt chapter is the same length as that chapter's original shelf build, which
is the check that nothing was dropped in the reflow.

## Where the numbers live

`notes/books.json` carries `p` (pages), `sha256` and `s` (size) for every chapter, and
the deploy gate refuses a deployment when those disagree with the file they name:

    DEPLOY REFUSED: notes/books.json disagrees with the file it names

That refusal is expected on a replacement: update `p`, `sha256` and `s` for the
chapter in the same commit as the PDF, then deploy.

## Face census, 17 Dec 2026

Chapters on the shelf faces (Liberation only): ch1, ch3, ch5, ch6, ch7, ch8, ch9,
ch10. Chapters still on Poppins in the deployed tree: ch4, ch11, ch12.

The rebuild set the notes lane is delivering is ch2, ch3, ch4, ch5, ch6, ch8, ch11,
ch12. ch3, ch5, ch6 and ch8 are published; ch4, ch11 and ch12 were still Poppins in
the tree when this note was written.
