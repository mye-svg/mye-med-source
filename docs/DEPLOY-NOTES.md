# Deploy notes: three shapes of one mistake

Every incident on 13 Dec 2026 was the same sentence wearing different clothes:

> An operation broader than the thing it was meant to change.

Read this before writing a replace, a copy loop, or a deploy.

## 1. A name pattern is not a file's identity

Selecting files out of a downloads folder by `phys-ch1-p1-L<n>*.pdf` picked up
older attachments with the same lesson numbers. Fifteen of eighteen files were
wrong; only the md5 and page-count check caught them before the copy.

**Rule:** select an attachment by the blob hash in its filename, or by the exact
path in the message. A lesson number in a name is not unique across a day.

## 2. A reported hash that disagrees is a stop, not a detail

Five rebuilt lessons arrived with hashes that did not match the files in hand.
The mismatch was explained away as a compression reflow and the batch shipped.

**Rule:** if a lane's reported hash does not match the file, the batch stops and
the question goes back to the lane. A rationalised mismatch is how wrong content
reaches a student.

## 3. `str.replace` on a row field is a bulk edit

Repointing one broken row was done as a string replace of
`Lessons/L8_EN.pdf`. That name is generic and appears **958 times** in
`packs/content-index.json` — every part with a lesson 8 named that way — so the
replace rewrote 958 unrelated rows. It was caught before the deploy and restored
from backup plus the live copy.

**Rule:** row edits load the JSON, address the row structurally
(`subjects.<subj>.chapters.<c>.parts.<p>.files`), replace that element, and write
back. Never `str.replace` on a field that is not unique. After any row edit,
print the count of the old value before and after and confirm only the intended
number changed.

## The checks that exist because of these

- `check_paid_off_free_path.py` — a paid part must not be downloadable from the free path.
- `check_img_assets.py` — every `img` a practical card advertises must return 200 before a deploy ships.
- `check_dl_gate.py`, `check_new_parts.py`, `check_part_merged.py` — pack and lesson gates inside `pages_deploy.sh`.
- `row-resolution.csv` (17,268 of 17,268 rows resolve inside their own pack, 13 Dec 2026) — the baseline to re-run against.

Deploy only through `tools/deploy/pages_deploy.sh`. It `cd`s into the tree,
refuses a tree without `functions/`, and fails if no functions bundle was
uploaded — the three things that turn a successful-looking deploy into a site
with no proxied routes.
