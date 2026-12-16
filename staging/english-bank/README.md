# All-English question bank - staged, not deployed

Mohammed's decision, 16 Dec: every question displays in English everywhere. The Arabic in 109,523
questions is HIDDEN at render time, not deleted. Nothing in the data changes.

20 edits to js/app.js (live sha256 a4dfdfd3fa525f30467fb357ae7485762567c6cf96bd9da1d027dcbbb0df2f49,
1,248,910 bytes). Staged sha256 560126dc54cc1edb3522f88716c239b223a12460186bd18f1fe2877fe6233acf,
1,248,662 bytes. node --check passes.

| site | edits | change |
| --- | --- | --- |
| qbText / qbOpts / qbExp | 3 | stop choosing qa / oa / ea when the UI language is Arabic |
| lesson quiz question text | 5 | ar?x.qa:x.q -> x.q |
| lesson quiz options | 5 | ar?x.oa:x.o -> x.o |
| lesson quiz explanation | 5 | ar?x.ea:x.e -> x.e |
| site bank card question text | 1 | (ar?(x.q_ar||x.q_en):(x.q_en||x.q_ar)) -> (x.q_en||x.q_ar) |
| pbNormItem | 1 | stops carrying q_ar forward (qr=null) |

The numbering label is kept: ${ar?"س":"Q"} still renders the Arabic letter, because a student in an
Arabic-speaking cohort reading an English question is not helped by losing the label too.

## Data untouched

All 78 packs/qbank/*.json re-hashed after staging are byte-for-byte identical to the baseline taken
before it. Field census unchanged: 143,363 questions, 109,523 with a non-empty qa, 106,742 with a
non-empty ea, 33,840 with neither.

## Stage and revert

  python3 staging/english-bank/stage_english_bank.py --check   # counts each site, writes nothing
  python3 staging/english-bank/stage_english_bank.py --write   # writes /tmp/mye/staged/app.js

The script refuses to write if any site's count does not match, so a changed app.js cannot be
half-edited. Revert is copying the live js/app.js back; the staged file lives outside the deploy tree.

## Not done

Not deployed, and not yet previewed as a rendered page - the preview shown is the renderer's
selection on a real item, not a screenshot of the app.
