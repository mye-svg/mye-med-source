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
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from index.guard import require_index_write
import glob
import hashlib
import zipfile
import json
import os
import re
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_new_parts import lessons_sig  # noqa: E402

import pymupdf  # noqa: E402

PACK_RE = re.compile(r"^(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$")

# Below this many pages per lesson, a part's lesson files are stubs, not lessons.
STUB_AVG_PAGES = 2.0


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


def split_part_file(f, part):
    """(zip path or "", loose path or "", member name) for a content-index 'file' value.

    A part whose subject has no loose lesson folder records its document as a zip member:
        packs/<subj>-ch<c>-p<p>.zip::merged_EN.pdf
    A part with a loose tree records the loose path, as before. The record says where the
    document actually is; it does not invent a folder that does not exist.
    """
    f = f or ""
    if "::" in f:
        zp, member = f.split("::", 1)
        return zp, "", (member or "merged_EN.pdf")
    tail = f.split("/p%s/" % part)[-1]
    return "", f, (tail or "merged_EN.pdf")


def merged_target(parts, subj, ch, part):
    """The file the part route serves for this part's EN document."""
    rec = parts.get("%s/%s/%s/EN" % (subj, ch, part)) or {}
    _zp, _loose, member = split_part_file(rec.get("file"), part)
    return member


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
            # An "en" field that names an _AR.pdf is a corrupt manifest, not an English member:
            # hist ch3 p1 and ch4 p1 list AR files as their English lessons, and trusting that
            # put Arabic pages inside an English part document.
            if n and n in names and n.lower().endswith("_en.pdf"):
                order.append(n)
    except Exception:
        order = []
    # A lesson member is one whose filename carries a lesson number: 1_Explanation_EN and
    # 7b_References_EN are part furniture, not lessons, and must not be merged as if they were.
    on_disk = sorted(n for n in names
                     if re.search(r"(^|/)(Lessons/)?.*_EN\.pdf$", n, re.I)
                     and re.search(r"(?:^|[_-])L\d+", os.path.basename(n), re.I))
    if not order:
        return on_disk
    # lessons.json is an ORDER, not the membership list. On 15 Dec 2026 phys ch2 p1's merged was two
    # lessons short because lessons.json did not list L11 and L14: the merge took its member list from
    # the manifest and silently dropped files sitting in the same zip. A lesson file that exists is
    # part of the part, whatever the index says.
    missing = [n for n in on_disk if n not in order]
    if missing:
        print("MERGE MEMBER ADDED (not in lessons.json): %s"
              % ", ".join(os.path.basename(n) for n in missing[:8]))
        order = order + missing
    return one_per_lesson(zf, order)


LESSON_NO = re.compile(r"(?:^|[_-])L(\d+)", re.I)


def _created(zf, name):
    """The PDF's own creation date, so a duplicate is settled by the file, not by its name."""
    try:
        d = pymupdf.open(stream=zf.read(name), filetype="pdf")
        c = (d.metadata or {}).get("creationDate") or ""
        d.close()
        return c
    except Exception:
        return ""


def one_per_lesson(zf, names):
    """One member per lesson number.

    Eight packs (hist ch4 p2/p3, micro ch1-ch6) ship the same sixteen lessons twice: an older
    Microbiology_ChN_PartM_LNN_EN.pdf family created 25 Nov 2026 and a newer LNN_..._EN.pdf
    family created 3 Dec 2026 that lessons.json names. Merging membership from disk without
    this check put both copies in the document and doubled it - micro ch1 p1 went 35 pages to
    81. The newer file wins, the manifest's own choice breaks a tie, and every skip is printed
    so a duplicate can never disappear quietly.
    """
    groups = {}
    order = []
    for n in names:
        if not n.lower().endswith("_en.pdf"):
            continue
        m = LESSON_NO.search(os.path.basename(n))
        if not m:
            order.append(n)
            continue
        k = int(m.group(1))
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(n)
    listed = set()
    try:
        for e in json.loads(zf.read("lessons.json")):
            if isinstance(e, dict) and str(e.get("en") or "").lower().endswith("_en.pdf"):
                listed.add(e["en"])
    except Exception:
        pass
    out = []
    for item in order:
        if isinstance(item, str):
            out.append(item)
            continue
        cands = groups[item]
        if len(cands) == 1:
            out.append(cands[0])
            continue
        best = sorted(cands, key=lambda n: (_created(zf, n), n in listed,
                                           bool(re.match(r"L\d+_", os.path.basename(n), re.I)),
                                           os.path.basename(n)), reverse=True)[0]
        out.append(best)
        print("MERGE DUPLICATE LESSON %d: kept %s (created %s), skipped %s"
              % (item, os.path.basename(best), _created(zf, best) or "?",
                 ", ".join(os.path.basename(n) for n in cands if n != best)))
    return out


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


def stamp_pack_provenance(zpath, target, n_lessons, pages_n, why):
    """Say on the pack itself that its part document was rebuilt from lessons, and when.

    A rebuilt merged document contains our own delivered lesson text, so a lane that seeds a
    census from a downloaded pack is measuring the lesson against itself - one reported 2,937
    shared eight-word runs, which was the whole lesson mirrored. Nothing on the file said the
    document was a rebuild. This writes that fact into manifest.json, where a reader finds the
    pack's other provenance (merged_en_sha256, merged_en_restored_from).
    """
    try:
        with zipfile.ZipFile(zpath) as zf:
            raw = zf.read('manifest.json') if 'manifest.json' in zf.namelist() else None
        m = json.loads(raw) if raw else {}
        m['merged_rebuilt'] = {'from_lessons': n_lessons, 'pages': pages_n, 'reason': why,
                               'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'by': 'merge_lessons'}
        replace_entry(zpath, 'manifest.json', json.dumps(m, ensure_ascii=False, indent=1).encode())
    except Exception as e:
        print('PROVENANCE NOT RECORDED: %s (%s)' % (os.path.basename(zpath), e))


def sync_loose(tree, subj, ch, part, zpath, target="merged_EN.pdf"):
    """Keep the loose copy of the part document the same bytes as the zip member.

    15 Dec 2026: 22 of the 494 parts with a loose tree carried a loose merged_EN.pdf shorter
    than their own lessons - metab/1/1 was 36 pages against 550 - while /pf served the whole
    zip member. The loose file is a second copy that nothing rebuilt: content-index.json names
    it in all 1,503 partpdfs entries and it is fetchable at its static path, so it goes stale in
    public exactly as 1_Explanation_EN.pdf did. A merge now updates it too.
    """
    loose = os.path.join(tree, "packs", subj, "ch%s" % ch, "p%s" % part, target)
    if not os.path.isfile(loose):
        return None
    try:
        with zipfile.ZipFile(zpath) as zf:
            data = zf.read(target)
    except Exception:
        return None
    try:
        old = os.path.getsize(loose)
        if old == len(data):
            with open(loose, "rb") as f:
                if f.read() == data:
                    return "same"
        with open(loose, "wb") as f:
            f.write(data)
        return "written:%d->%d" % (old, len(data))
    except Exception as e:
        return "error:%s" % e


def part_title(tree, subj, ch, part):
    try:
        with open(os.path.join(tree, "packs", "index", subj + ".json"), encoding="utf-8") as f:
            idx = json.load(f)
        pp = ((idx.get("chapters") or {}).get(str(ch)) or {}).get("parts") or {}
        return ((pp.get(str(part)) or {}).get("part_en") or "")
    except Exception:
        return ""


def write_index_pages(tree, subj, ch, part, n, target="merged_EN.pdf"):
    """State the page count this part's merged EN document really has.

    Creates the entry when the part has none - a part new to the tree used to reach
    check_new_parts with no record at all and blocked the publish, which made every new
    part a hand-written entry. This is the component that has just built the document, so
    it is the one that knows the count and the target. The file value names where the
    document actually is: the loose path when the subject has a loose tree, otherwise the
    zip member.
    """
    p = os.path.join(tree, "content-index.json")
    try:
        with open(p, encoding="utf-8") as f:
            ci = json.load(f)
    except Exception:
        return None
    parts = ci.get("partpdfs")
    if parts is None:
        return None
    key = "%s/%s/%s/EN" % (subj, ch, part)
    rec = parts.get(key)
    if rec is None:
        loose = "packs/%s/ch%s/p%s/%s" % (subj, ch, part, target)
        zrel = ""
        for d in ("packs", "paid-packs"):
            cand = "%s/%s-ch%s-p%s.zip" % (d, subj, ch, part)
            if os.path.isfile(os.path.join(tree, cand)):
                zrel = cand
                break
        if os.path.isfile(os.path.join(tree, loose)):
            where = loose
        elif zrel:
            where = zrel + "::" + target
        else:
            return None
        rec = {"file": where, "pages": n, "part_en": part_title(tree, subj, ch, part), "part_ar": ""}
        parts[key] = rec
        require_index_write("merge_lessons.py", p)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(ci, f, ensure_ascii=False, separators=(",", ":"))
        return "created"
    was = rec.get("pages")
    rec["pages"] = n
    # A record that names a document which is no longer there is the catalogue lying about what
    # a student can open. The 16 Dec msk ch1 p2 repack rebuilt that pack from its 18 EN lesson
    # members and dropped merged_EN.pdf, and this entry went on naming
    # packs/msk/ch1/p2/merged_EN.pdf with 479 pages - a document that had not existed since the
    # repack, while 479 was really the sum of the members. Verify the named file still resolves
    # before keeping it; when it does not, say there is no single document and keep the count
    # with its source, rather than deleting the row and losing the number.
    named = rec.get("file") or ""
    ok = False
    if named:
        if "::" in named:
            zp, member = named.split("::", 1)
            try:
                with zipfile.ZipFile(os.path.join(tree, zp)) as z:
                    ok = member in z.namelist()
            except Exception:
                ok = False
        else:
            ok = os.path.isfile(os.path.join(tree, named))
    if not ok:
        rec["file"] = ""
        rec["pages_source"] = "sum of the lesson members (the part carries no single document)"
        rec.setdefault("reason", "the document this entry named is no longer in the tree")
    require_index_write("merge_lessons.py", p)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(ci, f, ensure_ascii=False, separators=(",", ":"))
    return was


def merged_sig(pack):
    """Hash of the pack's merged document, or '' when it carries none."""
    try:
        with zipfile.ZipFile(pack) as z:
            if "merged_EN.pdf" in z.namelist():
                return hashlib.sha256(z.read("merged_EN.pdf")).hexdigest()
    except Exception:
        pass
    return ""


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
    merged = base.get("merged") or {}
    out = {}
    for p in zips:
        rel = os.path.relpath(p, tree).replace(os.sep, "/")
        if rel not in published:
            out[p] = "new"
        elif sigs.get(rel) and sigs.get(rel) != lessons_sig(p):
            out[p] = "lessons-changed"
        elif merged.get(rel) and merged.get(rel) != merged_sig(p):
            out[p] = "merged-changed"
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
    # 16 Dec 2026: the Lessons/ signature cannot see a change to the merged document itself, so
    # a part whose merge was regenerated from unchanged lessons looked untouched and the
    # served-size gate refused it. This map records the merged document's own hash beside the
    # lesson signature; a part whose merge changed is then exempted from the byte comparison
    # exactly like a part whose lessons changed, which is what it is. A manifest without this
    # key (everything recorded before today) exempts nothing, so no old part is widened.
    # Whether each pack carries its own sources, so the carrier index has a denominator it can
    # report instead of a bare count that reads as a map of the library.
    base["sources"] = {}
    for p in zips:
        rel = os.path.relpath(p, tree).replace(os.sep, "/")
        try:
            with zipfile.ZipFile(p) as z:
                names = {os.path.basename(n).lower() for n in z.namelist()}
            base["sources"][rel] = bool(names & {"sources.json", "resources.json"})
        except Exception:
            base["sources"][rel] = False
    base["merged"] = {}
    for p in zips:
        rel = os.path.relpath(p, tree).replace(os.sep, "/")
        sig = merged_sig(p)
        if sig:
            base["merged"][rel] = sig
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
            # A part whose lesson FILES are stubs rebuilds to a stub document that equals
            # its rows perfectly and is still a loss: twenty parts were rebuilt this way on
            # 13 Dec 2026, replacing real documents with one-page-per-lesson stubs. The
            # average pages per lesson is the cheapest signal that the lessons are not
            # written yet, so a pack like that is left alone and named instead of rebuilt.
            avg = (want / len(names)) if names else 0
            if avg < STUB_AVG_PAGES:
                per = ", ".join("%s=%d" % (n.split("/")[-1], max(pages(zf.read(n)), 0)) for n in names)
                if was:
                    print("MERGE REFUSED: %s %s - its %d lesson(s) average %.1f pages, so the "
                          "lessons are stubs; the existing %d-page document is kept. Per lesson: %s"
                          % (os.path.basename(zpath), target, len(names), avg, was, per))
                    continue
                print("MERGE REFUSED: %s %s - its %d lesson(s) average %.1f pages and there is no "
                      "existing document to keep. Per lesson: %s"
                      % (os.path.basename(zpath), target, len(names), avg, per))
                bad += 1
                continue
            if was == want and why != "declared":
                print("MERGE OK (already whole): %s %s %d pages = %d lesson pages"
                      % (os.path.basename(zpath), target, was, want))
                # A part whose document is already whole still needs its content-index entry,
                # and a part new to the tree has none. Record it here too, so the deploy never
                # depends on a merge having happened for the entry to exist.
                if not a.dry:
                    made = write_index_pages(tree, subj, ch, part, want, target)
                    if made == "created":
                        print("INDEX: %s/%s/%s/EN entry CREATED, %d pages" % (subj, ch, part, want))
                    lo = sync_loose(tree, subj, ch, part, zpath, target)
                    if lo and lo.startswith("written"):
                        print("LOOSE SYNCED: %s/%s/%s %s" % (subj, ch, part, lo))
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
                    stamp_pack_provenance(zpath, target, len(names), got, why)
                    # 1_Explanation_EN.pdf is a byte-identical twin of merged_EN in SOME packs
                    # (pgclinicalinfectiousdiseases ch5 p3: 290 pages, same text page for page), and
                    # in those it could only ever lag the merge. But in others it is a document in
                    # its own right - msk ch1 p1 carries an 82,270 B five-page explanation built from
                    # its own 18 lesson titles - and writing the merge over it replaced a document
                    # students read with a second copy of the part. 19 Dec 2026: the sync is now
                    # conditional on the pair already being identical, so a twin stays in step and a
                    # real explanation is never touched.
                    expname = next((e.filename for e in zf.infolist()
                                    if e.filename.split("/")[-1] == "1_Explanation_EN.pdf"), None)
                    if expname:
                        try:
                            old_merged = zf.read(target)
                            was_twin = zf.read(expname) == old_merged
                        except Exception:
                            was_twin = False
                        if was_twin:
                            replace_entry(zpath, expname, data)
                            print("EXPLANATION SYNCED: %s was already a copy of %s, kept in step"
                                  % (os.path.basename(zpath), target))
                        else:
                            print("EXPLANATION LEFT ALONE: %s carries its own document, not a copy "
                                  "of %s" % (os.path.basename(zpath), target))
        if not a.dry:
            was_pages = write_index_pages(tree, subj, ch, part, want, target)
            lo = sync_loose(tree, subj, ch, part, zpath, target)
            if lo and lo.startswith("written"):
                print("LOOSE SYNCED: %s/%s/%s %s" % (subj, ch, part, lo))
            print("INDEX: %s/%s/%s/EN pages %s -> %d" % (subj, ch, part, was_pages, want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
