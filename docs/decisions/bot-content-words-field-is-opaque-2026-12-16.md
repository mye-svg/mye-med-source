# The `words` field in bot-content is not regenerable, and must be preserved verbatim

16 Dec 2026. Written because a split of `data/bot-content.json` passed every structural check and
had destroyed the bot's index, and because the obvious repair made it worse.

## What happened

A per-subject split of the bot content was staged to escape the 25 MiB per-file cap (the monolith
is 24.45 MiB). It passed the parity check anyone would write: 1,447 units in both, 1,447 distinct
keys, nothing missing either direction, and every question identical. 294 of the 1,447 units
differed in `chunks` and `words`.

Measured with the bot's own retrieval code (norm, toks, STOP, idf `log(1 + N/df)`, top-3), over
38,181 questions drawn from the units' own bank:

| corpus | self-hit@1 | self-hit@3 | mean rank |
|---|---|---|---|
| monolith | 0.426 | 0.573 | 37.8 |
| split as staged | 0.254 | 0.354 | 60.4 |
| split, words rebuilt by `toks(chunk)` | 0.095 | 0.173 | 78.5 |

On the 294 differing units alone it was worse: 0.583 to 0.030. A question asked in its own lesson
found that lesson 3 per cent of the time. The index had not degraded, it had stopped working.

## The finding, stated so it is not rediscovered

**Nobody knows how the monolith's `words` lists were produced, and no rule reproduces them.** It is
not "a different tokeniser": rebuilding each unit's words by running the bot's own `toks()` over
that unit's own chunk text scores worse than the split it was meant to repair. Over the first 400
units, only 2 have a word set contained in `toks(chunk)`, while 20 of the 36 units carrying any
words at all are contained in `toks(chunk + unit title + questions)`. That is not one rule applied
consistently, which is why no single regeneration reproduces the field.

485 of the 1,447 units carry no `words` at all, identically in both corpora. That is the shape the
field arrived in, not a gap someone forgot to fill.

The token counts say the same thing without running a query: the monolith indexes 425,396 word
tokens, the staged split 597,349. The split was not the monolith's index made bigger, it was a
different index over a different vocabulary. **Print those two numbers beside any future parity
table** - they would have caught this on their own.

## What follows

1. `words` is opaque and load-bearing. Any change to it is a change to retrieval and has to be
   measured from scratch with `tools/deploy/check_bot_retrieval.py`, never reasoned about.
2. A split of bot content carries the monolith's `chunks` and `words` verbatim, so the index is
   identical by construction. The point of the split is the per-file cap, not a better index.
3. `write_bot_content.py` will not accept a declared words difference without a retrieval
   comparison that is fresh (60 minutes by default) and not a regression. A missing or stale
   comparison refuses too: an override that passes because the check was never run is the same
   hole in a different place.
