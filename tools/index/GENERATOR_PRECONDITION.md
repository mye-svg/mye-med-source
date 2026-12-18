# content-index.json: who may write it, and what is still outstanding

18 Dec 2026.

The index is going to be GENERATED at publish time from the `packs/index` shards, because the
shards are the source of truth and the index is a claim about them. Until then this is the state:

- `tools/index/guard.py` refuses any direct write to `content-index.json` unless
  `MYE_INDEX_WRITE=1` is in the environment.
- **One allowance is outstanding.** `tools/deploy/publish.sh` exports the flag around its merge
  stage, because `merge_lessons.py` still maintains the index and no generator exists yet.
- **That allowance expires when the generator lands.** Whoever lands the generator deletes that
  export in the same change and reports it. A writer plus a generator with a flag in front of it
  is the same fault as a writer plus a generator, only harder to see.
- The four tools that used to write the index directly now refuse without the flag:
  `merge_lessons.py`, `place_window_content.py`, `hist_add3.py`, `derive_index_members.py`.
  `derive_index_members.py --write` is stopped rather than converted, because it duplicates what
  the generator will do.
- Report-only and therefore untouched: `check_index_parity.py`, `reader_coverage.py`,
  `classify_lessons.py`.

Also outstanding from the same work: the app's fallback load of the index ends in an empty catch,
so a student whose index fails is told nothing. That message is the other half of the fix and it is
not done yet.
