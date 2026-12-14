#!/usr/bin/env python3
"""The one definition of a lesson's numbers, and the one engine that produces them.

What a word count means here: whitespace tokens of the Latin text on the page, counted by PyMuPDF,
which reads what is visible. Decided on 2026-12-14 after two engines disagreed by nearly 2x on two
single-page lessons. Rendered to an image, both pages visibly hold about 330 words: PyMuPDF said 330
and 340, pdftotext said 583 and 534, because pdftotext reads the whole content stream including text
that is not drawn, and on one page it also folded 21 Arabic tokens into the English count.

Three rules, all decided together:
  1. PyMuPDF, not pdftotext.
  2. words_en counts Latin tokens only; Arabic tokens are excluded and counted separately as words_ar.
  3. If the two engines differ by more than 5 percent on a file, the row is unmeasurable: it keeps its
     old value, is marked, and no later pass writes either engine's number there. Two engines that far
     apart mean the file holds text one of them cannot see, and that is not a number to publish.

Every number written from this module carries ENGINE and RULE with it, so a later pass knows what
produced it instead of inferring it.
"""
import re
import subprocess

ENGINE = "pymupdf 1.28.2"
RULE = "latin-tokens-v1"
TOLERANCE = 0.05
ARABIC = re.compile(r"[\u0600-\u06FF]")


def measure(path):
    """{'pages','words_en','words_ar','why'} - why is set when the row must not be written."""
    import pymupdf

    doc = pymupdf.open(path)
    try:
        text = "\n".join(page.get_text() for page in doc)
        pages = doc.page_count
    finally:
        doc.close()
    tokens = text.split()
    latin = sum(1 for t in tokens if not ARABIC.search(t))
    arabic = sum(1 for t in tokens if ARABIC.search(t))

    out = {"pages": pages, "words_en": latin, "words_ar": arabic, "why": None}
    other = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout
    other_words = len(other.split())
    high = max(len(tokens), other_words)
    if high:
        gap = abs(len(tokens) - other_words) / float(high)
        if gap > TOLERANCE:
            out["why"] = ("the two engines differ by %d%% (%d vs %d words); one of them cannot see the "
                          "same page" % (round(gap * 100), len(tokens), other_words))
    return out
