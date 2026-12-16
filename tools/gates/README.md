# Gate tools

Two gates that lived only in one lane's `/tmp` and are committed here so a restart cannot take
them. Both are read-only: they measure a chapter, they do not change one.

## `figgate.py` — figure geometry

Checks every drawn figure in a chapter, with the real font metrics of the font Chromium renders:
a label that does not fit its box, boxes that overlap or leave the canvas, grid rows that do not
match their column count, and a bare label printed on a row band outside any box. Anything found
is a failure, never a warning.

    python3 tools/gates/figgate.py <chapter-dir>      # the directory holding that chapter's figs.py
    python3 tools/gates/figgate.py --selftest

**This is the FIXED version, and the fix is the whole reason it is here.** The original multiplied a
size that already carried `FS` by `FS` a second time (it used 652 where a recorded size needs
493.5), so it only fired below about 8.13 authored units and was blind between 7.57 and 10 pt
printed - the band where a violation of the 10 pt floor actually sits. The fix splits the two
conversions that had been collapsed into one:

- a **box** record stores the NOMINAL size and is drawn at `size*FS`, so printed size is
  `sz * (COLUMN_PT * FS) / w`;
- a **text** record stores a size ALREADY multiplied by FS, so printed size is `sz * COLUMN_PT / w`.

`COLUMN_PT = 494.2` is measured: a 700-unit canvas prints its frame 494.2 pt wide.

## `spancheck.py` — every printed span under 10 pt

Counts every printed span under 10 pt in a chapter PDF, not only the worst one per page, with the
same four named exemptions `gates.py` uses (running head, corner mark, uppercase kicker, inline
citation marker) and no size threshold anywhere.

    python3 tools/gates/spancheck.py ch2 [ch3 ...]

## The one thing a future reader must not have to discover

**The fixed `figgate.py` has never been shown to agree with `spancheck.py` on a real chapter.**
It is committed on the strength of the arithmetic, not of a comparison. On the rebuilt ch2 that
started this work, `spancheck` found 15 spans at 8.84 and 9.30 pt while the ORIGINAL `figgate`
reported 0; the fixed one has not yet been run on that chapter's source, because the chapter
source lives in the notes-kit lane's box and not here.

Until that comparison is run and agrees, **a zero from `figgate` is not evidence** on the 10 pt
floor. Run both on the same chapter and put the two numbers side by side before trusting either.
