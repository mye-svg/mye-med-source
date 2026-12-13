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
    p = os.path.join(tree, "index.html")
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



def pack_titles(zpath):
    """{lesson number: title_en} from the pack's lessons.json, or None when it has none."""
    try:
        with zipfile.ZipFile(zpath) as zf:
            if "lessons.json" not in zf.namelist():
                return None
            out = {}
            for e in json.loads(zf.read("lessons.json")):
                try:
                    out[int(e.get("n", 0))] = e.get("title_en") or ""
                except Exception:
                    pass
            return out
    except Exception:
        return None


def lesson_row_numbers(zpath):
    nums = []
    try:
        with zipfile.ZipFile(zpath) as zf:
            for n in zf.namelist():
                m = re.match(r"Lessons/L(\d+)", n)
                if m and n.lower().endswith(".pdf"):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--min-pages", type=float, default=MIN_PAGES,
                    help="a pack whose lessons were written or replaced in this deploy must average "
                         "at least this many pages per lesson (default %(default)s)")
    ap.add_argument("--allow-thin", action="store_true",
                    help="let a thin pack through on purpose; the reason must be in the commit or the report")
    a = ap.parse_args()
    before = set()
    base = {}
    if os.path.isfile(a.manifest):
        with open(a.manifest, encoding="utf-8") as f:
            base = json.load(f) or {}
            before = set(base.get("files") or {})
    zips = [p for p in sorted(glob.glob(os.path.join(a.tree, "packs", "*-ch*-p*.zip")))
            if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    new = [p for p in zips if os.path.relpath(p, a.tree).replace(os.sep, "/") not in before]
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
        p = os.path.join(a.tree, "packs", "%s-ch%s-p%s.zip" % (bits[0], bits[1], bits[2]))
        if not os.path.isfile(p):
            print("REBUILT PART NOT FOUND: %s" % p)
            continue
        changed.append(p)
    rows = spartm_rows(a.tree)
    print("packs: %d, new in this tree: %d, lessons replaced in this tree: %d"
          % (len(zips), len(new), len(changed)))

    blocked = 0
    for p in new:
        rel = os.path.relpath(p, a.tree)
        m = re.match(r"([a-z]+)-ch(\d+)-p(\d+)\.zip$", os.path.basename(p))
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
    for p in new + changed + swapped:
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
        m = re.match(r"([a-z]+)-ch(\d+)-p(\d+)\.zip$", os.path.basename(p))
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
