# A part document has two homes, and the loose one wins

16 Dec 2026. Written after a code reading was overturned by a measurement, twice in one hour.

## The rule, stated once

The English door of a part, `/pf/<subj>/ch<C>/p<P>/en`, resolves the part document in this
order (`functions/pf/[[path]].js`):

1. `merged_EN.pdf` **inside the pack zip** (the paid pack under `/paid-packs/` for a paid part,
   the free pack under `/packs/` otherwise).
2. `merged_EN.pdf` in the **loose part folder**, `/packs/<subj>/ch<C>/p<P>/merged_EN.pdf`
   (`/paid-packs/<subj>/ch<C>/p<P>/` for a paid part). This is `staticTry`, line 186.
3. Nothing. Then the route answers 503 `pack unavailable`. There is no contents page for
   English today; the Arabic branch has one, English does not.

So **the loose folder wins over the pack** whenever both carry a document, and a pack without
`merged_EN.pdf` is not a broken part as long as the loose folder has one.

## Why this matters more than it looks

Two sources for one fact is how a tree starts disagreeing with itself, and the disagreement is
invisible: a part can serve yesterday's document from the loose folder while its pack carries
today's. Nothing in the tree checks that the two agree.

Therefore: **a rebuild that writes a pack must either clear the loose copy or write both from
the same source.** A merge stage that rewrites the pack and leaves the loose folder alone
publishes the old document, and the fetch will look correct because it is a 200.

Measured 16 Dec, which is what corrected the reading: `/pf/anat/ch1/p1/en` 200 at 11,652,588
bytes, `/pf/anat/ch1/p2/en` 200 at 11,528,450, `/pf/community/ch3/p3/en` 200 at 15,260,354,
`/pf/surg/ch1/p1/en` 200 at 14,596,806, all with packs that carry no `merged_EN.pdf`, all served
from their loose folders. Nine packs in the tree are in that state (eight free, one paid).

## The standing rule for a paid part's lessons

Settled by the owner's lane on 16 Dec, with msk ch1 p2 as the worked case:

- The part document merges only while the result fits the 25 MiB Pages cap, counting both homes.
- When it does not fit, the part is served as **per-lesson `/dl/` files** and the part route must
  still open and list them. A student who pays must never land on a part page that 404s, serves a
  truncated document, or lists lessons of which some do not open.
- A paid part's `/dl/` bytes are not static assets: they are read after the session check, from
  KV `paid:file:<name>` first and then from `/paid-packs/dl/<name>` (`functions/dl/[[path]].js`,
  around line 227). Either way an anonymous caller gets 401 before any bytes are read.
- `msk-ch1-p2` is the case where no merged document can exist in either home: the pack is
  18,184,084 bytes with the document inside it and grows past the cap when the document is
  regenerated, and there is no loose paid folder for that part. So the contents page is the only
  way that part gets a working part route, which is why it is being built before that part is
  republished.

## The gap this does not fix

`merge_lessons.py` rewrites the part total and the loose copy but never a per-lesson row, so
every per-lesson `pages`/`bytes`/`words_en` in an index is set by hand. That is folded into the
readiness change rather than fixed on its own.

## Standing item: the paid path has never been fetched with a session

16 Dec 2026. Recorded in these words on purpose.

The paid path has never been fetched with a session, for msk ch1 p2 or for any other part. Every
proof of a paid surface in this repo is an anonymous 401 plus a harness, never a real fetch of a
paid byte. A session here is not a code: `/pay/me` takes an Authorization bearer token, hands it
to the auth worker at `/api/auth/me`, and looks entitlement up per email (`ent:<email>`). So a
valid session means a signed-in app user, and there is none available to the build lanes.

When the payment gateway goes live, the first real purchase is the proof, and it must be looked
at rather than assumed. Until then, a "paid part is live" claim means the gate refuses strangers
and the code path is exercised in a harness - nothing more.

## A known benign class: a stub part whose merge is a contents page

The merged-size gate prints "untouched debt: N part(s)". On 16 Dec 2026 N was 13, and eleven of
those were the class this gate's own docstring already names: a part of ten one-page stubs whose
merged document is the 8-to-12-page contents page, so the merge is smaller than the sum of its
members. Nothing is hidden and nothing is lost - there is nothing behind the contents page until
the lessons are built. anes ch1 p1 / ch1 p3 / ch2 p2 / ch3 p3, nucmed ch1 p1 / ch1 p2, plastics
ch1 p1 / ch4 p3 / ch5 p1 / ch5 p3 / ch6 p1 were the eleven.

The other two were a gate blind spot, now closed: community-ch3-p3 and surg-ch1-p1 keep their
merged document in the loose part folder, which /pf/ serves first and which this gate was not
looking in. It reported a missing document that exists one directory away - the same precedence
fault as the two-homes problem, from the gate's side.

The rule for reading a count: a gate that prints a number should print what the number is made
of, or the first person to read it treats it as a fault. This one now breaks its debt into stub
merges, missing documents and genuinely short merges, and names up to eight of each.
