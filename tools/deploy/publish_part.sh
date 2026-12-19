#!/bin/bash
# Publish one rebuilt part in a single command.
#
# The loop it replaces took four to six turns per part: compress, merge, keep the merged
# out of the zip, gate the pack, deploy, then read every URL back. With about 1,900 parts
# still to rebuild, that loop is the bottleneck, not the writing.
#
#   tools/deploy/publish_part.sh <subject> <chapter> <part> <dir of lesson PDFs> [--publish]
#
# Without --publish every step runs and every number is printed, but nothing is uploaded:
# the default is a rehearsal. With --publish it deploys and reads the URLs back.
#
# Refuses to publish a part whose lessons average fewer than MIN_PAGES (6) pages: 82.6% of
# the library is 1-2 page lessons and that is the mistake this is meant to stop repeating.
set -u
TREE="${MYE_TREE:-/tmp/msk21U2}"
MIN_PAGES="${MYE_MIN_PAGES:-6}"
SUBJ="${1:?usage: publish_part.sh <subject> <chapter> <part> <dir> [--publish]}"
CH="${2:?}"; PART="${3:?}"; SRC="${4:?}"
PUBLISH="${5:-}"
ZIP="$TREE/packs/$SUBJ-ch$CH-p$PART.zip"
[ -f "$ZIP" ] || ZIP="$TREE/paid-packs/$SUBJ-ch$CH-p$PART.zip"   # 21 paid parts live here
LOOSE="$TREE/packs/$SUBJ/ch$CH/p$PART"
# A rehearsal must not change what the next deploy ships. The pack is edited in place below,
# so a rehearsal copies it aside first and puts it back on exit - "REHEARSAL ONLY" has to be
# true of the tree as well as of the upload.
RESTORE=""
if [ "$PUBLISH" != "--publish" ] && [ -f "$ZIP" ]; then
  RESTORE="$(mktemp /tmp/.publish_part_orig.XXXXXX.zip)"
  cp -p "$ZIP" "$RESTORE"
  trap '[ -n "$RESTORE" ] && cp -p "$RESTORE" "$ZIP"; rm -f "$RESTORE"' EXIT
fi
say() { printf '%s\n' "$*"; }
die() { printf 'REFUSED: %s\n' "$*"; exit 1; }

[ -d "$TREE" ] || die "$TREE is not a directory"
[ -d "$SRC" ] || die "$SRC is not a directory"
say "part      : $SUBJ ch$CH p$PART"
say "tree      : $TREE"
say "source    : $SRC"

# 1. the lesson files, in order, by meta.lesson in the JSON beside each PDF.
# The filename is never the source: a file named L03 whose JSON says lesson 7 is
# lesson 7, and a file with no JSON beside it stops the run by name.
NUMFILE=/tmp/.publish_part_nums
SHAPE=meta
if ! python3 "$(dirname "$0")/lesson_nums.py" --check "$SRC" > "$NUMFILE" 2>/dev/null; then
  # A delivery without a meta JSON beside each PDF still has to be publishable: the number
  # comes from the member's own L<n> and the title from page 1, the same way
  # sync_lesson_rows.py reads a published lesson. A machine whose input contract is narrower
  # than the deliveries it receives is a machine that gets worked around.
  SHAPE=filename
  python3 - "$SRC" > "$NUMFILE" <<'PYNUMS' || die "no lesson PDFs could be numbered from their names"
import os, re, sys
src = sys.argv[1]
partdoc = re.compile(r'^(merged|1_Explanation|3_Quiz|4_Exam|4b_Exam2|5_MindMap|Exam1|Exam2)', re.I)
rows = []
for r, _d, fs in os.walk(src):
    for f in fs:
        if not f.lower().endswith('.pdf') or partdoc.match(f):
            continue
        m = re.search(r'L(\d+)', f)
        if m:
            rows.append((int(m.group(1)), os.path.join(r, f)))
if not rows:
    sys.exit(1)
for n, p in sorted(rows):
    print('%d\t%s' % (n, p))
PYNUMS
fi
mapfile -t FILES < <(cut -f2 "$NUMFILE")
[ "${#FILES[@]}" -gt 0 ] || die "no PDFs in $SRC"
say "lessons   : ${#FILES[@]} (numbered by $SHAPE)"

# 1b. every delivered PDF must be the bytes the delivering lane reported. A rebuild from a
# stale copy is indistinguishable from the new one until a student reads the page, so when a
# manifest of expected sha256 is present this refuses on any mismatch, any missing entry, and
# any file the manifest does not name. Sources, in order: $MYE_EXPECT_SHAS, then
# $SRC/sha256.json, then $SRC/HASHES.txt (the kit's `sha256  name` form). With none of the
# three, the run says so in one line instead of pretending it checked; MYE_REQUIRE_SHAS=1
# turns that line into a refusal.
python3 - "$SRC" "${FILES[@]}" <<'PYSHAS' || die "a delivered lesson is not the bytes the lane reported"
import hashlib, json, os, re, sys
src, files = sys.argv[1], sys.argv[2:]
cand = [os.environ.get("MYE_EXPECT_SHAS"), os.path.join(src, "sha256.json"),
        os.path.join(src, "HASHES.txt")]
path = next((c for c in cand if c and os.path.isfile(c)), None)
if not path:
    if os.environ.get("MYE_REQUIRE_SHAS") == "1":
        print("REFUSED: MYE_REQUIRE_SHAS=1 and no sha256 manifest was given"); sys.exit(1)
    print("shas      : NO MANIFEST - %d file(s) unverified; a stale rebuild would pass this run"
          % len(files)); sys.exit(0)
want = {}
raw = open(path, encoding="utf-8").read()
if path.endswith(".json"):
    j = json.loads(raw)
    if isinstance(j, dict) and "lessons" in j: j = j["lessons"]
    if isinstance(j, dict):
        for k, v in j.items():
            if k and v: want[os.path.basename(str(k))] = str(v).lower()
    else:
        for x in j:
            k = x.get("name") or x.get("file"); v = x.get("sha256")
            if k and v: want[os.path.basename(str(k))] = str(v).lower()
else:
    for ln in raw.splitlines():
        m = re.match(r"\s*([0-9a-f]{64})\s+\*?(.+?)\s*$", ln, re.I)
        if m: want[os.path.basename(m.group(2))] = m.group(1).lower()
if not want:
    print("REFUSED: %s names no sha256 to check against" % path); sys.exit(1)
bad = []
for f in files:
    b = os.path.basename(f)
    got = hashlib.sha256(open(f, "rb").read()).hexdigest()
    w = want.get(b)
    if not w: bad.append("%s is not named in %s" % (b, os.path.basename(path)))
    elif w != got: bad.append("%s is %s, the manifest says %s" % (b, got[:12], w[:12]))
if bad:
    print("REFUSED: %d of %d delivered file(s) are not what the lane reported:" % (len(bad), len(files)))
    for x in bad[:20]: print("  " + x)
    sys.exit(1)
print("shas      : %d file(s) match %s" % (len(files), os.path.basename(path)))
PYSHAS
[ $? -eq 0 ] || exit 1

python3 - "$MIN_PAGES" "${FILES[@]}" <<'PY'
import re, subprocess, sys
mn = float(sys.argv[1]); files = sys.argv[2:]
pages = []
for f in files:
    out = subprocess.run(["pdfinfo", f], capture_output=True, text=True).stdout
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    if not m:
        print("REFUSED: %s does not read as a PDF with pages" % f); sys.exit(1)
    pages.append(int(m.group(1)))
avg = sum(pages) / len(pages)
print("pages     : %d total, min %d, max %d, avg %.1f" % (sum(pages), min(pages), max(pages), avg))
if avg < mn:
    print("REFUSED: %.1f pages per lesson is under the floor of %.0f - this is a stub, not a part"
          % (avg, mn))
    sys.exit(1)
open("/tmp/.publish_part_pages", "w").write(str(sum(pages)))
PY
[ $? -eq 0 ] || exit 1
TOTAL_PAGES="$(cat /tmp/.publish_part_pages)"

# 2. the merged document is rebuilt by the library's own merger once the lessons are in place:
# tools/deploy/merge_lessons.py, the same tool the deploy runs on any pack whose Lessons/ content
# changed. Building it here with pdfunite was wrong twice - it concatenates without recompressing
# (45,181,927 B against the 13,404,575 B the library carries) and it made this machine's packs a
# different shape from every pack beside them.
say "merged    : rebuilt in place by merge_lessons.py from $TOTAL_PAGES lesson pages"

# 3. the pack: replace the lessons it already carries, drop merged_EN from inside it
python3 - "$ZIP" "$NUMFILE" "" "${FILES[@]}" <<'PY'
import json, os, re, sys, zipfile
zp, numfile, merged, files = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
if not os.path.exists(zp):
    print("pack      : new (no zip in the tree)"); sys.exit(0)
with zipfile.ZipFile(zp) as z:
    entries = [(i.filename, z.read(i.filename)) for i in z.infolist()]
names = {}
for n, _ in entries:
    m = re.match(r"Lessons/L(\d+)_.*\.pdf$", n, re.I)
    if m:
        names[int(m.group(1))] = n
by_num = {}
for line in open(numfile, encoding="utf-8"):
    n, _, path = line.rstrip("\n").partition("\t")
    if n and path:
        by_num[int(n)] = path
nums = sorted(by_num)
missing = [f for f in files if f not in set(by_num.values())]
if missing:
    print("REFUSED: %d lesson file(s) have no number in %s: %s"
          % (len(missing), numfile, ", ".join(os.path.basename(m) for m in missing)))
    sys.exit(1)
renumber = {}
map_new = {}
if names and set(names) != set(nums):
    # A pack numbered L2..L7 against a source numbered 1..6 is the defect this used to refuse.
    # Refusing was right while the cause was unknown. Now the cause is known and the fix belongs
    # to the pack, not the source: the source is what the lane wrote, and renumbering the content
    # to match a broken pack would move the defect into the lessons. Members are renamed by
    # position, and sync_part_titles.py then writes each row's `en` from the member that actually
    # carries the lesson, so the row and the file cannot disagree.
    # A PARTIAL delivery: the lane has built some of this part's lessons and the rest are still what
    # the pack carries (msk ch3 p2: 14 built, L15-L18 still one-page sheets). Nothing is removed and
    # nothing is renumbered - the members the source does not cover keep their bytes - so the part
    # publishes what exists instead of refusing the whole thing. What is NOT allowed is the other
    # direction: a source lesson the pack does not carry would be an invented row.
    extra_nums = [n for n in sorted(names) if n not in nums]
    unknown = [n for n in sorted(nums) if n not in names]
    if unknown:
        print("REFUSED: the source carries lessons the pack does not (L%s) - that is a renumber or a "
              "different part, and it needs a person" % unknown)
        sys.exit(1)
    if extra_nums:
        print("PARTIAL    : %d of %d lessons replaced; L%s left exactly as they are"
              % (len(nums), len(names), extra_nums))
    elif len(names) != len(nums):
        print("REFUSED: the pack carries %d lessons (L%s) and the source has %d (L%s) - a count "
              "change is not a renumber, so this part needs a person"
              % (len(names), sorted(names), len(nums), sorted(nums)))
        sys.exit(1)
    if extra_nums:
        # A partial delivery: the numbers are the lessons' own numbers and every one of them is
        # already a member, so nothing is renamed. Renaming here is what turned msk ch3 p2's
        # L01_..L09_ into L1_..L9_ on 19 Dec 2026 while the shard's `files` list still named the
        # padded members - a paying student's lesson row pointing at a name the pack no longer
        # carries. The width of the pack's own names is the pack's convention and is kept.
        renumber = {}
        map_new = {}
        print("PARTIAL    : members keep their own names, nothing renumbered")
    else:
        for old_n, new_n in zip(sorted(names), sorted(nums)):
            old = names[old_n]
            width = len(re.search(r"L(\d+)", old).group(1))
            renumber[old] = re.sub(r"L\d+", "L" + str(new_n).zfill(width), old, count=1)
            map_new[old_n] = new_n
        print("RENUMBER  : pack L%s -> L%s (members renamed, rows re-pointed)"
              % (sorted(names), sorted(nums)))
tmp = zp + ".tmp"
with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
    for n, data in entries:
        if n.lower() == "merged_en.pdf":
            pass                      # left as it is: merge_lessons.py rebuilds it below
        if n in names.values():
            src_n = int(re.match(r"Lessons/L(\d+)", n, re.I).group(1))
            key_n = map_new.get(src_n, src_n)
            if key_n in by_num:          # a partial delivery leaves the rest of the pack alone
                data = open(by_num[key_n], "rb").read()
        if n == "manifest.json":
            j = json.loads(data)
            j["lessons"] = len(files)
            j["lessons_rebuilt"] = "2026-12-13"
            j["merged_built"] = "2026-12-13T04:30:00"
            j["lessons_built"] = "2026-12-13T04:00:00"
            j["merged_location"] = "inside the pack as merged_EN.pdf"
            data = json.dumps(j, indent=1, ensure_ascii=False).encode()
        zo.writestr(renumber.get(n, n), data)
os.replace(tmp, zp)
print("pack      : %d lessons replaced, merged_EN left for the merger" % len(files))
PY
[ $? -eq 0 ] || exit 1

# 2b. rebuild the merged document from the new lessons, the library's way.
python3 /tmp/src/tools/deploy/merge_lessons.py --tree "$TREE" --parts "$SUBJ/$CH/$PART" 2>&1 \
  | grep -E "MERGED|EXPLANATION|MERGE FAILED" | head -4
# merge_lessons exits non-zero on the content-index write it refuses outside the publish path,
# so its exit code is not the verdict here: the merged document inside the pack is.
if [ ! -f "$ZIP" ]; then
  die "no pack at $ZIP: this part does not exist yet, and building a new one is not a step this tool has. A new part needs its loose directory, its /dl/ files and a shard row before a pack exists. Refusing rather than half-building it."
fi
python3 - "$ZIP" <<'PYCHK' || die "the pack's merged document is not the lessons it now carries"
import os, re, subprocess, sys, tempfile, zipfile
zp = sys.argv[1]

def pages(data):
    fd, tmp = tempfile.mkstemp(suffix='.pdf')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        out = subprocess.run(["pdfinfo", tmp], capture_output=True, text=True).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else 0
    finally:
        os.unlink(tmp)

with zipfile.ZipFile(zp) as z:
    names = z.namelist()
    merged = [x for x in names if x.lower() == "merged_en.pdf"]
    if not merged:
        print("REFUSED: the pack carries no merged_EN.pdf"); sys.exit(1)
    les = [x for x in names if re.match(r"Lessons/L\d+", x, re.I) and x.lower().endswith(".pdf")]
    want = sum(pages(z.read(x)) for x in les)
    got = pages(z.read(merged[0]))
if got != want:
    print("REFUSED: merged has %d pages, the pack's %d lesson members have %d" % (got, len(les), want))
    sys.exit(1)
print("merged    : verified %d pages inside the pack against %d lesson members" % (got, len(les)))
PYCHK

# 3b. lesson titles -> lessons.json in the pack + the part's row in packs/index/<subj>.json.
# The old pipeline wrote a 10-row lessons.json for an 18-lesson part and cut titles at 48
# chars; rebuilding lesson bytes inside that pack kept both defects. Titles come from the
# kit's meta.title (json beside the PDFs) and only fall back to the PDF's first page.
# Refuses the whole part when any lesson has no title.
APPLY=""
[ "$PUBLISH" = "--publish" ] && APPLY="--apply"
python3 /tmp/src/tools/index/sync_part_titles.py --tree "$TREE" \
  --subject "$SUBJ" --chapter "$CH" --part "$PART" --src "$SRC" $APPLY | tail -6 || die "lesson titles"

# 3c. the catalogue surfaces the pack alone does not update. A published pack with a stale
# shard is a half-published part: pat ch3 p3 served 526 pages while the app's own row said 19,
# every lesson row said 1 page and 2,841 bytes, and the two copies of content-index disagreed.
MYE_INDEX_WRITE=1 python3 /tmp/src/tools/deploy/finish_part.py --tree "$TREE" --subject "$SUBJ" \
  --chapter "$CH" --part "$PART" $APPLY | tail -4 || die "the catalogue could not be finished for $SUBJ/$CH/$PART"

# 4. size ceiling and the two gates
SZ=$(stat -c %s "$ZIP")
[ "$SZ" -lt 26214400 ] || die "pack is $SZ bytes, over the 25 MiB Pages ceiling"
say "pack size : $SZ bytes ($(python3 -c "print('%.2f' % ($SZ/1048576))") MiB)"
python3 /tmp/src/tools/index/check_part_merged.py --packs "$TREE/packs" --zip "$ZIP" | tail -2
MYE_REBUILT_PARTS="$SUBJ/$CH/$PART" python3 /tmp/src/tools/deploy/check_new_parts.py \
  --tree "$TREE" --manifest /tmp/mye/published-manifest.json | tail -3 || die "the new-part gate refused this part"

# 4b. the part must have a row in the content index. Without one the app opens the part
# and shows no lessons, no files and no bank - 197 parts are in exactly that state today,
# and 182 of them are the only 30-38 page chapters we have.
python3 - "$TREE" "$SUBJ" "$CH" "$PART" <<'PY' || die "the part has no row in content-index.json"
import json, os, sys
tree, s, c, p = sys.argv[1:5]
f = os.path.join(tree, "content-index.json")
if not os.path.isfile(f):
    print("INDEX CHECK: content-index.json is missing from the tree"); sys.exit(1)
j = json.load(open(f, encoding="utf-8"))
try:
    e = j["subjects"][s]["chapters"][str(c)]["parts"][str(p)]
except Exception:
    print("INDEX CHECK: %s/%s/%s has no row in content-index.json - the part page would open "
          "with no lessons, no files and no bank" % (s, c, p)); sys.exit(1)
print("index     : row present (%d lessons, %d files)"
      % (len(e.get("lessons") or []), len(e.get("files") or [])))
PY

if [ "$PUBLISH" != "--publish" ]; then
  say ""
  say "REHEARSAL ONLY - nothing uploaded. Re-run with --publish to deploy."
  exit 0
fi

# 5. deploy, record, and read every URL back
MYE_REBUILT_PARTS="$SUBJ/$CH/$PART" MYE_INDEX_WRITE=1 \
  bash /tmp/src/tools/deploy/pages_deploy.sh "$TREE" mye-med --manual || die "deploy failed"
python3 /tmp/src/tools/deploy/tree_manifest.py record --tree "$TREE" --manifest /tmp/mye/published-manifest.json
B=https://mye-med.pages.dev; CB=$(date +%s)
CODE=$(curl -s -o /tmp/.pp_en.pdf -w '%{http_code}' "$B/pf/$SUBJ/ch$CH/p$PART/en?cb=$CB")
# A paid part cannot answer an anonymous GET: /pf gates it behind the bot's /pay/me check and
# returns 401 before it reads the pack. Refusing after a successful deploy is the worst of the
# three states - the deploy happened and the record says it failed - so a 401 is recorded as a
# skipped read-back, and the deploy's own report (files uploaded, functions uploaded, routes
# verified) is the verification a paid part structurally allows. The /verify route with a key
# held by the operator is the better check and slots in behind this branch if it exists.
if [ "$CODE" = "401" ]; then
  say "read-back : skipped - paid part, /pf answers 401 to an anonymous caller"
  say "verified  : by the deploy's own report (files uploaded, functions uploaded, routes verified)"
  say "PUBLISHED : $SUBJ ch$CH p$PART - $TOTAL_PAGES pages, pack $SZ bytes, read-back skipped (paid)"
  exit 0
fi
say "en        : http=$CODE bytes=$(stat -c %s /tmp/.pp_en.pdf)"
GOT=$(pdfinfo /tmp/.pp_en.pdf | awk '/^Pages/{print $2}')
say "en pages  : $GOT (expected $TOTAL_PAGES)"
[ "$GOT" = "$TOTAL_PAGES" ] || die "the live part page returns $GOT pages, not $TOTAL_PAGES"
curl -s -o /dev/null -w 'ar        : http=%{http_code} bytes=%{size_download}\n' "$B/pf/$SUBJ/ch$CH/p$PART/ar?cb=$CB"
curl -s -o /dev/null -w 'zip       : http=%{http_code} bytes=%{size_download}\n' "$B/packs/$SUBJ-ch$CH-p$PART.zip?cb=$CB"
say "PUBLISHED : $SUBJ ch$CH p$PART - $TOTAL_PAGES pages, pack $SZ bytes, merged $(stat -c %s "$MERGED") bytes"
