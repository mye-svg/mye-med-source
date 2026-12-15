#!/usr/bin/env python3
"""Refuse a CHANGED part whose merged reader is smaller than the lesson members it ships.

The rule, and the clause that makes it usable: a part is judged only when its Lessons/ content
changed in this deploy. Every part already on the debt list is reported as a count and does not
stop the deploy, because refusing 104 parts for a defect this deploy did not cause would get the
gate bypassed within a day. A part that gained members without being re-merged is exactly what
this catches, which is the way that list grows.

Compared against the members in the same zip, never against an expected size, so a part that is
genuinely short is not an offender.

usage: check_merged_size.py --tree /tmp/msk22 --manifest /tmp/mye/published-manifest.json [--declared subj/ch/p]
"""
import argparse
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge_lessons  # noqa: E402
import pymupdf  # noqa: E402


def pages(data):
    d = pymupdf.open(stream=data, filetype="pdf")
    n = d.page_count
    d.close()
    return n


def merged_and_members(pack):
    """(merged pages or None, member pages, member count) for one pack."""
    merged = None
    total = 0
    count = 0
    seen = set()
    with zipfile.ZipFile(pack) as z:
        for i in z.infolist():
            name = i.filename
            if not name.lower().endswith(".pdf"):
                continue
            base = os.path.basename(name).lower()
            key = (i.CRC, i.compress_size)
            if base == "merged_en.pdf":
                try:
                    merged = pages(z.read(name))
                except Exception:
                    merged = None
                continue
            if "/lessons/" in name.lower() or base.startswith("l"):
                if key in seen:
                    continue
                seen.add(key)
                try:
                    total += pages(z.read(name))
                    count += 1
                except Exception:
                    pass
    return merged, total, count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", default="/tmp/mye/published-manifest.json")
    ap.add_argument("--declared", action="append", default=[])
    a = ap.parse_args()

    changed = merge_lessons.changed_packs(a.tree, a.manifest, a.declared)
    bad = []
    for pack, why in sorted(changed.items()):
        merged, members, n = merged_and_members(pack)
        rel = os.path.relpath(pack, a.tree)
        if n == 0:
            continue
        if merged is None:
            bad.append((rel, why, "no merged_EN.pdf", members, n))
        elif merged < members:
            bad.append((rel, why, "%d merged pages" % merged, members, n))

    # The standing debt, counted so it stays visible without stopping work.
    debt = 0
    for pack in merge_lessons.changed_packs(a.tree, None, []):
        pass  # changed_packs with no manifest lists everything as new; not used for debt
    import glob
    import re
    for pack in sorted(glob.glob(os.path.join(a.tree, "packs", "*-ch*-p*.zip"))):
        if re.search(r"-[0-9a-f]{8}\.zip$", pack):
            continue
        if pack in changed:
            continue
        try:
            merged, members, n = merged_and_members(pack)
        except Exception:
            continue
        if n and (merged is None or merged < members):
            debt += 1

    if bad:
        print("PUBLISH REFUSED: %d changed part(s) ship a merged reader smaller than their lessons"
              % len(bad))
        for rel, why, what, members, n in bad:
            print("  %-40s %-16s %s, members %d pages in %d lesson(s)"
                  % (rel, why, what, members, n))
        print("  fix: re-merge from the members the zip already carries (merge_lessons.py), "
              "or say why a member legitimately adds a page the merge cannot carry")
        print("  untouched debt NOT counted against this deploy: %d part(s)" % debt)
        return 1
    print("MERGED SIZE OK: every changed part's merged reader covers its own lesson members "
          "(untouched debt: %d part(s), reported not enforced)" % debt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
