# content/ - durable home for lesson source trees

A lane's container dies and its /tmp with it. This directory is the place a finished
artefact is committed so a replacement lane can clone and find it, instead of rebuilding
from the delivered PDF.

## Layout

    content/<subject>/ch<C>/p<P>/lesson-<NN>/
        lesson.json      the lesson definition the builder reads
        sources.json     one entry per claim: quote, url, licence, accessed date
        corpus/          the retrieved text each source was read from
        build/           the built PDF(s), named as the pack names them

    content/<subject>/ch<C>/p<P>/pack.manifest.json
        builder name and version, the gate verdict and its fingerprint,
        sha256 of each built PDF, and the sha256 of the pack zip it was published as

    content/<subject>/ch<C>/p<P>/PART.md
        one paragraph: what this part covers, what changed in the last build,
        and which pack zip in the deploy tree it corresponds to

## Rules

1. A part is committed only when its build is finished, so the tree never holds a
   half-built lesson that a lane could mistake for the current one.
2. sources.json is required. A lesson with no sources.json is committed only if PART.md
   says in one line why (legacy part, no source record exists), so "no sources" is a
   recorded fact rather than an absence.
3. The manifest's pack sha256 is what ties this tree to the shipped pack. If they differ,
   the pack is newer than the tree and the tree is stale - say so in PART.md.
4. Subject keys are the catalogue's: the same string the deploy tree uses, leading "pg"
   included. No aliasing in paths.
5. Nothing here is served. This is build input, not a deploy tree.
