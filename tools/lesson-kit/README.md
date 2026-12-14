# Lesson kit: which version to build with

**Build of record: 6.97.** Any lesson pack built from now on is built on 6.97.

**Do not build or publish a lesson pack on 6.95 or 6.96.** 6.96 carried a regression reported on
14 Dec 2026: a section heading could strand at the foot of a page with its items overleaf, and a box
was drawn at a negative y. The same lesson.json that was 54 pages green on 6.94 was 61 pages with
two gates failing on 6.96, with the checker byte-identical. The cause was the renderer honouring
`page-break-inside: avoid` on table cells and ignoring it on block elements, so the container 6.95
introduced never protected a heading. 6.97 reverts that container and keeps every non-render fix.

6.94 is the last kit before that change and stays in this directory as history, as do 6.95 and 6.96.
Their archives are unchanged.

## Two hashes, both correct

Every kit is published with two different hashes, and they are not interchangeable:

- the **archive** hash: `sha256` of the `.zip` file as published here;
- the **identity**: `sha256` declared in the kit's own `VERSION`, computed by `kit_identity.py`
  over the shipped files. It is what the kit's tools report about themselves.

Check the zip against the first and an unpacked kit against the second. 6.97: archive
`3c9d4f810df9ca0b49a9b17c0b571e8ab8a391d7a503cab05101c879df059337`, identity
`4312ce2e8c7625e0c9c520d3e1515b082f9e3c7122dcc8b82e9ab76b98df94a4`.
