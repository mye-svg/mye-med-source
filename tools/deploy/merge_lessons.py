#!/usr/bin/env python3
"""A pack whose lessons changed gets its merged document rebuilt from those lessons.

The part page serves one merged PDF, not the lessons. On 13 Dec 2026 anat ch4 p1 was
rebuilt twice (L03 26 pages, L04 31) and all three merged documents in the pack stayed
byte-identical: the part route went on serving a 128-page document while the lessons
totalled 218. Nothing in the deploy looked wrong, because the lesson files and the rows
that point at them were all correct.

So the merge is done here, by the deploy, for every pack whose Lessons/ content changed in
this deploy - not asked of the lane that produced the lessons, because a lane that forgets
is the failure mode. The gate in check_new_parts.py then refuses a changed pack whose
merged EN document is more than three pages off the sum of its lessons, and whose
content-index partpdfs entry does not state the page count the document actually has.

    # rebuild the merged document for every pack this deploy changes
    tools/deploy/merge_lessons.py --tree /tmp/msk22 --manifest /tmp/mye/published-manifest.json --auto
    # or name the parts (subject/ch/part, comma separated)
    tools/deploy/merge_lessons.py --tree /tmp/msk22 --parts anat/4/1

    # after a successful deploy: record which Lessons/ content is now published
    tools/deploy/merge_lessons.py --tree /tmp/msk22 --manifest ... --record-packs

Only the document the part route serves is rebuilt. Every other file in the pack - the AR
merged, the older EN merged documents, the bank, the lessons themselves - is left exactly
as it is, and nothing is deleted.
"""
import argparse
import glob
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_new_parts import lessons_sig  # noqa: E402

import pymupdf  # noqa: E402

PACK_RE = re.compile(r"^([a-z]+)-ch(\d+)-p(\d+)\.zip$")


def part_of(zpath):
    m = PACK_RE.match(os.path.basename(zpath))
    return (m.group(1), m.group(2), m.group(3)) if m else None


def pack_path(tree, subj, ch, part):
    """A pack lives under packs/ when it is free and under paid-packs/ once it is paid."""
    for d in ("packs", "paid-packs"):
        p = os.path.join(tree, d, "%s-ch%s-p%s.zip" % (subj, ch, part))
        if os.path.isfile(p):
            return p
    return None


def index_parts(tree):
    p = os.path.join(tree, "content-index.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f).get("partpdfs") or {}
    except Exception:
        return {}


def merged_target(parts, subj, ch, part):
    """The file the part route serves for this part's EN document."""
    rec = parts.get("%s/%s/%s/EN" % (subj, ch, part)) or {}
    f = rec.get("file") or ""
    if f:
        tail = f.split("/p%s/" % part)[-1]
        if tail:
            return tail
    return "merged_EN.pdf"


def pages(b):
    try:
        d = pymupdf.open(stream=b, filetype="pdf")
        n = d.page_count
        d.close()
        return n
    except Exception:
        return -1


def en_lessons(zf):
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


def merge_pdfs(zf, names):
    out = pymupdf.open()
    for n in names:
        src = pymupdf.open(stream=zf.read(n), filetype="pdf")
        out.insert_pdf(src)
        src.close()
    data = out.tobytes(garbage=3, deflate=True)
    out.close()
    return data


def replace_entry(zpath, name, data):
    """Rewrite one entry of the zip; every other entry keeps its bytes and its order."""
    tmp = zpath + ".merge-tmp"
    with zipfile.ZipFile(zpath) as zi, zipfile.ZipFile(tmp, "w") as zo:
        seen = False
        for info in zi.infolist():
            body = data if info.filename == name else zi.read(info.filename)
            if info.filename == name:
                seen = True
                info.file_size = len(body)
                info.CRC = 0
            zo.writestr(info, body)
        if not seen:
            zo.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    os.replace(tmp, zpath)


def write_index_pages(tree, subj, ch, part, n):
    p = os.path.join(tree, "content-index.json")
    try:
        with open(p, encoding="utf-8") as f:
            ci = json.load(f)
    except Exception:
        return None
    rec = (ci.get("partpdfs") or {}).get("%s/%s/%s/EN" % (subj, ch, part))
    if rec is None:
        return None
    was = rec.get("pages")
    rec["pages"] = n
    with open(p, "w", encoding="utf-8") as f:
        json.dump(ci, f, ensure_ascii=False, separators=(",", ":"))
    return was


def changed_packs(tree, manifest, declared):
    """New packs, the parts the publisher declared, and any pack whose Lessons/ content
    differs from what the manifest says is published."""
    zips = [p for p in sorted(glob.glob(os.path.join(tree, "packs", "*-ch*-p*.zip")))
            if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    base = {}
    if manifest and os.path.isfile(manifest):
        with open(manifest, encoding="utf-8") as f:
            base = json.load(f) or {}
    published = set(base.get("files") or [])
    sigs = base.get("packs") or {}
    out = {}
    for p in zips:
        rel = os.path.relpath(p, tree).replace(os.sep, "/")
        if rel not in published:
            out[p] = "new"
        elif sigs.get(rel) and sigs.get(rel) != lessons_sig(p):
            out[p] = "lessons-changed"
    for d in declared:
        bits = d.split("/")
        if len(bits) != 3:
            print("DECLARED PART IGNORED (want subject/ch/part): %s" % d)
            continue
        p = pack_path(tree, bits[0], bits[1], bits[2])
        if not p:
            print("DECLARED PART NOT FOUND: %s/%s/%s" % (bits[0], bits[1], bits[2]))
            continue
        out.setdefault(p, "declared")
    return out


def record_packs(tree, manifest):
    zips = [p for p in sorted(glob.glob(os.path.join(tree, "packs", "*-ch*-p*.zip")))
            if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    base = {}
    if os.path.isfile(manifest):
        with open(manifest, encoding="utf-8") as f:
            base = json.load(f) or {}
    base["packs"] = {os.path.relpath(p, tree).replace(os.sep, "/"): lessons_sig(p) for p in zips}
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump(base, f, separators=(",", ":"))
    print("RECORDED: Lessons/ signature for %d packs" % len(base["packs"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", default="/tmp/mye/published-manifest.json")
    ap.add_argument("--parts", default="", help="subject/ch/part, comma separated")
    ap.add_argument("--auto", action="store_true",
                    help="rebuild every pack whose Lessons/ content changed in this tree")
    ap.add_argument("--record-packs", action="store_true",
                    help="after a successful deploy, record the published Lessons/ signatures")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree)
    if a.record_packs:
        record_packs(tree, a.manifest)
        return 0
    declared = [x.strip() for x in a.parts.split(",") if x.strip()]
    # pages_deploy.sh conveys the publisher's rebuilt parts through the environment.
    declared += [x.strip() for x in (os.environ.get("MYE_REBUILT_PARTS") or "").split(",") if x.strip()]
    if a.auto:
        targets = changed_packs(tree, a.manifest, declared)
    else:
        targets = {}
        for d in declared:
            bits = d.split("/")
            if len(bits) != 3:
                print("DECLARED PART IGNORED (want subject/ch/part): %s" % d)
                continue
            p = pack_path(tree, bits[0], bits[1], bits[2])
            if not p:
                print("DECLARED PART NOT FOUND: %s/%s/%s" % (bits[0], bits[1], bits[2]))
                continue
            targets[p] = "declared"
    if not targets:
        print("MERGE: no pack changed in this tree, nothing to rebuild")
        return 0
    parts = index_parts(tree)
    bad = 0
    for zpath in sorted(targets):
        why = targets[zpath]
        bits = part_of(zpath)
        if not bits:
            continue
        subj, ch, part = bits
        target = merged_target(parts, subj, ch, part)
        with zipfile.ZipFile(zpath) as zf:
            names = en_lessons(zf)
            if not names:
                print("MERGE SKIP: %s carries no EN lessons" % os.path.basename(zpath))
                continue
            want = sum(max(pages(zf.read(n)), 0) for n in names)
            try:
                was = pages(zf.read(target))
            except KeyError:
                was = 0
            # A declared rebuild is rebuilt even when the page count matches: a lesson replaced
            # by a corrected file of the same length leaves a part document that has the right
            # number of pages and the wrong content, which no size check can see.
            if was == want and why != "declared":
                print("MERGE OK (already whole): %s %s %d pages = %d lesson pages"
                      % (os.path.basename(zpath), target, was, want))
            else:
                if a.dry:
                    print("MERGE WOULD REBUILD: %s %s %d -> %d pages (%s, %d lessons)"
                          % (os.path.basename(zpath), target, was, want, why, len(names)))
                else:
                    data = merge_pdfs(zf, names)
                    got = pages(data)
                    if got != want:
                        print("MERGE FAILED: %s %s came out %d pages, lessons are %d - not written"
                              % (os.path.basename(zpath), target, got, want))
                        bad += 1
                        continue
                    replace_entry(zpath, target, data)
                    print("MERGED: %s %s %d -> %d pages (%s, %d lessons)"
                          % (os.path.basename(zpath), target, was, got, why, len(names)))
        if not a.dry:
            was_pages = write_index_pages(tree, subj, ch, part, want)
            print("INDEX: %s/%s/%s/EN pages %s -> %d" % (subj, ch, part, was_pages, want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
