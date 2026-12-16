# Lesson ledger

Append-only, timestamped record of lessons written and lessons gone green. Started 16 Dec 2026.

Why it exists: the tree's counters give state, not rate. data/content-standard.json measures every
part and lessons.json inventories what is published, but neither carries a per-lesson timestamp, so
"how many lessons were written in the last 24 hours and how many finished green" could not be
answered from them.

Rules:

* One JSON line per event, appended with tools/ledger.py.
* The timestamp is when the event is recorded. Nothing is backfilled from file mtimes - a ledger
  reconstructed from file times is a file count wearing a ledger's name.
* Nothing is rewritten or deleted. A correction is a new line with --corrects <line>.
* tools/ledger.py report --hours 24 gives the window. Before this file existed, the honest answer
  is "no rate available", not zero.
