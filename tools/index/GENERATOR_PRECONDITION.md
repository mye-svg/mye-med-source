# content-index.json: who may write it, and what is still outstanding

18 Dec 2026, updated 19 Dec 2026.

The index is GENERATED at publish time from the `packs/index` shards, because the shards are the
source of truth and the index is a claim about them. As of 19 Dec that is what happens:

- `tools/index/gen_content_index.py` runs in `publish.sh`'s merge stage on every publish, after
  `sync_rows.py` has set pages, bytes and words in the shards and before the gates fingerprint the
  tree. It rebuilds the subjects and lesson rows from the shards and carries `partpdfs` forward.
  It refuses to write without `MYE_INDEX_WRITE=1` (tools/index/guard.py).
- The allowance that used to sit around the whole merge stage is gone. What remains is one scoped
  allowance: `merge_lessons.py` writes `partpdfs` - the page count of a merged document, which no
  shard carries - so the merge-only call in `publish.sh` sets the flag inline on that call. That
  is the only place the flag is set, and it covers the writer whose output the generator keeps.
- The rows therefore move on every publish, not only for the parts a deploy detects as changed.
  Before this, a part whose rows had drifted kept its old numbers and shipped them: msk ch1 p1 on
  19 Dec reported "0 part(s) changed in this deploy" with rows claiming 20 pages against
  48-53-page files.

Still outstanding from the same work:
- The four tools that used to write the index directly now refuse without the flag:
  `merge_lessons.py`, `place_window_content.py`, `hist_add3.py`, `derive_index_members.py`.
  `derive_index_members.py --write` is stopped rather than converted, because it duplicates what
  the generator does.
- Report-only and therefore untouched: `check_index_parity.py`, `reader_coverage.py`,
  `classify_lessons.py`.

Also outstanding from the same work: the app's fallback load of the index ends in an empty catch,
so a student whose index fails is told nothing. That message is the other half of the fix and it is
not done yet.
