# HAZARDS

Not a specification. Each entry is something that actually cost time or nearly shipped a
wrong thing, in the last two days. If it has not bitten anyone, it does not go in here - a
description of six surfaces would drift and become a confident wrong answer, while this
list stays true by staying small.

## 1. There is exactly one deployable tree, and it is /tmp/msk22

A checkout of the repo carried no `functions/` until 19 Dec 2026, so deploying from one
removed every Pages Function. (A backup copy now lives in the repo - commit 46b7ae3 - but
a checkout is still not a deployable tree, and the deploy path still ships the tree.) `/exe`, `/apk`, `/dl`, `/pf` all answer 404 while the deploy reports success.
This nearly happened on 13 Dec. `tools/deploy/pages_deploy.sh` now refuses to run unless
`functions/dl` and `_middleware.js` are present, and it cd's into the tree so wrangler
resolves `functions/` from there.

## 2. There are two CSS sources, so "the stylesheet says X" is not a claim

`/css/stylec2.css?v=76` is 66,456 bytes. `index.html` carries 124,111 characters of CSS in
36 inline `<style>` blocks, and an inline block beats a linked sheet at equal specificity.
Any statement about styling has to name which source it read.

Two consequences seen on 16 Dec: the shell ships
`body :not(input):not(textarea):not([contenteditable]){user-select:none}` (specificity
0,1,3) in an inline block, which beats a component rule of 0,1,0 - that is why the reader's
text was not selectable even after the component stylesheet set `user-select:text`; and
`--accent` resolves to #3F6B00 (dark olive), not the teal `index.html` declares five times.

## 3. The files that decide what a student can open

- `packs/index/<subject>.json` - the lesson rows: what exists, its file, its page count,
  and the part's bank. The catalogue and the reader both read this.
- `notes/books.json` - the notes library's cards: title, page count, and the file each
  chapter points at. A card states a number the file must support; ch1 said 185 pages for a
  100-page file.
- `data/dl-map.json` - authorises a `/dl/` name for a subject. A file in `dl/` that the map
  does not name answers 404 while the deploy looks healthy. It is generated from the index
  rows by `tools/deploy/gen_dl_map.py`, which refuses when a file in `dl/` has no entry.

## 4. A generator that writes into the tree cannot sit after the gates

`gen_dl_map.py` rewrote `data/dl-map.json` from inside the gates stage, after the checks.
The seal then fingerprinted a tree the gates never judged, and the deploy refused with
"content changed since the gate ran" - correctly. A gate that writes to the thing it judges
cannot judge it. It now runs first, as an input, and gates take ~84s instead of overrunning.

## 5. A superseded file name is not fixed by a redirect if the map still authorises it

`data/dl-map.json` authorises names, and the bytes come from `dl/<name>`. So an old name
cannot be "pointed at the current file" inside the map, and it cannot be dropped from the
map while the old file still sits in `dl/` (the gate would refuse). The fix is a route
redirect in `functions/dl`, resolving the current name from `notes/books.json` at request
time so the redirect follows the chapter instead of becoming the next stale name. Do not
delete the old file: the mapping changes, the file stays.

## 6. A placeholder part title is not a title, and a lane will invent one if it is handed as if it were

Measured from `packs/index/*.json` on 16 Dec 2026: **339 parts carry a placeholder part title**
across 27 subjects - `Book · Part N` (170), `Part N (Lessons)` (154), a bare `Part N` (15).
**187 of them hold exactly one lesson**, so a single stub stands in for a whole book part.
A lane handed one of these and no structure will invent a subject: two biosafety lessons were
written for a part that is laboratory management end to end.

The rule: **any lane handed a part whose title is a placeholder reads the source book's
structure first and writes from that. It does not invent a title, and it does not rename the
part.** The titles stay as they are until Mohammed decides otherwise.

## 7. Two catalogue sources disagree on the same question, and both are the app's

Same test, same day, two files: `packs/index/*.json` gives **339** parts with a placeholder
title across 27 subjects; `content-index.json` gives **182** across 22, and only ever the
`Book · Part N` family. That is 157 parts where the two files the app reads disagree about
what the library contains. It is the second such drift found on 16 Dec (the bank counts were
the first), and it means any census is a census of one file. Do not reconcile it inside a
feature lane: it belongs to the catalogue-truth work, and until it is settled, say which file
a number came from in the same sentence as the number.

## 8. A gate that names a file nobody wrote checks nothing, and a trailer is not a reading

`tools/deploy/check_docs_gate.py` was written on 14 Dec to make a lane read the documents before
writing code. It pointed at `docs/ARCHITECTURE.md` and `docs/DESIGN-SYSTEM.md`. **Neither file was
ever written.** The only way past it was the line `Docs-Reviewed: ARCHITECTURE DESIGN-SYSTEM` in
the commit message, and 18 commits carry it - three of them titled `scratch: app source,
reviewed`. So the gate passed on a typed sentence for two days while the two documents that do
exist, this file and `docs/design-system-diff.md`, sat beside it unread.

The rule: **a gate whose input does not exist is not a gate.** When a check names a file, an
account, a route or a counter, open it and confirm it is there before trusting a green. The gate
now names the two real documents and accepts only a real change to one of them in the same
commit.

## 9. A checker without a User-Agent gets 403, and a wall of 403s reads as an outage

Fetching a chapter PDF from `mye-med.pages.dev` with a plain scripted client (Python `urllib`,
default UA) returns **403 Forbidden** for every file. The same URLs return 200 through `curl`
or a browser. The failure is indistinguishable, in a report, from the site being down - and it
arrived in the middle of a night spent diagnosing an actual outage, which is the worst possible
time for a false one.

The rule: **any script that fetches from the live site sets a User-Agent**, and any check whose
result is "everything failed" states the status code and the client it used before the
conclusion. A checker that cannot say how it asked cannot say what it found.

## 10. The alias serves the previous deployment for a few seconds, so a 404 there is not a missing file

After `wrangler pages deploy` reports complete, `mye-med.pages.dev` can keep serving the
previous deployment for several seconds while the new one is already live at its own
`<hash>.mye-med.pages.dev` host. On 16 Dec this produced a 404 on a document that had just been
deployed and verified in the tree, and the 404 was one command away from being reported as a
failed upload.

The rule: **read the deployment host first, then the alias.** A 404 on the alias inside the first
minute after a deploy is evidence about propagation, not about the file. The same asymmetry runs
the other way too - the alias can serve a mix of old and new bytes while it settles, which is why
every read-back in this project carries a `?cb=` query string and is repeated on both hosts.

## 11. There are two copies of every merged document, and only one of them is the document

Every part has its PDF inside the pack zip (`merged_EN.pdf`) and a copy under `/rd/<subj>/<ch>/p<M>.pdf`
that the reader fetches. **The pack member is the document. `/rd` is a delivery copy and must be
byte-identical to it.** If the two ever differ, the `/rd` file is wrong by definition - not "a
different build" - because the student's download and the reader would then be two different
documents under one name.

This was created on 16 Dec by compressing the copy instead of the source: `phys-ch1-p2.zip` still
carries 45,583,424 B (sha `96f9c2b1…`) while `rd/phys/ch1/p2.pdf` serves 8,704,545 B (sha
`0c420076…`). The rule for any future pass: compress the source member, write the output to a temp
file, hash it, then replace the member and copy the same bytes to `/rd` in the same step, and hash
both afterwards - refusing if they disagree.

## 12. Nothing in this tree validates the bytes of a pack zip

`notes/books.json` carries a sha256 per document card; `packs/index/<subject>.json` carries file
names and sizes and **no hash at all**; `packs/*.zip` has no recorded hash anywhere. So a pack that
uploads half-written, or is replaced by a different build, is undetectable today by anything in the
repo. That matters beyond compression: it is a silent-corruption hole in the pack pipeline.

Consequence for any change that rewrites a zip member: adding the missing hash is a **new field**,
never a change to an existing one. A client that validates size or file count today must keep seeing
exactly those values; a new field cannot break an old client, a changed existing field can. And what
the Android updater actually validates has to be read out of the APK before the field is added -
"it probably checks the hash" is not a fact.

## 13. Reading the shape of a result instead of the thing it measured

Two failures in one night, opposite directions, one mistake.

A check that had resolved nothing printed a passing line: "0 bad" was read as "0 checked",
so a gate that never looked was reported as a gate that passed. Hours later,
/packs/index/msk.json answering 302 to /dl/_blocked sat on a fault list as though it were a
404 - the paid gate working exactly as designed, carried as a defect because the list could
not tell "refused on purpose" from "missing".

Before a result is called good or bad, say what it measured. Zero checked is not zero found.
A 3xx on a paid path is the gate; a 404 is a hole. A count with no unit and no source is not
evidence. When the number cannot be tied to a thing, the honest line is "not established",
which is a place an answer is allowed to stay.

## 14. Key a lesson by its entry or its heading, never by its file name

These packs number their filenames globally and their lessons.json entries per part, so a
rebuild keyed on a filename writes lesson 8's content under lesson 1's title. Every gate
passes, because both exist, and only a student finds out.

197 parts looked like they had a numbering fault until 230 documents were opened and every
first-page heading matched its own entry. Zero were wrong: the packs were right and the
filename convention differed.

The sharper half of the same lesson: length is not evidence of provenance. A lane found 85
shelf PDFs longer than the members they would have replaced and nearly treated that as a
gated upgrade - a third-party lecture series that would have put someone else's copyrighted
lectures inside the product. Longer, denser or better-looking says nothing about whether it
is the same document or whether it may be served. Only the document's own identity answers
that.
