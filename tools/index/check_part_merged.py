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


UNVERIFIED = []


def manifest_dates(z):
    """(merged_built, lessons_built) as the packager recorded them, or (None, None)."""
    try:
        import json
        j = json.loads(z.read("manifest.json").decode("utf-8", "replace"))
    except Exception:
        return None, None
    return j.get("merged_built"), j.get("lessons_built")


def pdf_date(z, name):
    """The PDF's own /ModDate or /CreationDate as yyyymmddhhmmss, or None."""
    try:
        raw = z.read(name)
    except Exception:
        return None
    for blob in (raw[-400000:], raw):
        m = re.search(rb"/(?:ModDate|CreationDate)\s*\(D:(\d{8,14})", blob)
        if m:
            return m.group(1).decode()
    return None


def pdf_pages_file(path):
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return None
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return int(m.group(1)) if m else None


def pdf_pages_zip(z, name):
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(z.read(name))
            tmp = f.name
        try:
            return pdf_pages_file(tmp)
        finally:
            os.unlink(tmp)
    except Exception:
        return None


def loose_merged(zip_path):
    """merged_*.pdf that sits beside the zip instead of inside it (packs/<s>/ch<C>/p<P>/)."""
    m = re.match(r"(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$", os.path.basename(zip_path), re.I)
    if not m:
        return []
    d = os.path.join(os.path.dirname(zip_path), m.group(1),
                     "ch%d" % int(m.group(2)), "p%d" % int(m.group(3)))
    return sorted(glob.glob(os.path.join(d, "merged_*.pdf"))) if os.path.isdir(d) else []


def check(zip_path):
    z = zipfile.ZipFile(zip_path)
    infos = z.infolist()
    lessons = [i for i in infos if re.match(r"Lessons/.*(?<![A-Za-z0-9])L0*(\d+)[^/]*\.pdf$", i.filename, re.I)]
    merged = [i for i in infos if re.match(r"merged_.*\.pdf$", i.filename, re.I)]
    if not lessons:
        return "skip"  # a pack without individual lessons has nothing to compare
    if not merged:
        # A pack can keep its merged beside the zip (packs/<s>/ch<C>/p<P>/merged_*.pdf) so the
        # zip stays under the 25 MiB asset limit. When it does, the merged is proved by CONTENT:
        # its page count must equal the pages of the lessons the zip carries.
        loose = loose_merged(zip_path)
        if not loose:
            return "%s: has %d lesson PDFs but no merged PDF" % (zip_path, len(lessons))
        problems = []
        for path in loose:
            # A pack can carry both languages, so a merged is compared with the lessons in its
            # own language; with no such subset it is compared with every lesson.
            lang = "ar" if re.search(r"_ar", os.path.basename(path), re.I) else "en"
            subset = [i for i in lessons if re.search(r"_%s\.pdf$" % lang, i.filename, re.I)] or lessons
            lp = [pdf_pages_zip(z, i.filename) for i in subset]
            total = sum(lp) if all(x is not None for x in lp) else None
            pg = pdf_pages_file(path)
            if pg is None:
                problems.append("%s: %s beside the zip has no readable page count"
                                % (zip_path, os.path.basename(path)))
            elif total is not None and pg != total:
                problems.append("%s: %s beside the zip has %d pages, its %d %s lessons have %d"
                                % (zip_path, os.path.basename(path), pg, len(subset), lang.upper(), total))
        return "; ".join(problems) if problems else ""
    problems = []
    merged = sorted(merged, key=lambda i: (0 if i.filename.lower() == "merged_en.pdf" else 1))
    # Freshness is read from CONTENT dates, never from zip entry timestamps: an entry time
    # is metadata anyone can set, so a gate that reads it measures the zip, not the merged.
    # The packager records merged_built / lessons_built in the pack's manifest.json; when
    # those are absent we fall back to the PDFs' own internal dates, and when even those are
    # missing the pack is reported as unverifiable instead of silently passing.
    mb, lb = manifest_dates(z)
    for m in merged:
        if mb and lb:
            if str(mb) < str(lb):
                problems.append("%s: %s content date %s is older than the lessons' %s (manifest)"
                                % (zip_path, m.filename, mb, lb))
        else:
            md = pdf_date(z, m.filename)
            ld = max([pdf_date(z, i.filename) or "" for i in lessons] or [""])
            if md and ld:
                if md < ld:
                    problems.append("%s: %s PDF date %s is older than the lessons' %s"
                                    % (zip_path, m.filename, md, ld))
            else:
                UNVERIFIED.append(zip_path)
        n = cover_count(z, m.filename)
        if n is not None and n != len(lessons):
            problems.append("%s: %s cover says %d lessons, the pack carries %d"
                            % (zip_path, m.filename, n, len(lessons)))
    return "; ".join(problems) if problems else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packs", required=True, action="append",
                    help="a pack directory; repeat it to cover paid-packs/ as well")
    ap.add_argument("--zip", action="append", default=[], help="check only these zips (repeatable)")
    a = ap.parse_args()
    paths = a.zip or sorted(p for d in a.packs
                            for p in glob.glob(os.path.join(d, "*-ch*-p*.zip"))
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
    if UNVERIFIED:
        print("merged check: %d pack(s) carry no content date to compare (no manifest "
              "merged_built/lessons_built and no PDF date) - freshness unverified there"
              % len(set(UNVERIFIED)))
    if bad:
        print("A part page shows the merged PDF. Regenerate merged_EN / merged_AR_EN before publishing.")
        return 1
    print("merged check OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
