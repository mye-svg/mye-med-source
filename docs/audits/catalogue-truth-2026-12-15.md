# Catalogue truth, 15 Dec 2026

Measured against what the app actually reads: `packs/index-core.json` plus the name table in `assets/www/js/app.js`. The app does not read `/api/lessons-index.json`.

## 1. Display names

`SUBJ` in app.js holds 94 subject tiles, every one carrying both an Arabic and an English name. There are no empty names.

Two subjects exist in index-core with no tile, so they are never shown: `postgrad` (4 chapters, 4 parts, 0 lesson rows) and `int-med` (1 chapter, 3 parts, 0 lesson rows). Nothing is lost to a student because neither carries a lesson row.

One tile exists with no subject in index-core: `chest`, "Chest Medicine" / "الصدر". `packs/index/chest.json` holds 12 parts and 36 lesson rows, and there is no `chest-ch*.zip` in `packs/` or `paid-packs/` at all. The app reads `PACKIDX.subjects[sid]`, so this tile has nothing to render behind it. `pgchest` is a separate subject with its own tile and its own packs.

## 2. Does every part resolve to a pack that opens

1,998 parts carry lesson rows in index-core. Every one of them has a pack on disk and a reader route that answers:

    1,977 parts   /pf/<subj>/ch<C>/p<P>/en answers 200
       21 parts   answers 401, the paid parts
        0 parts   no pack on disk
        0 parts   route broken or missing

Lesson counts agree everywhere they can be read: 0 parts have an index row count that differs from the pack's own lesson list.

## 3. The 84 parts whose lesson count cannot be read from the pack

These packs carry no `lessons.json`, so the count comparison has nothing to compare against. The rows still serve; what is missing is the pack's own list of what it holds.

    micro 11, git 11, heme 11, msk 11, nerv 10, forensic 8, renal 6, parasit 4,
    hist 3, endo 3, repro 3, phys 2, anat 1

Full list in `catalogue-truth-2026-12-15.json`.

## 4. A check that could not fail on half the library

`lessons.json` is written two ways: a plain array (1,011 parts) and an object with a `lessons` array (903 parts); 84 have none. `check_served.py` only accepted the array shape, so its lesson-count comparison was silently skipped for 987 of 1,998 parts. Fixed today with a normaliser, and proven with a control: a copy of a real pack whose lesson list holds one lesson for an 18-lesson part now fails with "pack lists 1 lessons, index has 18 rows", and the real pack still passes.
