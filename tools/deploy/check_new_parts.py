#!/usr/bin/env python3
"""A part published tonight must be whole and visible; the rest is counted, not blocked.

Two failures shipped quietly before: packs whose part had no SPARTM row (the PDF was
live, the app showed nothing), and parts whose merged PDF no longer matched their
lessons (the page showed the old merged document). Both are measured across the whole
tree as warnings, and both block for a pack that is NEW in this deploy - the case where
this publish is what puts a broken part in front of a student.

    tools/deploy/check_new_parts.py --tree /tmp/next --manifest /tmp/mye/published-manifest.json

exit 0 = nothing new is broken, exit 1 = a new pack is not whole or not visible.
"""
import argparse
import glob
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index"))
from check_part_merged import check as merged_check  # noqa: E402

SPARTM = re.compile(r"SPARTM\s*=\s*(\[\[.*?\]\])\s*;", re.S)


def spartm_rows(tree):
    # The array lives in data/spdfn.js, which index.html loads and which js/app.js reads as
    # the global SPARTM. It has not been in index.html for some time: the root document there
    # contains zero occurrences, so this read found nothing and refused every new part.
    p = os.path.join(tree, "data", "spdfn.js")
    if not os.path.isfile(p):
        return set()
    s = open(p, encoding="utf-8", errors="replace").read()
    m = SPARTM.search(s)
    if not m:
        return set()
    try:
        rows = json.loads(m.group(1))
    except Exception:
        return set()
    return {(str(r[0]), str(r[1]), str(r[2]), str(r[5])) for r in rows}


def zip_langs(path):
    z = zipfile.ZipFile(path)
    names = [n.lower() for n in z.namelist()]
    ar = any(n.endswith("_ar.pdf") or n == "merged_ar.pdf" for n in names)
    en = any(n.endswith("_en.pdf") or n == "merged_en.pdf" for n in names)
    return ar, en


MIN_PAGES = 6.0


def lesson_pages(path):
    """Page count of every Lessons/*.pdf inside a pack."""
    import subprocess
    import tempfile
    out = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not (n.startswith("Lessons/") and n.lower().endswith(".pdf")):
                continue
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
                f.write(z.read(n))
                tmp = f.name
            try:
                txt = subprocess.run(["pdfinfo", tmp], capture_output=True, text=True, timeout=60).stdout
                m = re.search(r"^Pages:\s+(\d+)", txt, re.M)
                out.append(int(m.group(1)) if m else 0)
            except Exception:
                out.append(0)
            finally:
                os.unlink(tmp)
    return out



def lesson_entries(raw):
    """The lesson rows of a pack's lessons.json, whichever shape it uses.

    About half the packs carry a bare list and about half wrap the rows in an object with a
    "lessons" key. Iterating the object directly yields strings, so every reader of this
    file has to unwrap it first.
    """
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    if isinstance(raw, dict):
        rows = raw.get("lessons")
        if isinstance(rows, list):
            return [e for e in rows if isinstance(e, dict)]
    return []


def pack_titles(zpath):
    """{lesson number: title_en} from the pack's lessons.json, or None when it has none."""
    try:
        with zipfile.ZipFile(zpath) as zf:
            if "lessons.json" not in zf.namelist():
                return None
            out = {}
            for e in lesson_entries(json.loads(zf.read("lessons.json"))):
                # Rebuilt packs number their entries "lesson"; older ones used "n". Reading
                # only one of the two made every rebuilt pack look untitled, which is why
                # this rule has to accept both. Some packs wrap the rows in an object
                # ({"lessons": [...]}) instead of a bare list: iterating that object yields
                # its KEYS, so on 14 Dec 2026 every such pack looked untitled and a real
                # change to peds ch1 p1 was refused as if it carried no titles at all.
                try:
                    num = e.get("lesson", e.get("n", 0))
                    title = e.get("title_en")
                    if title is None:
                        title = e.get("title")
                    out[int(num)] = title or ""
                except Exception:
                    pass
            return out
    except Exception:
        return None


def lesson_row_numbers(zpath):
    """The lesson numbers a pack serves.

    Taken from lessons.json when it is there, because the file names are not reliable:
    only some packs name their lessons L01_..., others carry Anatomy_Ch4_Part1_L01_EN.pdf,
    and matching the name shape made every such pack look like it served no lessons at all -
    so the title rule below silently passed them. Fall back to any L<number> in the name.
    """
    nums = []
    try:
        with zipfile.ZipFile(zpath) as zf:
            names = zf.namelist()
            if "lessons.json" in names:
                try:
                    for e in lesson_entries(json.loads(zf.read("lessons.json"))):
                        num = e.get("lesson", e.get("n"))
                        if num is not None:
                            nums.append(int(num))
                except Exception:
                    nums = []
            if not nums:
                for n in names:
                    m = re.search(r"(?<![A-Za-z0-9])L0*(\d+)[^/]*\.pdf$", n, re.I)
                    if m:
                        nums.append(int(m.group(1)))
    except Exception:
        pass
    return sorted(set(nums))



def lessons_sig(zpath):
    """Signature of what a student opens: the Lessons/ entries, by name, size and CRC."""
    import hashlib
    h = hashlib.sha256()
    try:
        with zipfile.ZipFile(zpath) as zf:
            items = sorted((i.filename, i.file_size, i.CRC) for i in zf.infolist()
                           if i.filename.startswith("Lessons/") and i.filename.lower().endswith(".pdf"))
    except Exception:
        return None
    for name, size, crc in items:
        h.update(("%s:%d:%d\n" % (name, size, crc)).encode())
    return h.hexdigest()


def en_lesson_names(zf):
    """The EN lessons in reading order, from lessons.json when it is there."""
    names = zf.namelist()
    order = []
    try:
        for e in json.loads(zf.read("lessons.json")):
            n = e.get("en")
            if n and n in names and n.lower().endswith(".pdf"):
                order.append(n)
    except Exception:
        order = []
    if not order:
        order = sorted(n for n in names
                       if re.search(r"(^|/)Lessons/.*_EN\.pdf$", n, re.I))
    return order


def pdf_pages(data):
    """Page count of PDF bytes, or 0 when it cannot be read."""
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(data)
        tmp = f.name
    try:
        txt = subprocess.run(["pdfinfo", tmp], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"^Pages:\s+(\d+)", txt, re.M)
        return int(m.group(1)) if m else 0
    except Exception:
        return 0
    finally:
        os.unlink(tmp)


def merged_state(tree, zpath):
    """(part key, target name, merged pages, lesson sum, lesson count) for a pack, or None."""
    m = re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(zpath))
    if not m:
        return None
    sid, ch, part = m.group(1), m.group(2), m.group(3)
    parts = {}
    cip = os.path.join(tree, "content-index.json")
    if os.path.isfile(cip):
        try:
            with open(cip, encoding="utf-8") as f:
                parts = (json.load(f) or {}).get("partpdfs") or {}
        except Exception:
            parts = {}
    rec = parts.get("%s/%s/%s/EN" % (sid, ch, part)) or {}
    f = rec.get("file") or ""
    if "::" in f:
        target = (f.split("::", 1)[1] or "merged_EN.pdf")
    else:
        target = f.split("/p%s/" % part)[-1] or "merged_EN.pdf"
    with zipfile.ZipFile(zpath) as zf:
        names = en_lesson_names(zf)
        if not names:
            return None
        want = sum(pdf_pages(zf.read(n)) for n in names)
        try:
            have = pdf_pages(zf.read(target))
        except KeyError:
            have = 0
    return ("%s/%s/%s" % (sid, ch, part), target, have, want, len(names), rec.get("pages"))


def _page_text(data, first=1, last=None):
    """Text of one page of PDF bytes (default: the first)."""
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(data)
        tmp = f.name
    try:
        return subprocess.run(["pdftotext", "-f", str(first), "-l", str(last or first), tmp, "-"],
                              capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return ""
    finally:
        os.unlink(tmp)


def _first_substantive(text, minlen=20):
    for line in text.splitlines():
        if len(line.strip()) >= minlen:
            return line.strip()
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _last_substantive(text, minlen=20):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in reversed(lines):
        if len(line) >= minlen:
            return line
    return lines[-1] if lines else ""


def _norm(s):
    return re.sub(r"\s+", "", s).lower()


def merged_order(zpath, target):
    """Is the merged document the lessons in the order lessons.json gives?

    A page count cannot answer this: a merge in the wrong order has exactly the right
    number of pages and reads as correct to every other check. Two extractions settle it -
    the first substantive line of the first lesson's first page must appear on the merged
    document's first page, and the last substantive line of the last lesson's last page
    must appear on its last page.

    Returns (ok, detail) or None when the pack has too few EN lessons to judge.
    """
    with zipfile.ZipFile(zpath) as zf:
        names = en_lesson_names(zf)
        if len(names) < 2:
            return None
        try:
            merged = zf.read(target)
        except KeyError:
            return None
        m_pages = pdf_pages(merged)
        if m_pages < 1:
            return None
        first_lesson = zf.read(names[0])
        last_lesson = zf.read(names[-1])
        want_first = _first_substantive(_page_text(first_lesson, 1, 1))
        l_pages = pdf_pages(last_lesson) or 1
        want_last = _last_substantive(_page_text(last_lesson, l_pages, l_pages))
        have_first = _norm(_page_text(merged, 1, 1))
        have_last = _norm(_page_text(merged, m_pages, m_pages))
        if want_first and _norm(want_first) not in have_first:
            return (False, "its first page does not open the first lesson in lessons.json "
                           "(%s), so the merge is out of order or is not the lessons"
                           % os.path.basename(names[0]))
        if want_last and _norm(want_last) not in have_last:
            return (False, "its last page does not close the last lesson in lessons.json "
                           "(%s), so the merge is out of order or is not the lessons"
                           % os.path.basename(names[-1]))
        return (True, "%s..%s" % (os.path.basename(names[0]), os.path.basename(names[-1])))


# Known, tracked, and still printed on every run (15 Dec 2026). A gate that refuses every
# publish until a pre-existing defect is fixed gets routed around within a week, and a defect
# that is quietly dropped from the output gets forgotten. So a tracked defect is named on its
# own line every run, with its numbers and its todo, and it does not block a deploy that does
# not touch it. Nothing may be added here without a todo id.
def load_known(path):
    if not path or not os.path.isfile(path):
        return []
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("KNOWN ISSUES: %s unreadable (%s) - every problem counts as blocking" % (path, e))
        return []


def known_for(known, rel, msg):
    for k in known:
        if k.get("part") and k["part"] not in rel:
            continue
        if any(m.lower() in msg.lower() for m in (k.get("match") or [])):
            return k.get("todo") or "untracked"
    return None


def report_block(known_issues, rel, msg, blocked):
    todo = known_for(known_issues, rel, msg)
    if todo:
        print("KNOWN (tracked, not blocking): %s: %s [%s]" % (rel, msg, todo))
        return blocked
    print("NEW PART BLOCKED: %s: %s" % (rel, msg))
    return blocked + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--known", default="/tmp/src/docs/audits/known-issues.json",
                    help="tracked defects: printed every run, not blocking")
    ap.add_argument("--min-pages", type=float, default=MIN_PAGES,
                    help="a pack whose lessons were written or replaced in this deploy must average "
                         "at least this many pages per lesson (default %(default)s)")
    ap.add_argument("--allow-thin", action="store_true",
                    help="let a thin pack through on purpose; the reason must be in the commit or the report")
    a = ap.parse_args()
    known_issues = load_known(a.known)
    before = set()
    base = {}
    if os.path.isfile(a.manifest):
        with open(a.manifest, encoding="utf-8") as f:
            base = json.load(f) or {}
            before = set(base.get("files") or {})
    # Both roots: a pack we sell is a pack a student opens, and until 14 Dec 2026 this glob
    # read packs/ only, so a new paid pack was never judged as a new part at all.
    zips = []
    for d in ("packs", "paid-packs"):
        zips += [p for p in sorted(glob.glob(os.path.join(a.tree, d, "*-ch*-p*.zip")))
                 if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    # Published is a fact about the PART, not about which root the zip sits in: a paid part
    # was recorded in the manifest under packs/ before it moved to paid-packs/, and comparing
    # paths made every paid pack look new the moment this glob started reading both roots.
    def part_key_of(path):
        m = re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(path))
        return "%s/%s/%s" % m.groups() if m else None

    published_keys = set()
    for f in before:
        k = part_key_of(f)
        if k:
            published_keys.add(k)
    new = [p for p in zips
           if os.path.relpath(p, a.tree).replace(os.sep, "/") not in before
           and part_key_of(p) not in published_keys]
    # A pack that already exists but whose lessons were rewritten this deploy is the same
    # case as a new one: what a student opens is new. The publisher names those parts in
    # MYE_REBUILT_PARTS (subject/ch/part, comma separated) - hashing 2000 zips to guess
    # which ones changed costs more than the deploy itself. Packs nobody touched are not
    # re-judged here: the library is rebuilt part by part, not blocked as a whole.
    rebuilt = [x.strip() for x in (os.environ.get("MYE_REBUILT_PARTS") or "").split(",") if x.strip()]
    changed = []
    for r in rebuilt:
        bits = r.split("/")
        if len(bits) != 3:
            print("REBUILT PART IGNORED (want subject/ch/part): %s" % r)
            continue
        p = None
        for d in ("packs", "paid-packs"):
            q = os.path.join(a.tree, d, "%s-ch%s-p%s.zip" % (bits[0], bits[1], bits[2]))
            if os.path.isfile(q):
                p = q
                break
        if not p:
            print("REBUILT PART NOT FOUND: %s/%s/%s" % (bits[0], bits[1], bits[2]))
            continue
        changed.append(p)
    rows = spartm_rows(a.tree)
    # Count what was examined, not what was found: a pack whose name the pattern cannot read
    # used to be inside the first number and outside every check. Paid packs live in
    # paid-packs/ and are only judged here when the publisher declares them.
    parsed = [p for p in zips if re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(p))]
    paid = [p for p in sorted(glob.glob(os.path.join(a.tree, "paid-packs", "*-ch*-p*.zip")))
            if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    print("packs seen: %d (%d parsed as parts), paid-packs seen: %d (judged like any new part), "
          "new in this tree: %d, lessons replaced in this tree: %d"
          % (len(zips), len(parsed), len(paid), len(new), len(changed)))

    blocked = 0
    for p in new:
        rel = os.path.relpath(p, a.tree)
        m = re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(p))
        if not m:
            continue
        sid, ch, part = m.group(1), m.group(2), m.group(3)
        problem = merged_check(p)
        if problem and problem != "skip":
            print("NEW PART BLOCKED: %s: %s" % (rel, problem))
            blocked += 1
        ar, en = zip_langs(p)
        for lang, ok in (("ar", ar), ("en", en)):
            if ok and (sid, ch, part, lang) not in rows:
                print("NEW PART BLOCKED: %s: pack carries %s but SPARTM has no row for %s/%s/%s/%s"
                      % (rel, lang, sid, ch, part, lang))
                blocked += 1
    # A pack that arrives new must carry a title for every lesson it serves. Without one,
    # nothing can tell a row that serves the right lesson from a row that serves the wrong
    # one: on 13 Dec 2026, 1,294 of 1,995 packs (65%) had no usable title, which is exactly
    # where a wrong-lesson row would hide. Rebuilt packs carry titles, so this ratchets with
    # the rebuild instead of needing a backfill of the packs already published.
    # Baseline of each published pack's Lessons/ signature, so "did the lessons change?"
    # is answered by content rather than by the pack's bytes. A merged-only re-zip leaves
    # the Lessons/ entries untouched and is not judged; a rebuild that swaps a lesson is.
    base_sigs = (base or {}).get("packs") or {}
    swapped = []
    for p in zips:
        rel0 = os.path.relpath(p, a.tree).replace(os.sep, "/")
        known = base_sigs.get(rel0)
        if known and known != lessons_sig(p):
            swapped.append(p)          # Lessons/ content differs from what is published
    if swapped:
        print("packs whose Lessons/ content changed in this tree: %d" % len(swapped))
    for p in dict.fromkeys(new + changed + swapped):
        rel = os.path.relpath(p, a.tree).replace(os.sep, "/")
        sig = lessons_sig(p)
        if rel not in before and not sig:
            continue
        if rel in before:
            known = base_sigs.get(rel)
            if known and sig == known:
                continue          # lessons untouched: merged/footer-only change, not judged
            if not known:
                continue          # no baseline yet: cannot claim the lessons changed
        titles = pack_titles(p)
        rows_needing = lesson_row_numbers(p)
        if titles is None:
            print("NEW PART BLOCKED: %s: no lessons.json - a new pack must carry a title for every lesson"
                  % rel)
            blocked += 1
            continue
        untitled = [n for n in rows_needing if not (titles.get(n) or "").strip()]
        if untitled:
            print("NEW PART BLOCKED: %s: lessons.json has no title for lesson(s) %s"
                  % (rel, ", ".join(str(n) for n in untitled[:8])))
            blocked += 1

    # A changed pack's merged EN document must be the merge of its own lessons, and the
    # part's content-index entry must state the page count that document really has. On
    # 13 Dec 2026 anat ch4 p1 was rebuilt twice and the part route went on serving a
    # 128-page document while the lessons totalled 218, and the index told the student the
    # part had 9 pages. Both are refused here for any pack this deploy changes.
    for p in dict.fromkeys(new + changed + swapped):
        st = merged_state(a.tree, p)
        if not st:
            continue
        key, target, have, want, n, idx_pages = st
        rel = os.path.relpath(p, a.tree).replace(os.sep, "/")
        if abs(have - want) > 3:
            blocked = report_block(known_issues, rel,
                "merged document %s is %d pages, its %d lessons are %d (off by %d, the floor is 3) - "
                "run tools/deploy/merge_lessons.py" % (target, have, n, want, abs(have - want)), blocked)
        od = merged_order(p, target)
        if od and not od[0]:
            blocked = report_block(known_issues, rel, "merged document %s %s" % (target, od[1]), blocked)
        if idx_pages is None or int(idx_pages) != have:
            blocked = report_block(known_issues, rel,
                "content-index partpdfs %s/EN says %s pages, the document has %d" % (key, idx_pages, have), blocked)

    if not a.allow_thin:
        for p in new + changed:
            pages = lesson_pages(p)
            if not pages:
                continue
            avg = sum(pages) / len(pages)
            if avg < a.min_pages:
                print("NEW PART BLOCKED: %s: %d lessons averaging %.1f pages (floor is %.0f) - "
                      "a part is not published as a stub; 82.6%% of the library already is one"
                      % (os.path.relpath(p, a.tree), len(pages), avg, a.min_pages))
                blocked += 1

    if blocked:
        print("PUBLISH REFUSED: %d problem(s) in packs that are new or rebuilt in this deploy" % blocked)
        return 1

    # Whole-tree debt: counted every run so it cannot be forgotten, never blocking here.
    missing = 0
    for p in zips:
        m = re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(p))
        if not m:
            continue
        ar, en = zip_langs(p)
        for lang, ok in (("ar", ar), ("en", en)):
            if ok and (m.group(1), m.group(2), m.group(3), lang) not in rows:
                missing += 1
    print("PART DEBT: %d (subject,chapter,part,lang) rows the packs carry with no SPARTM row" % missing)
    return 0


if __name__ == "__main__":
    sys.exit(main())
