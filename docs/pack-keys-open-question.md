# Orphan pack keys: the question, and why the obvious test is wrong

Asked on 14 Dec after the pgchest 2/3 case: is any lesson-pack key occupied by a pack that no
catalogue row points at? If one came from an older generator run, others may exist, and each one is a
key a future pack cannot use.

## What was tried, and why neither attempt counts

1. **Per pack, by matching the pack's key to the index subject of the same name.** Flagged 535 of
   2,136 packs. The number is wrong because the pack prefix is not the index subject key: `fam`, `fami`,
   `peds`, `heme`, `metab`, `neuro`, `ent` and about seventy others are short prefixes, while the index
   uses `pgfamilymedicine`, `pgclinicalpathology` and so on. A test that flags a quarter of the tree is
   describing itself, not the tree.

2. **Per pack, deriving the prefix-to-subject map from the data**, by asking which subject's rows name a
   member of each pack. Produced nonsense - `pganes` to `bio`, `pgchest` to `bio`, `imed` to `nsurg` -
   because a great many packs share the same member names (`Lessons/L01_EN.pdf` appears in hundreds), so
   the match is ambiguous by construction.

Useful figure from the first pass: **1,601 of 2,136 packs have at least one row pointing inside them**,
which is the population any mapping has to agree with.

## What it needs

- An explicit prefix-to-subject table, built once from the 94 subjects, checked against the 1,601 packs
  that do resolve. Every prefix that table gets wrong will show up as a pack that resolves but maps to
  nothing.
- The question asked **per part, not per pack**: a pack whose rows are all pathless is not an orphan in
  the harmful sense - it is a pack whose catalogue rows are empty, which is what pgchest 2/3 is. The
  harmful case is a pack whose part has rows pointing at *other* members, or a part that does not exist
  in the catalogue at all.
- Report the harmful set by name, with the member count and whether any route serves the pack.

Not a five-minute job, and not one to start at the end of a deploy night.
