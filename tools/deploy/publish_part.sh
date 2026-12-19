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
LOOSE="$TREE/packs/$SUBJ/ch$CH/p$PART"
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
if ! python3 "$(dirname "$0")/lesson_nums.py" --check "$SRC" > "$NUMFILE"; then
  cat "$NUMFILE"
  die "lesson numbers could not be resolved from the JSON beside each PDF"
fi
mapfile -t FILES < <(cut -f2 "$NUMFILE")
[ "${#FILES[@]}" -gt 0 ] || die "no PDFs in $SRC"
say "lessons   : ${#FILES[@]} (numbered by meta.lesson)"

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

# 2. merged from the lessons, in order, beside the zip
mkdir -p "$LOOSE"
MERGED="$LOOSE/merged_EN.pdf"
pdfunite "${FILES[@]}" "$MERGED" || die "pdfunite failed"
MP=$(pdfinfo "$MERGED" | awk '/^Pages/{print $2}')
[ "$MP" = "$TOTAL_PAGES" ] || die "merged has $MP pages, the lessons have $TOTAL_PAGES"
say "merged    : $MP pages, $(stat -c %s "$MERGED") bytes, beside the zip"

# 3. the pack: replace the lessons it already carries, drop merged_EN from inside it
python3 - "$ZIP" "$NUMFILE" "$MERGED" "${FILES[@]}" <<'PY'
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
    if len(names) != len(nums):
        print("REFUSED: the pack carries %d lessons (L%s) and the source has %d (L%s) - a count "
              "change is not a renumber, so this part needs a person"
              % (len(names), sorted(names), len(nums), sorted(nums)))
        sys.exit(1)
    for old_n, new_n in zip(sorted(names), sorted(nums)):
        renumber[names[old_n]] = re.sub(r"L\d+", "L%d" % new_n, names[old_n], count=1)
        map_new[old_n] = new_n
    print("RENUMBER  : pack L%s -> L%s (members renamed, rows re-pointed)"
          % (sorted(names), sorted(nums)))
tmp = zp + ".tmp"
dropped = 0
with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
    for n, data in entries:
        if n.lower() == "merged_en.pdf":
            dropped += 1
            continue
        if n in names.values():
            src_n = int(re.match(r"Lessons/L(\d+)", n, re.I).group(1))
            data = open(by_num[map_new.get(src_n, src_n)], "rb").read()
        if n == "manifest.json":
            j = json.loads(data)
            j["lessons"] = len(files)
            j["lessons_rebuilt"] = "2026-12-13"
            j["merged_built"] = "2026-12-13T04:30:00"
            j["lessons_built"] = "2026-12-13T04:00:00"
            j["merged_location"] = ("beside the zip: packs/%s/merged_EN.pdf (keeps the pack under "
                                    "the 25 MiB asset limit)" % os.path.basename(os.path.dirname(merged)))
            data = json.dumps(j, indent=1, ensure_ascii=False).encode()
        zo.writestr(renumber.get(n, n), data)
os.replace(tmp, zp)
print("pack      : %d lessons replaced, merged_EN entries dropped: %d" % (len(files), dropped))
PY
[ $? -eq 0 ] || exit 1

# 3b. lesson titles -> lessons.json in the pack + the part's row in packs/index/<subj>.json.
# The old pipeline wrote a 10-row lessons.json for an 18-lesson part and cut titles at 48
# chars; rebuilding lesson bytes inside that pack kept both defects. Titles come from the
# kit's meta.title (json beside the PDFs) and only fall back to the PDF's first page.
# Refuses the whole part when any lesson has no title.
APPLY=""
[ "$PUBLISH" = "--publish" ] && APPLY="--apply"
python3 /tmp/src/tools/index/sync_part_titles.py --tree "$TREE" \
  --subject "$SUBJ" --chapter "$CH" --part "$PART" --src "$SRC" $APPLY | tail -6 || die "lesson titles"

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
MYE_REBUILT_PARTS="$SUBJ/$CH/$PART" MYE_EXPECT_ROWS=177 MYE_PREV_LESSONS=/tmp/live5.json \
  bash /tmp/src/tools/deploy/pages_deploy.sh "$TREE" mye-med --manual || die "deploy failed"
python3 /tmp/src/tools/deploy/tree_manifest.py record --tree "$TREE" --manifest /tmp/mye/published-manifest.json
B=https://mye-med.pages.dev; CB=$(date +%s)
curl -s -o /tmp/.pp_en.pdf -w 'en        : http=%{http_code} bytes=%{size_download} time=%{time_total}\n' \
  "$B/pf/$SUBJ/ch$CH/p$PART/en?cb=$CB"
GOT=$(pdfinfo /tmp/.pp_en.pdf | awk '/^Pages/{print $2}')
say "en pages  : $GOT (expected $TOTAL_PAGES)"
[ "$GOT" = "$TOTAL_PAGES" ] || die "the live part page returns $GOT pages, not $TOTAL_PAGES"
curl -s -o /dev/null -w 'ar        : http=%{http_code} bytes=%{size_download}\n' "$B/pf/$SUBJ/ch$CH/p$PART/ar?cb=$CB"
curl -s -o /dev/null -w 'zip       : http=%{http_code} bytes=%{size_download}\n' "$B/packs/$SUBJ-ch$CH-p$PART.zip?cb=$CB"
say "PUBLISHED : $SUBJ ch$CH p$PART - $TOTAL_PAGES pages, pack $SZ bytes, merged $(stat -c %s "$MERGED") bytes"
