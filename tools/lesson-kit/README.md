# Lesson kit: which version to build with

**Build of record for lesson content: 6.94.** It is the last kit known green on a full lesson
build (54 pages, every gate passing).

**Do not build or publish a lesson pack on 6.95 or 6.96.** 6.96 carries a regression reported on
14 Dec 2026: a section heading can strand at the foot of a page with its items overleaf, and a box
is drawn at a negative y. The same lesson.json that is 54 pages and green on 6.94 is 61 pages with
two gates failing on 6.96, with the checker byte-identical. 6.97 is expected to fix it.

The archives themselves are unchanged and stay in this directory as history. When a lane needs the
current file, take 6.94 unless 6.97 or later has landed here.

## Two hashes, both correct

Every kit is published with two different hashes, and they are not interchangeable:

- the **archive** hash: `sha256` of the `.zip` file as published here;
- the **identity**: `sha256` declared in the kit's own `VERSION`, computed by `kit_identity.py`
  over the shipped files. It is what the kit's tools report about themselves.

Check the zip against the first and an unpacked kit against the second.
