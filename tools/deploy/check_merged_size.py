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
import json
import os
import re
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


def referenced_members(tree, pack):
    """The member names the index rows for this part actually name, or None if unknown.

    16 Dec 2026: this gate counted every pdf it found in the zip, so a pack carrying a spare -
    a second generation of the same lessons at the pack root - was refused for shipping a
    "merge smaller than its lessons" when its merge was exactly the sum of the lessons its rows
    name. pgclinicalinfectiousdiseases ch5 p3 was that case: six members under Lessons/ (291 pp,
    referenced) and six more at the root (277 pp, referenced by nothing, and the generation the
    old 277-page merge had been built from). A gate that counts files rather than referenced
    files refuses a correct merge the moment a pack carries a spare, and it hides the spare
    while doing it. Unknown (no index row, unreadable index) falls back to the old behaviour.
    """
    m = re.match(r"^(.*)-ch(\d+)-p(\d+)\.zip$", os.path.basename(pack))
    if not m:
        return None
    sid, ch, pn = m.group(1), str(int(m.group(2))), str(int(m.group(3)))
    path = os.path.join(tree, "packs", "index", sid + ".json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        rows = (((doc.get("chapters") or {}).get(ch) or {}).get("parts") or {}).get(pn) or {}
        names = {str(r.get("en") or "") for r in (rows.get("lessons") or []) if isinstance(r, dict)}
        names.discard("")
        return names or None
    except Exception:
        return None


def loose_merged(tree, pack):
    """The merged document in the loose part folder, which the /pf/ door serves first.

    16 Dec 2026: community-ch3-p3 and surg-ch1-p1 were counted as debt because their pack
    carries no merged_EN.pdf while /packs/<subj>/ch<C>/p<P>/merged_EN.pdf serves one -
    15,260,354 and 14,596,806 bytes, measured live. A gate that reports a missing document that
    exists one directory away is the same precedence fault as the two-homes problem: it must
    look where the route looks. Zip second, folder first, as staticTry and check_merged_identity
    both already do.
    """
    m = re.match(r"^(.*)-ch(\d+)-p(\d+)\.zip$", os.path.basename(pack))
    if not m:
        return None
    base = os.path.join(os.path.dirname(pack), m.group(1), "ch%s" % m.group(2),
                        "p%s" % m.group(3), "merged_EN.pdf")
    return base if os.path.isfile(base) else None


def merged_and_members(pack, refs=None, tree=None):
    """(merged pages or None, member pages, member count) for one pack."""
    merged = None
    if tree:
        lm = loose_merged(tree, pack)
        if lm:
            try:
                merged = pages(open(lm, "rb").read())
            except Exception:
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
            if refs is not None and name not in refs and base != "merged_en.pdf":
                continue
            if base == "merged_en.pdf":
                try:
                    merged = pages(z.read(name))
                except Exception:
                    merged = None
                continue
            if refs is not None or "/lessons/" in name.lower() or base.startswith("l"):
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
        merged, members, n = merged_and_members(pack, referenced_members(a.tree, pack), a.tree)
        rel = os.path.relpath(pack, a.tree)
        if n == 0:
            continue
        if merged is None:
            bad.append((rel, why, "no merged_EN.pdf", members, n))
        elif merged < members:
            bad.append((rel, why, "%d merged pages" % merged, members, n))

    # The standing debt, counted so it stays visible without stopping work - and broken down,
    # because "untouched debt: 13" tells the reader nothing and 13 looked alarming until it was
    # counted out: eleven were stub parts whose merge is a contents page over one-page stubs (the
    # benign class this gate's own docstring names) and two were packs whose merged document sits
    # in the loose folder. A count that does not say what it is made of is read as a fault.
    debt = 0
    debt_missing, debt_stub, debt_short = [], [], []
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
            merged, members, n = merged_and_members(pack, referenced_members(a.tree, pack), a.tree)
        except Exception:
            continue
        if n and (merged is None or merged < members):
            debt += 1
            if merged is None:
                debt_missing.append(os.path.basename(pack))
            elif members - merged <= 6:
                debt_stub.append(os.path.basename(pack))
            else:
                debt_short.append((os.path.basename(pack), merged, members))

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
    if debt:
        print("  debt breakdown: %d stub part(s) whose merge is a contents page over one-page "
              "stubs (benign - there is nothing behind the contents page until the lessons are "
              "built), %d part(s) with no merged document anywhere, %d part(s) genuinely short"
              % (len(debt_stub), len(debt_missing), len(debt_short)))
        for nm in debt_stub[:8]:
            print("    stub-merge      %s" % nm)
        for nm in debt_missing[:8]:
            print("    no merged doc   %s" % nm)
        for nm, m, mem in debt_short[:8]:
            print("    short merge     %s: merged %d pages, members %d" % (nm, m, mem))
    return 0


if __name__ == "__main__":
    sys.exit(main())
