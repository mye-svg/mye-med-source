# The older generation of pgclinicalinfectiousdiseases ch5 p3's six lessons

Removed from the deploy tree on 16 Dec 2026, kept here. These six files sat at the pack ROOT
(`L13_EN.pdf` ... `L18_EN.pdf`) while the index rows pointed at `Lessons/L13_EN.pdf` ...
`Lessons/L18_EN.pdf`. They are not copies: every pair differs in page count and in text.

    root set  50 + 52 + 47 + 45 + 43 + 40 = 277 pages
    Lessons/  48 + 52 + 49 + 48 + 47 + 47 = 291 pages

277 is exactly the page count of the `merged_EN.pdf` the pack was serving before the fix - which
is the clearest evidence available that the root set is the generation the old merge was built
from, and that it is stale.

Why this is the two-homes problem with a worse consequence: the unreferenced copy was the one the
old merge had been built from, so the stale document and the stale source agreed with each other
and only the index disagreed. Nothing in the tree compared the merge against the members the rows
actually name, so the disagreement was invisible.

Restoring any of these means putting it back under `Lessons/` with its row updated, not at the
pack root - a member no row names is a member nothing checks.
