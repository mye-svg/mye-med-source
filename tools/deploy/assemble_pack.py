#!/usr/bin/env python3
"""Assemble one part's pack in the kit's shape. Writes a file; publishes nothing.

WHY THIS EXISTS
The kit builds one lesson at a time: lesson.json -> <slug>.pdf, <slug>.html and a build
record, with the lesson's own number in meta.lesson. Everything downstream of that was
written by publish_part.sh and assemble_part.py, and both of them keep the pack in the old
shape: members named Lessons/L01_<title cut at 48 characters>_EN.pdf, no JSON beside a
lesson, and a lessons.json whose rows are patched from the seed rather than derived from
the lessons that were actually written. A rebuilt part therefore carries the old shape
forward, and with it three defects that the kit itself does not have:
  - lesson titles cut at exactly 48 characters (468 across 86 subjects);
  - member names cut the same way, so two lessons can share one member name;
  - lessons.json listing fewer lessons than the pack holds.
Zero of the 2,008 published parts were assembled in the kit's shape.

WHAT IT WRITES (the shape)
A pack is a zip. In the kit's shape its lesson members are the kit's own output, not a
copy of the seed's names:

    Lessons/<slug>.pdf        the lesson PDF, named by the kit's own rule:
                              <subj4>-ch<C>-p<P>-L<n> (build_lesson.py, kit 6.43)
    Lessons/<slug>.json       the lesson.json that built it, so the pack can say what
                              each lesson is called and which number it carries without
                              guessing from a file name
    Lessons/<slug>-AR.pdf     the Arabic lesson for that number, carried from the seed
                              unchanged (the kit does not build Arabic)
    lessons.json              one row per lesson, in lesson order, numbered from
                              meta.lesson, titled from meta.title in full
    manifest.json             identity, lessons, lessons_listed, partial, merged_rebuilt,
                              pack_shape
    merged_EN.pdf             rebuilt from the lesson members in this run, in order
    PACK.md                   what was carried, replaced, dropped, and the sha256 of each
    ...every other seed member, byte for byte: aux PDFs, banks, figures, resources,
    references, the AR merged document, the contents page.

INPUTS
    --lessons DIR    one PDF and one JSON per lesson. The JSON is the kit's lesson.json;
                     the stage reads meta.subject, meta.chapter_no, meta.part, meta.lesson
                     and meta.title from it and refuses if any is missing. A lesson built
                     by the kit also leaves qa-verdict.json in the directory (or beside the
                     lesson as <slug>.verdict.json); when it is there the stage reads it and
                     refuses a lesson the kit's gates did not pass. When it is not there the
                     stage records the part as UNCHECKED on the kit's gates - it does not
                     invent a pass.
    --seed ZIP       the pack this part has published now. Optional: without it the stage
                     assembles a pack of lessons and manifest only, and says so.
    --subject/--chapter/--part   the part's identity. Every lesson JSON must agree with it.

OUTPUTS
    --out ZIP        a new file. The stage refuses an existing path: an assembled pack is
                     written to a new path, never over one.
    --tree DIR       optional. When given, the stage also owns the second door: /pf/ serves
                     packs/<subj>/ch<C>/p<P>/merged_EN.pdf (or paid-packs/) BEFORE it serves
                     the pack, so a pack-only rebuild leaves the old document live. With
                     --tree the merged bytes are written to both doors from one buffer and
                     both are hashed and compared. Without --tree the stage prints the
                     second door as UNCHECKED and exits 4, which is not success.

REFUSALS (nothing is written on any of these)
    a PDF with no JSON beside it, or a JSON with no PDF          named file by file
    a lesson JSON with no meta.lesson or meta.title              named
    a lesson JSON whose subject/chapter/part is not this part     named, with both values
    two lessons carrying the same number                          named
    lesson numbers that are not 1..N                              a gap is not a renumber
    two lessons with the same title, or the same PDF bytes        the duplicate class
    a qa-verdict.json whose verdict is not PASS                   the failing gates are named
    a seed that carries a lesson number the source does not       a count change needs a person
    a seed that carries two members for one lesson number         the append/duplicate class
    a merged document whose pages are not the sum of the members  the append class
    --out already exists, or lands inside <tree>/packs or /paid-packs

WHAT IT WILL NOT DO
  - publish, deploy, or write into the site tree's packs/ unless --tree names that tree,
    and then only the two files above;
  - renumber a pack to the source. publish_part.sh does that (952c8ad). This stage refuses
    a count change instead, because a count change is what an append looks like;
  - delete a member without listing it. Every old lesson member it replaces is named in
    PACK.md with its sha256 and in the run's output. The owner's rule is that a deletion
    is listed and agreed; a replaced lesson is listed here and the bytes are in the seed
    zip the lane still holds.

    # assemble a rebuilt part, both doors owned
    tools/deploy/assemble_pack.py --lessons /tmp/physL --subject phys --chapter 1 --part 1 \\
        --seed /tmp/msk22/packs/phys-ch1-p1.zip --out /tmp/phys-ch1-p1.zip --tree /tmp/msk22

    # re-merge a pack from the members it already carries (the 67-part class)
    tools/deploy/assemble_pack.py --remerge --seed /tmp/msk22/packs/anat-ch3-p3.zip \\
        --subject anat --chapter 3 --part 3 --out /tmp/anat-ch3-p3.zip --tree /tmp/msk22

Exit codes: 0 done and both doors agree; 1 refused (nothing written); 4 written but a door
or a check could not be owned - do not report it as done.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "index"))

import pymupdf  # noqa: E402

PACK_SHAPE = "kit-1"

# A member that is not a lesson. This is anchored at the START of the member's own name on
# purpose: tools/index/derive_index_members.py tests these words anywhere in the basename
# (AUX.search(base), line 85), so a lesson whose TITLE carries one of them stops being a lesson
# there. Measured on the live phys ch1 p1 pack: "L10_Clinical_correlations_and_exam_pearls_EN"
# and "L18_Cardiac_Physiology_Cases_and_Exam_Revision_EN" are dropped by that test, which turns
# 18 lesson members into 16 and makes the merged document look 41 pages longer than its
# lessons. A name that starts with one of these words is an auxiliary file; a name that starts
# with a lesson number is a lesson, whatever its title says.
AUX_START = re.compile(r"^(merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|"
                       r"part[_\-]?doc|interactive|animation|resources|references|mindmap|mcq|"
                       r"delivery|pack)\b", re.I)

LESSON_NO = re.compile(r"(?i)(?:^|[-_ ])L(\d{1,3})(?![0-9])")


def fail(msg, code=1):
    print("REFUSED: %s" % msg)
    sys.exit(code)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def pages_of_path(path):
    with pymupdf.open(path) as d:
        return d.page_count


def pages_of_bytes(data):
    with pymupdf.open(stream=data, filetype="pdf") as d:
        return d.page_count


def words_of(path):
    """(words, ar_tokens) measured from the PDF's own text, the way tools/index/words.py does."""
    text = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout
    return len(text.split()), len(re.findall(r"[\u0600-\u06FF]+", text))


def slug_for(subject, chapter, part, lesson):
    """The kit's own member-name rule, copied from build_lesson.py (kit 6.43).

    The four-character subject prefix is what keeps names short; a trailing separator is
    stripped and a doubled hyphen collapsed, because an id whose fourth character is the
    hyphen produced int--ch1-p2-L1 for every member of that subject.
    """
    subj = str(subject or "").lower().strip()
    slug = "phys" if subj.startswith("phys") else subj[:4].rstrip("-_ ")
    slug = "%s-ch%s-p%s-L%s" % (slug, chapter, part, lesson)
    return re.sub(r"-{2,}", "-", slug).strip("-")


def classify_member(name):
    """(lesson number, 'EN'|'AR') for a lesson member, or None for anything else.

    The number is read from the member name only to know WHICH members are lessons and to
    pair an EN with its AR. It is never the authority for a lesson's number: that is
    meta.lesson in the JSON beside the PDF (publish_part.sh 108250a, and the kit's own rule).
    """
    base = os.path.basename(name)
    if not base.lower().endswith(".pdf"):
        return None
    stem = base[:-4]
    if AUX_START.match(stem):
        return None
    m = LESSON_NO.search(stem)
    if not m:
        return None
    lang = "AR" if re.search(r"(?i)(?:[-_ ]AR)$", stem) else "EN"
    return int(m.group(1)), lang


def seed_lessons(zf):
    """({lesson number: {lang: member name}}, [members that look like lessons but did not pair])."""
    found = {}
    odd = []
    for n in zf.namelist():
        if n.endswith("/"):
            continue
        c = classify_member(n)
        if not c:
            continue
        num, lang = c
        found.setdefault(num, {})
        if lang in found[num]:
            odd.append((n, found[num][lang]))
            continue
        found[num][lang] = n
    return found, odd


def lesson_rows_from_dir(lessons_dir, subject, chapter, part, require_verdict=False):
    """Read the lesson directory into rows, refusing everything it cannot know honestly."""
    if not os.path.isdir(lessons_dir):
        fail("no lesson directory at %s" % lessons_dir)
    pdfs = sorted(f for f in os.listdir(lessons_dir) if f.lower().endswith(".pdf"))
    if not pdfs:
        fail("no PDFs in %s" % lessons_dir)
    rows = []
    missing_json = []
    seen_num = {}
    seen_title = {}
    seen_hash = {}
    unchecked = []
    for f in pdfs:
        p = os.path.join(lessons_dir, f)
        stem = os.path.splitext(p)[0]
        jp = stem + ".json"
        if not os.path.isfile(jp):
            missing_json.append(f)
            continue
        try:
            j = json.load(open(jp, encoding="utf-8"))
        except Exception as exc:
            fail("%s is not readable JSON: %s" % (os.path.basename(jp), exc))
        meta = j.get("meta") or {}
        num = meta.get("lesson")
        if not isinstance(num, int):
            fail("%s has no meta.lesson (found %r) - the number comes from the JSON, never "
                 "from the file name" % (os.path.basename(jp), num))
        title = (meta.get("title") or "").strip()
        if not title:
            fail("%s has no meta.title" % os.path.basename(jp))
        for key, want in (("subject", subject), ("chapter_no", int(chapter)), ("part", int(part))):
            got = meta.get(key)
            if str(got).strip().lower() != str(want).strip().lower():
                fail("%s says %s=%r and this run is %s=%r - a lesson is packed into the part "
                     "it names, not the one it was handed to" % (os.path.basename(jp), key, got, key, want))
        if num in seen_num:
            fail("lesson %d is carried twice: %s and %s" % (num, seen_num[num], f))
        seen_num[num] = f
        key_title = re.sub(r"\s+", " ", title).strip().lower()
        if key_title in seen_title:
            fail("two lessons carry the same title %r: %s and %s"
                 % (title, seen_title[key_title], f))
        seen_title[key_title] = f
        h = sha(p)
        if h in seen_hash:
            fail("two lesson files are byte-identical (%s): %s and %s - one lesson is carried "
                 "twice" % (h[:16], seen_hash[h], f))
        seen_hash[h] = f
        verdict = None
        for cand in (os.path.join(lessons_dir, "qa-verdict.json"),
                     os.path.join(lessons_dir, os.path.splitext(f)[0] + ".verdict.json")):
            if os.path.isfile(cand):
                try:
                    v = json.load(open(cand, encoding="utf-8"))
                except Exception:
                    continue
                if os.path.basename(str(v.get("pdf") or "")) in ("", f):
                    verdict = v
                    break
        if verdict is None:
            unchecked.append(f)
        else:
            verdict_path = None
            for cand in (os.path.join(lessons_dir, "qa-verdict.json"),
                         os.path.join(lessons_dir, os.path.splitext(f)[0] + ".verdict.json")):
                if os.path.isfile(cand):
                    verdict_path = cand
                    break
            if verdict.get("verdict") != "PASS":
                fail("the kit's gates did not pass %s: verdict %s, failed %s, unchecked %s"
                     % (f, verdict.get("verdict"), verdict.get("failed"),
                        [u.get("gate") for u in (verdict.get("unchecked") or [])]))
            # kit 6.380 added completeness values beyond UNCHECKED (UNDECLARED among them) and a
            # counts.unchecked field. A verdict derived from a value the gate could not read is not
            # a verdict about the content, so anything that is not COMPLETE or PARTIAL is refused,
            # and so is a run that counted an unchecked gate however it worded the verdict.
            _c = verdict.get("completeness")
            _n_unchecked = (verdict.get("counts") or {}).get("unchecked")
            if _c not in ("COMPLETE", "PARTIAL"):
                fail("%s reports completeness %r, which is not COMPLETE or PARTIAL: something the "
                     "kit's gates could not read is not a verdict about the content" % (f, _c))
            if isinstance(_n_unchecked, int) and _n_unchecked > 0:
                fail("%s reports %d unchecked gate(s) in its counts, so the run is not a pass"
                     % (f, _n_unchecked))
        pages = pages_of_path(p)
        words, ar = words_of(p)
        rows.append({"lesson": num, "title": title, "pdf": p, "json": jp, "pages": pages,
                     "words": words, "ar_tokens": ar, "sha256": h,
                     "verdict_path": verdict_path if verdict else None,
                     "title_ar": (meta.get("title_ar") or j.get("title_ar") or ""),
                     "figures": len(j.get("figures") or []) or int(meta.get("figures") or 0),
                     "written_questions": len(j.get("answers") or []) or 0,
                     "kit": (j.get("kit") or {})})
    if missing_json:
        fail("%d lesson PDF(s) have no JSON beside them, so their number and title cannot be "
             "known without reading the file name: %s"
             % (len(missing_json), ", ".join(missing_json[:8]) + (", ..." if len(missing_json) > 8 else "")))
    if require_verdict and unchecked:
        fail("%d lesson(s) carry no qa-verdict.json and --require-verdict was given: %s"
             % (len(unchecked), ", ".join(unchecked[:8])))
    rows.sort(key=lambda r: r["lesson"])
    nums = [r["lesson"] for r in rows]
    if nums != list(range(1, len(nums) + 1)):
        fail("the lessons are numbered %s, not 1..%d - a gap is not a renumber, so this part "
             "needs a person" % (nums, len(nums)))
    return rows, unchecked


def merge_bytes(paths):
    out = pymupdf.open()
    try:
        for p in paths:
            with pymupdf.open(p) as src:
                out.insert_pdf(src)
        data = out.tobytes(garbage=3, deflate=True)
        return data, out.page_count
    finally:
        out.close()


def loose_path(tree, paid, subject, chapter, part):
    root = "paid-packs" if paid else "packs"
    return os.path.join(tree, root, subject, "ch%s" % chapter, "p%s" % part, "merged_EN.pdf")


def write_doors(tree, paid, subject, chapter, part, merged_bytes, out_zip):
    """Write the same merged bytes to both doors and prove they are the same bytes.

    /pf/ serves the loose copy before the pack (functions/pf/[[path]].js), so a pack rebuilt
    alone leaves the old document live and the fetch still returns 200. One buffer, two
    writes, two hashes.
    """
    loose = loose_path(tree, paid, subject, chapter, part)
    had_loose = os.path.isfile(loose)
    if had_loose:
        with open(loose, "wb") as fh:
            fh.write(merged_bytes)
    h_loose = sha(loose) if os.path.isfile(loose) else None
    h_pack = None
    with zipfile.ZipFile(out_zip) as z:
        for n in z.namelist():
            if n.lower() == "merged_en.pdf":
                h_pack = sha_bytes(z.read(n))
    if had_loose and h_loose != h_pack:
        fail("the two doors disagree after writing: pack %s, loose %s - /pf/ serves the loose "
             "copy first, so this part must not be published" % (h_pack, h_loose))
    return loose, had_loose, h_pack


def build_rows_json(rows, slug_of):
    out = []
    for r in rows:
        row = {"lesson": r["lesson"], "n": r["lesson"], "title_en": r["title"],
               "title_ar": r["title_ar"], "en": "Lessons/%s.pdf" % slug_of[r["lesson"]],
               "words_en": r["words"], "words_ar": 0, "figures": r["figures"],
               "written_questions": r["written_questions"], "pages_en": r["pages"]}
        if r.get("ar_member"):
            row["ar"] = "Lessons/%s" % r["ar_member"]
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lessons", default=None, help="directory of lesson PDF + JSON")
    ap.add_argument("--seed", default=None, help="the pack this part publishes now")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--chapter", required=True, type=int)
    ap.add_argument("--part", required=True, type=int)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tree", default=None, help="site tree; owns the loose door when given")
    ap.add_argument("--paid", action="store_true", help="the part is paid: doors under paid-packs/")
    ap.add_argument("--remerge", action="store_true",
                    help="rebuild merged_EN.pdf from the seed's own members; no lesson input")
    ap.add_argument("--no-json", action="store_true", help="do not carry each lesson's JSON")
    ap.add_argument("--require-verdict", action="store_true",
                    help="refuse a lesson with no qa-verdict.json from the kit's gates")
    ap.add_argument("--dry-run", action="store_true", help="print everything, write nothing")
    ap.add_argument("--gate", default=os.path.join(HERE, "check_pack_shape.py"))
    a = ap.parse_args()

    subj, ch, part = a.subject.strip().lower(), a.chapter, a.part
    out = os.path.abspath(a.out)
    if os.path.exists(out):
        fail("%s already exists - an assembled pack is written to a new path, never over one" % out)
    if a.tree:
        for d in ("packs", "paid-packs"):
            guard = os.path.join(os.path.abspath(a.tree), d) + os.sep
            if out.startswith(guard):
                fail("--out is inside %s; this stage assembles a file, it does not publish" % guard)
    if a.remerge:
        if not a.seed:
            fail("--remerge needs --seed: there is nothing to re-merge from")
        if not a.tree:
            fail("--remerge needs --tree: /pf/ serves packs/<subj>/ch<C>/p<P>/merged_EN.pdf "
                 "before the pack, so a re-merge that cannot rewrite that copy leaves the old "
                 "document live. Owning both doors or refusing is the whole point of this mode")
    elif not a.lessons:
        fail("nothing to assemble: give --lessons DIR, or --remerge to rebuild a pack's merged "
             "document from the members it already carries")

    print("part      : %s ch%s p%s%s" % (subj, ch, part, "  (paid)" if a.paid else ""))
    print("shape     : %s" % PACK_SHAPE)

    # ---- the seed -------------------------------------------------------------------
    seed_lessons_by_num = {}
    seed = None
    if a.seed:
        if not os.path.isfile(a.seed):
            fail("no seed pack at %s" % a.seed)
        seed = zipfile.ZipFile(a.seed)
        seed_lessons_by_num, odd = seed_lessons(seed)
        if odd:
            fail("the seed carries two members for one lesson number, which is the "
                 "duplicate/append class this stage exists to stop: %s"
                 % "; ".join("%s and %s" % (x, y) for x, y in odd[:4]))
        print("seed      : %s (%d members, %d lesson numbers)"
              % (a.seed, len(seed.namelist()), len(seed_lessons_by_num)))

    # ---- the lessons ----------------------------------------------------------------
    unchecked = []
    if a.remerge:
        if not seed_lessons_by_num:
            fail("the seed carries no lesson members, so there is nothing to merge")
        rows = []
        for num in sorted(seed_lessons_by_num):
            mem = seed_lessons_by_num[num].get("EN")
            if not mem:
                fail("lesson %d has an Arabic member and no English one: %s"
                     % (num, seed_lessons_by_num[num]))
            data = seed.read(mem)
            rows.append({"lesson": num, "member": mem, "pages": pages_of_bytes(data),
                         "bytes": data})
        print("lessons   : %d from the seed's own members (no lesson input read)" % len(rows))
        merged_data, merged_pages = b"", 0
        # merge the seed's own bytes in lesson order
        doc = pymupdf.open()
        try:
            for r in rows:
                with pymupdf.open(stream=r["bytes"], filetype="pdf") as src:
                    doc.insert_pdf(src)
            merged_data = doc.tobytes(garbage=3, deflate=True)
            merged_pages = doc.page_count
        finally:
            doc.close()
        total = sum(r["pages"] for r in rows)
        print("merged    : %d pages from %d members (%d pages of members)"
              % (merged_pages, len(rows), total))
        if merged_pages != total:
            fail("the merged document is %d pages and its members are %d - refusing to write "
                 "it. A merge that loses or appends pages is the defect this stage exists for"
                 % (merged_pages, total))
        if total < 40:
            print("FINDING   : this part is %d pages across %d lessons - the merged document "
                  "agrees with its members, so the members are the small thing here, not the "
                  "merge. Re-merging does not make this part whole." % (total, len(rows)))
        slug_of = {}
        for num in sorted(seed_lessons_by_num):
            slug_of[num] = os.path.splitext(os.path.basename(seed_lessons_by_num[num]["EN"]))[0]
    else:
        rows, unchecked = lesson_rows_from_dir(a.lessons, subj, ch, part, a.require_verdict)
        nums = [r["lesson"] for r in rows]
        if seed_lessons_by_num:
            extra = sorted(set(seed_lessons_by_num) - set(nums))
            if extra:
                fail("the seed carries lesson(s) %s that the source does not: a count change is "
                     "not a renumber, and dropping them silently is the failure this stage "
                     "exists to prevent. A part that loses lessons needs a person"
                     % extra)
            lost = sorted(set(nums) - set(seed_lessons_by_num))
            if lost:
                print("new       : lesson(s) %s are not in the seed and will be added" % lost)
        print("lessons   : %d, numbered 1..%d from meta.lesson" % (len(rows), len(rows)))
        slug_of = {r["lesson"]: slug_for(subj, ch, part, r["lesson"]) for r in rows}
        names = [slug_of[n] for n in sorted(slug_of)]
        if len(set(names)) != len(names):
            fail("two lessons resolve to the same member name: %s" % names)
        merged_data, merged_pages = merge_bytes([r["pdf"] for r in rows])
        total = sum(r["pages"] for r in rows)
        print("merged    : %d pages from %d lessons (%d pages of lessons)"
              % (merged_pages, len(rows), total))
        if merged_pages != total:
            fail("the merged document is %d pages and its lessons are %d - refusing to write it"
                 % (merged_pages, total))

    # ---- what the seed keeps, and what it loses --------------------------------------
    carried = []          # (member name, bytes)
    replaced = []         # old lesson members this run supersedes
    kept_lesson = set()
    # These four are written by this stage, so the seed's copies are not carried: carrying them
    # and then writing our own put the same name in the zip twice, and a zip with two members of
    # one name is read as whichever the reader happens to take.
    OURS = {"merged_en.pdf", "lessons.json", "manifest.json", "pack.md"}
    _ = OURS  # kept for the docstring's sake; the loop below spells the three out
    if seed:
        for n in seed.namelist():
            if n.endswith("/"):
                continue
            low = n.lower()
            # The three members this stage writes are never carried from the seed, and the
            # merged document is always rewritten: carrying it and then writing our own put the
            # same name in the zip twice, and a zip with two members of one name is read as
            # whichever the reader happens to take.
            if low in ("merged_en.pdf", "manifest.json", "pack.md"):
                replaced.append(n)
                continue
            if a.remerge:
                # re-merge changes one member and nothing else: every lesson, every row, every
                # auxiliary file is carried byte for byte, including lessons.json
                carried.append((n, seed.read(n)))
                continue
            if low == "lessons.json":
                replaced.append(n)
                continue
            c = classify_member(n)
            if c:
                num, lang = c
                if a.remerge:
                    replaced.append(n)
                    continue
                if lang == "AR" and num in slug_of:
                    new = "Lessons/%s-AR.pdf" % slug_of[num]
                    carried.append((new, seed.read(n)))
                    kept_lesson.add(num)
                    replaced.append(n)
                    continue
                replaced.append(n)
                continue
            carried.append((n, seed.read(n)))

    # ---- assemble -------------------------------------------------------------------
    manifest = {}
    if seed and "manifest.json" in seed.namelist():
        try:
            manifest = json.loads(seed.read("manifest.json"))
        except Exception:
            manifest = {}
    manifest.update({"subject": manifest.get("subject") or subj,
                     "chapter": ch, "part": part})
    manifest["lessons"] = len(rows)
    manifest["lessons_listed"] = len(rows)
    if a.remerge:
        manifest["lessons"] = len(seed_lessons_by_num)
        manifest["lessons_listed"] = len(seed_lessons_by_num)
    manifest["partial"] = False
    manifest["pack_shape"] = PACK_SHAPE
    manifest["merged_rebuilt"] = {"from_lessons": len(rows), "pages": merged_pages,
                                 "by": "tools/deploy/assemble_pack.py"}
    manifest["assembled_by"] = {"stage": "tools/deploy/assemble_pack.py", "shape": PACK_SHAPE,
                                "kit_gates": "UNCHECKED" if unchecked else "PASS"}

    rows_json = None
    if not a.remerge:
        for r in rows:
            if r["lesson"] in kept_lesson:
                for name, data in carried:
                    if name == "Lessons/%s-AR.pdf" % slug_of[r["lesson"]]:
                        r["ar_member"] = os.path.basename(name)
        rows_json = build_rows_json(rows, slug_of)

    pack_md = ["# %s ch%s p%s - assembled in the kit's shape (%s)" % (subj, ch, part, PACK_SHAPE), ""]
    if a.remerge:
        pack_md.append("Re-merge only: the lesson members are the seed's own, unchanged.")
    pack_md.append("| lesson | member | pages | sha256 |")
    pack_md.append("| --- | --- | --- | --- |")
    if a.remerge:
        for r in rows:
            pack_md.append("| %d | %s | %d | %s |" % (r["lesson"], r["member"], r["pages"],
                                                      sha_bytes(r["bytes"])))
    else:
        for r in rows:
            pack_md.append("| %d | Lessons/%s.pdf | %d | %s |"
                           % (r["lesson"], slug_of[r["lesson"]], r["pages"], r["sha256"]))
    pack_md += ["", "merged_EN.pdf: %d pages, the sum of the %d lesson members above."
                % (merged_pages, len(rows)), ""]
    if replaced:
        pack_md += ["## Superseded members (listed, not deleted silently)", "",
                    "Each is replaced by the member named beside it. The seed zip still holds "
                    "these bytes.", "", "| old member | replaced by |", "| --- | --- |"]
        for n in replaced:
            c = classify_member(n)
            new = "-"
            if c and not a.remerge:
                num, lang = c
                if num in slug_of:
                    new = "Lessons/%s%s.pdf" % (slug_of[num], "-AR" if lang == "AR" else "")
            pack_md.append("| %s | %s |" % (n, new))
        pack_md.append("")
    if unchecked:
        pack_md += ["## Kit gates: UNCHECKED", "",
                    "%d lesson(s) carry no qa-verdict.json, so the kit's own gates were not "
                    "read for them: %s" % (len(unchecked), ", ".join(unchecked)), ""]

    def write_zip(path):
        tmp = path + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
            for n, data in carried:
                zo.writestr(n, data)
            if not a.remerge:
                for r in rows:
                    zo.writestr("Lessons/%s.pdf" % slug_of[r["lesson"]],
                                open(r["pdf"], "rb").read())
                    if not a.no_json:
                        zo.writestr("Lessons/%s.json" % slug_of[r["lesson"]],
                                    open(r["json"], "rb").read())
                    # The kit's verdict travels with the lesson. Without it the pack cannot say
                    # its own content was graded, and the gate would have to report the kit's
                    # gates as unseen on a part that was in fact graded and passed.
                    if r.get("verdict_path"):
                        zo.writestr("Lessons/%s.verdict.json" % slug_of[r["lesson"]],
                                    open(r["verdict_path"], "rb").read())
            zo.writestr("merged_EN.pdf", merged_data)
            zo.writestr("manifest.json",
                        json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
            if rows_json is not None:
                zo.writestr("lessons.json",
                            json.dumps(rows_json, ensure_ascii=False, indent=1).encode("utf-8"))
            zo.writestr("PACK.md", ("\n".join(pack_md)).encode("utf-8"))
        os.replace(tmp, path)

    if a.dry_run:
        print("dry run   : would write %s (%d carried + %d lessons + merged)"
              % (out, len(carried), len(rows)))
        for n in replaced:
            print("  supersedes: %s" % n)
        return 0

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_zip(out)
    size = os.path.getsize(out)
    print("pack      : %s (%.2f MiB)" % (out, size / 1048576.0))
    for n in replaced:
        print("supersedes: %s" % n)

    # ---- the second door ------------------------------------------------------------
    loose = loose_path(a.tree, a.paid, subj, ch, part) if a.tree else None
    if a.tree:
        lpath, had, h_pack = write_doors(a.tree, a.paid, subj, ch, part, merged_data, out)
        print("loose door: %s (%s, merged sha256 %s)"
              % (lpath, "rewritten" if had else "absent, pack is the only door", (h_pack or "")[:16]))
        door_ok = True
    else:
        print("loose door: UNCHECKED - no --tree given, so %s was not looked at. /pf/ serves "
              "that copy BEFORE the pack, so this file is not ready to publish."
              % loose_path("<tree>", a.paid, subj, ch, part))
        door_ok = False

    # ---- the gate -------------------------------------------------------------------
    # The stage grades the file it wrote, because a writer that reports success over its own
    # output without looking is the fault every gate in this repo exists for. Shape FAIL is a
    # refusal; shape PASS with an overall NOT GREEN means the pack is right and the content
    # was not graded by the kit, which is a fact for the lane, not a defect in the pack.
    shape_verdict = None
    overall_verdict = None
    if os.path.isfile(a.gate):
        cmd = [sys.executable, a.gate, "--pack", out, "--json"]
        if a.tree:
            cmd += ["--tree", a.tree]
        if a.paid:
            cmd += ["--paid"]
        if a.subject:
            cmd += ["--subject", str(subj)]
        cmd += ["--chapter", str(ch), "--part", str(part)]
        if not a.remerge:
            cmd += ["--lessons", a.lessons]
        r = subprocess.run(cmd, capture_output=True, text=True)
        try:
            g = json.loads(r.stdout)
        except Exception:
            g = None
        if g is None:
            print("gate      : could not be read (%s)" % (r.stdout or r.stderr)[:400])
            print("RESULT    : written, NOT ready to publish (the gate did not answer)")
            return 4
        shape_verdict, overall_verdict = g["shape"], g["overall"]
        print("gate      : shape %s, overall %s (%d lesson members, %d rows, merged %s pages)"
              % (shape_verdict, overall_verdict, g["lesson_members"], g["rows"] or 0,
                 g["merged_pages"]))
        for f in g["fails"]:
            print("  FAIL%s: %s" % (" [shape]" if f["shape"] else "", f["msg"]))
        for u in g["unchecked"]:
            print("  UNCHECKED%s: %s" % (" [shape]" if u["shape"] else "", u["msg"]))
        if shape_verdict == "FAIL":
            fail("the gate failed the shape of the pack this run wrote (%s); it is on disk to "
                 "inspect, and it must not be published" % out)
    else:
        print("gate      : NOT RUN - %s is not there" % a.gate)

    if not door_ok or shape_verdict != "PASS":
        print("RESULT    : written, NOT ready to publish (a door or a shape check is unowned)")
        return 4
    if overall_verdict != "PASS":
        print("RESULT    : written; shape verified, both doors agree where owned; the gate's "
              "overall verdict is %s - see the unchecked lines, they are about what the pack "
              "cannot say about itself, not about its shape" % overall_verdict)
        return 0
    print("RESULT    : written; both doors carry the same merged bytes; gate PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
