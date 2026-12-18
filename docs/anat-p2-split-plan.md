# The anat ch1 p2 split: what has to change, and why it is not a file move

18 Dec 2026. anat ch1 p2's gated lesson documents total about 46 MB, so a pack rebuilt from them
is 53.4 MiB and Cloudflare Pages refuses any single file over 25 MiB. The part therefore has to
become more than one download. This note lists every place that assumes one zip per part, because
a split that misses one of them breaks a route a student uses.

## What serves a part today

1. **`js/app.js`** builds the download URL itself, in two places, as
   `/packs/<subject>-ch<N>-p<M>.zip`. There is no map and no lookup: the name is computed.
   - the preview fallback (`_packUrl`), when the in-app viewer cannot render a file;
   - the missing-file fallback (`__pfMissing`), when the part route says the file is absent.
2. **`functions/pf/[[path]].js`** (line ~348) builds one `zipUrl` per part and serves an entry
   path out of that zip, from `ASSETS` for free parts and from `AUDIT_KV` for paid ones. A member
   that moved to a second zip would 404 there, so the function has to try the primary and then the
   continuation pack.
3. **`content-index.json` `partpdfs`** holds one entry per part-language with a `file` field naming
   the merged document inside the pack. The merged document has to stay in the primary pack, or
   every part-language entry has to learn about a second file.
4. **The deploy gates** (`check_new_parts.py`, `check_part_merged.py`, `check_index_parity.py`)
   walk packs by name pattern `<subject>-ch<N>-p<M>.zip`. A continuation pack named
   `anat-ch1-p2b.zip` matches none of those patterns, so the gates would silently ignore it:
   no merged-document check, no parity check, no dead-row check on the largest half of the part.

## Smallest correct shape

- Keep `anat-ch1-p2.zip` as the primary: it carries `merged_EN.pdf`, `lessons.json`, the bank and
  the first N lessons, and stays under 25 MiB.
- Add `anat-ch1-p2b.zip` as a continuation pack carrying only the remaining `Lessons/*` members.
- Add `data/pack-splits.json`: `{ "anat/1/2": ["anat-ch1-p2.zip", "anat-ch1-p2b.zip"] }`.
- `js/app.js`: read that map once and, when a part has more than one file, render one download
  link per file instead of a single computed URL. The map must be fetched, not bundled, so a
  split can be added without an APK release.
- `functions/pf/[[path]].js`: try the primary zip, then each continuation pack from the same map,
  before answering 404.
- Gates: teach the pack-name pattern about continuation packs, so a `-p2b` pack is checked by the
  same merged and parity rules as a `-p2` pack.

## Test that has to pass before it ships

From the app, not from curl: open a lesson in anat ch1 p2 that lives in the continuation pack,
confirm the reader shows the gated document, then use the part download and confirm both files
download and each contains what its name says. The point of the split is that a student on mobile
data can pull a smaller file; a split nobody can download is worse than the oversized pack.

## Until then

anat ch1 p2 keeps serving what it serves now. The gated members are staged in the tree and the
original pack is backed up at /tmp/pack-member-backup/, so the rebuild is one command away once
the routes can carry two files.
