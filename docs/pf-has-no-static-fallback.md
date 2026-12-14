# /pf/ has no static fallback, so no redirect can stand in for it

14 Dec 2026, during the Functions outage (Workers Free ceiling, error 1027, fail open).

A writing lane reported that `Lessons/L0x_..._EN.pdf` inside a part pack returned 404 on the
live site while the same files through `/dl/` answered fine, and the natural guess was that the
pack's member names had drifted.

Two separate things were true, and only one of them was the drift.

## What /pf/ actually is

`functions/pf/[[path]].js` serves one file out of a pack zip on demand:

    /pf/<subject>/ch<C>/p<P>/<entry path inside the zip>   -> that exact member
    /pf/<subject>/ch<C>/p<P>/en | ar                       -> the part's main document, by name

It reads the zip's central directory itself. There is no directory of extracted members behind
it and no static file at those URLs.

## Why the stopgap redirect could never work

`/pf/*  ->  /packs/:splat 200` was added as a stopgap while the Functions were down. It cannot
help: `:splat` maps to a path under `/packs/`, and a zip's members were never files under
`/packs/`. `/packs/anat/ch1/p1/Lessons/anat-ch1-p1-L1.pdf` does not exist as a file, so the
redirect resolves to a 404 like every other path under `/pf/`.

Measured at the time: `/pf/anat/ch1/p1/Lessons/anat-ch1-p1-L1.pdf`, the old-style
`Lessons/Anatomy_Ch1_Part1_L01_EN.pdf`, and `/pf/anat/ch1/p1/en` all 404, while
`/packs/anat/ch1/p1/merged_EN.pdf` (a loose file beside the zip) answered 200. When the
Functions stop, nothing is behind `/pf/` at all.

## The lesson

A proxy that reads inside an archive has no static equivalent. Any fallback for it has to be a
different route to the content - the loose `merged_EN.pdf` beside the zip, or the per-lesson
`/dl/<lesson id>.pdf` files that `lessons.json` already publishes for every one of its rows -
never a rewrite of the proxy's own URLs.

## The drift, separately

Inside `anat-ch1-p1.zip`, `-p2.zip` and `-p3.zip` the English members were renamed during the
rebuild to `anat-ch1-pN-Lk.pdf` (49 members across the three parts), while the other 21 anat
parts kept `Anatomy_ChN_PartM_Lkk_EN.pdf` (224 members). A caller that assumes either convention
gets a 404 from a healthy zip. `tools/index/check_pack_members.py` checks every member path the
index records against the zip it names, and carries a baseline of the misses that already
existed so a new rename fails while the old debt does not.
