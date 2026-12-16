# Lesson source trees

One directory per lesson: `trees/<subject>/ch<C>/p<P>/L<n>/`, subject keys taken from
`content-index.json` so a part has the same name here and on the site.

## What is committed

* `lesson.json` - the lesson itself, including its whole body.
* `sources.json` - the provenance record: URL, title and licence per source. In one tree in six
  as of 16 Dec 2026; most trees predate the file.
* `references.md` - the reference list as written.
* `diagram.py` - the code that DRAWS the plates. Plates are drawn, not cropped from a book, so this
  file carries none of the corpus exposure and is worth more than the PNG it produces.
* `plates-spec.md` - the plan for which plate goes in which section.

## What is not committed, and why

* `corpus/` - third-party book text. The licence rule for this library is that sources are cited,
  not reused; a private repo is a smaller audience for the same material, not a licence.
* `build/` - regenerable from the files above plus a kit.
* `figs/` - an output of `diagram.py`. Regenerate it, do not store it.

## Restoring a lesson

    MYE_KIT=/path/to/kit python3 diagram.py     # writes figs/, creating the directory
    python3 /path/to/kit/build_lesson.py lesson.json --out build/

`diagram.py` originally hardcoded the kit it was written with as an absolute path inside one
container (`/downloads/work/kit-5.68` and similar). It now takes `MYE_KIT` first and falls back to
the recorded path, so a plate can be drawn on any box that has a kit. The lesson trees in the lanes
still carry the original line; they should adopt the resolver when they next change the file.

## Proved, not assumed

On 16 Dec 2026 a tree was restored with `git archive` alone into an empty directory, its plates
regenerated with kit 6.379, and the lesson built: 34 pages, sha256 7f479f9a..., byte-identical to the
same lesson built in the container it came from. Before `diagram.py` was committed the same restore
refused to build - "figure not found: figs/curve.png" - and wrote no PDF.
