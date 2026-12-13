#!/usr/bin/env python3
"""A rebuilt part must have a rebuilt merged PDF.

The part page shows merged_<LANG>.pdf, not the individual lessons. When lesson PDFs are
replaced inside a pack but the merged PDF is not regenerated, the student sees the old
merged document with the new lessons sitting under it, and nothing looks wrong.

Two checks per pack, both from the zip itself:
  * merged_*.pdf must be at least as new as the newest Lessons/*.pdf in the same pack;
  * the lesson count stated on the merged cover (if it can be read) must equal the number
    of Lessons/*.pdf files.

    tools/index/check_part_merged.py --packs <tree>/packs [--zip packs/msk-ch2-p1.zip]

exit 0 = consistent, exit 1 = a merged PDF is stale or disagrees with its lessons.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile
import zipfile

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def cover_count(z, name):
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(z.read(name))
            p = f.name
        try:
            txt = subprocess.run(["pdftotext", "-f", "1", "-l", "1", p, "-"],
                                 capture_output=True, text=True, timeout=60).stdout
        finally:
            os.unlink(p)
    except Exception:
        return None
    txt = txt.translate(AR_DIGITS)
    m = re.search(r"(\d+)\s*(?:درس|lessons?)", txt, re.I)
    return int(m.group(1)) if m else None


def check(zip_path):
    z = zipfile.ZipFile(zip_path)
    infos = z.infolist()
    lessons = [i for i in infos if re.match(r"Lessons/L\d+.*\.pdf$", i.filename, re.I)]
    merged = [i for i in infos if re.match(r"merged_.*\.pdf$", i.filename, re.I)]
    if not lessons:
        return "skip"  # a pack without individual lessons has nothing to compare
    if not merged:
        return "%s: has %d lesson PDFs but no merged PDF" % (zip_path, len(lessons))
    newest_lesson = max(i.date_time for i in lessons)
    problems = []
    merged = sorted(merged, key=lambda i: (0 if i.filename.lower() == "merged_en.pdf" else 1))
    for m in merged:
        if m.date_time < newest_lesson:
            problems.append("%s: %s is older (%s) than the newest lesson PDF (%s)"
                            % (zip_path, m.filename, "-".join(map(str, m.date_time[:3])),
                               "-".join(map(str, newest_lesson[:3]))))
        n = cover_count(z, m.filename)
        if n is not None and n != len(lessons):
            problems.append("%s: %s cover says %d lessons, the pack carries %d"
                            % (zip_path, m.filename, n, len(lessons)))
    return "; ".join(problems) if problems else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packs", required=True, help="the tree's packs directory")
    ap.add_argument("--zip", action="append", default=[], help="check only these zips (repeatable)")
    a = ap.parse_args()
    paths = a.zip or sorted(p for p in glob.glob(os.path.join(a.packs, "*-ch*-p*.zip"))
                            if not re.search(r"-[0-9a-f]{8}\.zip$", p))
    checked = bad = 0
    for p in paths:
        r = check(p)
        if r == "skip":
            continue
        checked += 1
        if r:
            bad += 1
            print("MERGED FAIL: " + r)
    print("merged check: %d packs with lessons, %d problem(s)" % (checked, bad))
    if bad:
        print("A part page shows the merged PDF. Regenerate merged_EN / merged_AR_EN before publishing.")
        return 1
    print("merged check OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
