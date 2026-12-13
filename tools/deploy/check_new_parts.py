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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", required=True)
    a = ap.parse_args()
    before = set()
    if os.path.isfile(a.manifest):
        with open(a.manifest, encoding="utf-8") as f:
            before = set((json.load(f) or {}).get("files") or {})
    zips = [p for p in sorted(glob.glob(os.path.join(a.tree, "packs", "*-ch*-p*.zip")))
            if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    new = [p for p in zips if os.path.relpath(p, a.tree).replace(os.sep, "/") not in before]
    rows = spartm_rows(a.tree)
    print("packs: %d, new in this tree: %d" % (len(zips), len(new)))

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
    if blocked:
        print("PUBLISH REFUSED: %d problem(s) in packs that are new in this deploy" % blocked)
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
