# Android release checklist

Everything here must be true **before** a new APK is built or published. Each line names the
file and the reason, so the next person does not have to rediscover it.

## 1. The bundled page still carries the old PDF-button order

**File:** `android-app/app/src/main/assets/www/index.html`

The Android app ships a self-contained copy of the site, including the inlined copy of
`js/app.js`. That copy still prefers `1_Explanation_EN.pdf` over `merged_EN.pdf` when it builds
the small **PDF** button on a part row:

```
__fs.find(f=>/1_Explanation_EN\.pdf$/i.test(f)) || __fs.find(f=>/merged_EN\.pdf$/i.test(f))
```

The site was fixed on 2026-12-13 (same line, order swapped, `js/app.js`). Until the bundled copy
gets the same swap, an Android student tapping **PDF** opens the old 81 KB condensed explanation
while the part page shows the new 440-page merged. **Fix the order in the bundled copy, or
regenerate the bundle with `tools/make_assets.py` after the site is fixed.**

## 2. The bundled SPARTM must be regenerated, not inherited

**File:** same `www/index.html` (the `SPARTM` literal).

Measured 2026-12-13 03:45 (Cairo):

| copy | rows | ar | en |
|---|---|---|---|
| live site `index.html` | **2750** | 744 | 2006 |
| bundled `www/index.html` | **2553** | 729 | 1824 |

The bundle is **197 rows behind**, and it still carries all **120** Arabic rows that were removed
from the live list because their packs carry no Arabic file (`/pf/.../ar` answered `404 en-only`).
`tools/make_assets.py` rebuilds the bundle from the live site, so it must run before the build.
The workflow gate `tools/index/check_spartm.py --live-url` fails the build when the bundle and the
live site disagree, which is the intended behaviour: a stale bundle ships 404s to students.

## 3. Known separate debt (not a release blocker by itself)

- `/packs/<name>.zip` is served by Pages as a static file with no token, so the `/pf/` paywall does
  not protect the archive itself. Any student who knows a pack name can download it. This is a
  structure problem (the download has to move behind a worker), not a one-line fix.
- `1_Explanation_EN.pdf` is the only English document in **89** parts (they carry no `merged_EN`).
  Those are not stale duplicates; do not remove them.
- Five `ctsurg` parts (`2/11`, `2/12`, `2/13`, `3/11`, `3/12`) have a pack with lessons but no main
  PDF at all, so their `SPARTM` row answers `404 file not in pack`. The fix is to build a merged
  from the lessons already inside those packs.
