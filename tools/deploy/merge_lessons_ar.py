#!/usr/bin/env python3
"""Build a part's Arabic document from that part's Arabic lessons.

The same rule as the English path, on the other language: merged_AR_EN.pdf is the part's Arabic
lessons, de-duplicated by lesson number, and it is never a copy of the old Arabic summary page.
That page is a summary by the owner's rule and is labelled as one; it is not a lesson and must not
be assembled into a part document as if it were.

Guards inherited from the English path because they were right there:
  * a stub pile is not a document - if the lessons average under MIN_AVG_PAGES, refuse and keep
    whatever document exists rather than replacing it with stubs;
  * if there is no document and the lessons are stubs, refuse and say so.

usage: merge_lessons_ar.py --tree /tmp/msk22 --parts subj/ch/p[,subj/ch/p...] [--dry]
"""
import argparse
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge_lessons as M  # noqa: E402

TARGETS = ("merged_AR_EN.pdf", "merged_ar_en.pdf", "merged_AR.pdf", "merged_ar.pdf")
MIN_AVG_PAGES = 3.0
AR_LESSON = re.compile(r"(?:^|[_-])L\d+.*_AR\.pdf$", re.I)
NUM = re.compile(r"(?:.*[_-])?(L\d+)", re.I)
SUMMARY_NAMES = re.compile(r"^(2_Explanation_AR|merged_AR_EN|merged_AR)\.pdf$", re.I)


def ar_lessons(zf):
    out = []
    for n in zf.namelist():
        b = os.path.basename(n)
        if not b.lower().endswith(".pdf") or SUMMARY_NAMES.match(b):
            continue
        if AR_LESSON.search(b):
            out.append(n)
    return out


def clean_list(names):
    groups = {}
    for n in names:
        b = os.path.basename(n)
        m = NUM.match(b)
        groups.setdefault(m.group(1).upper() if m else b, []).append(n)
    return [max(v, key=len) for _, v in sorted(groups.items())], sum(len(v) - 1 for v in groups.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--parts", required=True, help="subject/ch/part, comma separated")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    for d in [x.strip() for x in a.parts.split(",") if x.strip()]:
        bits = d.split("/")
        if len(bits) != 3:
            print("IGNORED (want subject/ch/part): %s" % d)
            continue
        zpath = M.pack_path(os.path.abspath(a.tree), bits[0], bits[1], bits[2])
        if not zpath:
            print("NOT FOUND: %s" % d)
            continue
        with zipfile.ZipFile(zpath) as zf:
            names = ar_lessons(zf)
            if not names:
                print("AR SKIP: %s carries no Arabic lesson members" % os.path.basename(zpath))
                continue
            clean, collapsed = clean_list(names)
            want = sum(M.pages(zf.read(n)) for n in clean)
            avg = want / float(len(clean)) if clean else 0
            existing = None
            for t in TARGETS:
                if t in zf.namelist():
                    existing = (t, M.pages(zf.read(t)))
                    break
            print("AR: %-26s %d lessons (%d duplicate file(s) collapsed), %d pages, average %.1f"
                  % (d, len(clean), collapsed, want, avg))
            if avg < MIN_AVG_PAGES:
                if existing:
                    print("AR REFUSED: %s - its %d lesson(s) average %.1f pages, so the lessons are "
                          "stubs; the existing %d-page document is kept"
                          % (os.path.basename(zpath), len(clean), avg, existing[1]))
                else:
                    print("AR REFUSED: %s - its %d lesson(s) average %.1f pages and there is no "
                          "existing document to keep" % (os.path.basename(zpath), len(clean), avg))
                continue
            data = M.merge_pdfs(zf, clean)
            if a.dry:
                print("AR DRY: would write %s, %d -> %d pages"
                      % (TARGETS[0], existing[1] if existing else 0, M.pages(data)))
                continue
            M.replace_entry(zpath, TARGETS[0], data)
            print("AR MERGED: %s %s %d -> %d pages (%d lessons)"
                  % (os.path.basename(zpath), TARGETS[0], existing[1] if existing else 0,
                     M.pages(data), len(clean)))


if __name__ == "__main__":
    main()
