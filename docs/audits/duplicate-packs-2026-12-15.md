# Duplicate pack zips, 15 Dec 2026

Measured over the deploy tree /tmp/msk22 (packs/ and paid-packs/): 2,139 pack zips,
grouped by part key, comparing the sha256 of each zip's `merged_EN.pdf` member.

    117 parts carry more than one zip
    110 of those carry two zips whose merged document is byte-identical  (true duplicates)
      7 of those carry zips whose merged documents differ                (staging or older copies)
    119 redundant hashed zips, 97.3 MiB on disk

The pattern: a build writes `<subj>-ch<C>-p<P>-<hash>.zip` beside the published
`<subj>-ch<C>-p<P>.zip`, and the published one is never removed. The deploy ships both.

The seven that disagree, which are the only ones where "duplicate" is the wrong word:

    anat ch1 p1          canonical zip has no merged_EN.pdf; -cf34ef49 also none (legacy name only)
    anat ch1 p2          canonical none; -9c59ba93 merged 1,027,556; -abb8649e none
    anat ch1 p3          canonical merged 4,917,340; -b462d39f 377,430; -a340acfa none
    anat ch2 p1          canonical merged 2,245,560; -c7940c37 1,315,716
    pgaudiovest ch3 p5   canonical 1,068,551; -6decfc02 88,517; -80ade5ed 67,245
    pgaudiovest ch4 p2   canonical 564,264; -791d1fd1 67,891
    msk ch2 p2           canonical 8,041,965; -2c40064b none

The canonical zip is the one /pf serves (measured today: served bytes equal the canonical
member, and the loose directory copy is only used when the canonical zip has no
merged_EN.pdf). So the hashed copies are not what a student reads; they are weight in the
deploy and a trap for any tool that picks a zip by pattern, which is exactly how
check_served measured part 1 against part 13.

Machine-readable list: docs/audits/duplicate-packs-2026-12-15.json
