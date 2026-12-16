# (b): what the worker actually has to change, measured before building it

16 Dec 2026. Written after reading `bot/worker.js` and `bot/build_content.py` rather than assuming
the shape of "the worker reads the per-subject file".

## What is true today

- The bot's corpus is **baked into the worker bundle**: `var DATA = JSON.parse(...)` carries the
  unit, question and chunk arrays inline, which is most of the ~24 MB `worker.js`.
- The answering path never fetches `data/bot-content.json`. The only two fetches of it are in the
  admin panel: the status view and the content push (`worker.js` lines 3735 and 3760).
- `bot/build_content.py` is **already** written to read the per-subject directory (`--src` defaults
  to `<tree>/data/bot-content`) and emits a compact keyword index, not the corpus. Run against the
  split on 16 Dec, in rehearsal: 1,447 units, 74 subjects, **650,144 bytes (0.62 MiB)**, ver
  `05c1523ad5b010e9`, 485 units carrying no keywords (the known 485), largest record 1.11 MiB.

So the split cannot change an answer today, and "the worker reads the per-subject file" was the
wrong model: nothing at request time reads the monolith.

## The index is keywords only

`build_content.py` emits `{v, gen, k: 60, subjects: {sid: ver}, units: [[unit, sid, [60 keywords]]], ver}`.
The answer text is not in it. A worker answering from it needs the matched subject's record for the
chunk text, which is the one file the student's question is about.

## What (b) therefore is

1. Worker fetches `index.json` (0.62 MiB) once per isolate, keyed by `ver`, and refreshes when the
   version changes - the same pattern the KV overlay already uses.
2. It scores the question against the index instead of the baked corpus.
3. For the top hit it fetches **that one subject file** (largest 1.11 MiB) to print the answer text,
   cached per subject and per `ver`.
4. The legacy baked corpus stays as the fallback while both exist, so a failed index fetch degrades
   to today's behaviour rather than to no answers.
5. The two admin fetches of `data/bot-content.json` move to the index or the manifest, because the
   monolith is not going to exist for ever.

## Proof before any deploy

- Same 38,181 questions against the index-based scorer and the baked one; self-hit@1, self-hit@3 and
  mean rank compared with `tools/deploy/check_bot_retrieval.py`.
- A live read of one subject's questions from outside.
- The bot answers on WhatsApp and Telegram are a live student channel: the deploy moment is the
  owner's decision, not this lane's, and the change ships only after the comparison above.
