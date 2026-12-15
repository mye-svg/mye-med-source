# Rebuilding the bot's lesson text (data/bot-content.json)

Written 15 Dec 2026, after a measurement found 387 of 393 tied units serving an older
edition of their lesson than the pack the student reads.

## What the file is

One unit per part, with `chunks` holding the part's lesson text as a single string, a
`words` keyword list, and `qs` quiz items. The bot reads it; the site's HTML and JS do
not fetch it, so it is not on a student's first-load path.

## The rule (there was no generator in the repo; this is now the rule)

For each part, for each lesson member in `lessons.json` order:

1. Take the lesson PDF's pages **after the cover**. The cover is the contents table, and
   flattened into one line it interleaves section numbers with headings.
2. Drop the furniture, per line: the letter-spaced `M Y E _ N` mark, the letter-spaced
   running header, the footer line ending `ch<N> p<N> L<N>`, and the `n / N` page number.
   A line where more than half the tokens are single characters is a letter-spaced mark
   and is dropped whole.
3. Strip any leading letter-spaced run, any `PART n · LESSON n` fragment and the
   `n parts · self-test ...` line.
4. Collapse all whitespace to single spaces.
5. Emit `Lesson <n>: <title_en> <text>` and join the lessons of the part with a space.

`words` is recomputed from the new chunk: lowercased `[a-z0-9]+` tokens, length > 1,
minus a stopword list, sorted and de-duplicated.

`qs` is **not** regenerated. Quiz items are authored content; rebuilding the text must
not silently rewrite them.

## What it does not do

It only touches units whose text starts with a lesson title that matches a part in
`content-index.json` and whose pack exists at `packs/<subj>-ch<ch>-p<part>.zip`. Anything
else is listed and left alone, because a unit describing a lesson that no longer exists
needs a decision (rebuild, re-point or retire), not a guess.

    python3 /tmp/b46/rebuild_bot.py     # the script used for the 15 Dec rebuild
