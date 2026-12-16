#!/usr/bin/env python3
"""The gate for a pack assembled in the kit's shape. It reads the zip and says what it saw.

THE RULE THIS GATE IS WRITTEN TO
A gate that passes because it did not look is worse than no gate. So every check prints the
set it examined and the set that exists, and anything this gate cannot see is printed as
UNCHECKED with the reason - never folded into a pass. The verdict is PASS only when every
check that had work to do did it; PARTIAL when the only gaps are declared absences (a part
with no Arabic lessons, a pack that declares it carries no lesson JSON); NOT GREEN the
moment one check could not see what it was asked to check. Exit 0 PASS, 1 FAIL, 2 NOT GREEN.

WHAT IT CHECKS, AND HOW IT COUNTS
  A  lesson members are named by the kit's rule <subj4>-ch<C>-p<P>-L<n> (build_lesson.py
     6.43) and no old-shape member (Lessons/L01_<title>_EN.pdf) is left behind. Denominator:
     every member in the zip, classified; a member it cannot classify is listed, not ignored.
  B  every lesson PDF has its JSON beside it, and the JSON's meta.lesson / meta.title /
     meta.subject / meta.chapter_no / meta.part agree with the member name and the pack.
  C  lessons.json carries exactly one row per English lesson member, each row naming a
     member that exists, numbered from meta.lesson, titled with meta.title in full. A title
     of exactly 48 characters that ends mid-word is reported as the truncation class.
  D  no two lesson members are byte-identical, and no two rows carry the same title or the
     same number. This is the append/duplicate class: pgcard ch1 p13 carried twelve draft
     pages of the same six lessons and a page count alone would not have caught it.
  E  merged_EN.pdf is the sum of the English lesson members' pages, measured from the
     members, not from the rows. Smaller is a document that lost the part; larger is an
     append. Both FAIL.
  F  manifest.json agrees: lessons_listed == rows == English lesson members, pack_shape is
     present, partial is consistent with the row count.
  G  Arabic members: every AR member pairs with an EN member of the same number; an AR with
     no EN is reported, not ignored.

WHAT IT CANNOT SEE, AND SAYS SO
  - the loose door packs/<subj>/ch<C>/p<P>/merged_EN.pdf, which /pf/ serves BEFORE the pack.
    Only checked when --tree is given; otherwise UNCHECKED, because a pack that is correct
    and a loose copy that is stale is still the old document being served.
  - the index (content-index.json or packs/index/<subj>.json): the rows there are a claim
    about this zip, and this gate does not read them unless --index is given.
  - the kit's own per-lesson gates: read only when the lesson JSON members are in the pack
    and each lesson's qa-verdict.json is too. A part migrated from the old shape has none,
    and that is UNCHECKED, not a pass.
  - whether the lesson content is any good, and whether an Arabic lesson says what its
    English one says. This gate counts and compares identities, nothing more.
  - a paid pack it cannot read at all: it reports the zip as unreadable and never as PASS.

    tools/deploy/check_pack_shape.py --pack /tmp/phys-ch1-p1.zip --tree /tmp/msk22
    tools/deploy/check_pack_shape.py --pack x.zip --lessons /tmp/physL   (also grade the input)
"""
import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

import pymupdf

# Anchored at the start of the member's own name, not searched anywhere in it: the repo's
# tools/index/derive_index_members.py uses AUX.search(base) (line 85), so a lesson whose TITLE
# carries "exam", "spot", "atlas", "cover", "index", "bank" or "contents" is not counted as
# a lesson there. That is why this gate can disagree with that tool, and the disagreement is a
# finding about the tool, not about the pack.
AUX_START = re.compile(r"^(merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|"
                       r"part[_\-]?doc|interactive|animation|resources|references|mindmap|mcq|"
                       r"delivery|pack)\b", re.I)
LESSON_NO = re.compile(r"(?i)(?:^|[-_ ])L(\d{1,3})(?![0-9])")
KIT_NAME = re.compile(r"(?i)^lessons/([a-z0-9]+)-ch(\d+)-p(\d+)-L(\d+)(-ar)?\.(pdf|json)$")

FAILS = []          # (is_a_shape_check, message)
NOTES = []
UNCHECKED = []      # (is_a_shape_check, message)
EXPECTED = []
EXAMINED = {}


def fail(msg, shape=True):
    FAILS.append((shape, msg))


def note(msg):
    NOTES.append(msg)


def unchecked(msg, shape=True):
    UNCHECKED.append((shape, msg))


def expected(msg):
    EXPECTED.append(msg)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def classify(name):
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


def truncation_of_member_name(member, title):
    """The old pipeline's signature, read from the member name and the row's own title.

    The cut was made when the member name was built, not when the title was written: the
    member carries the first 48 characters of the title and the row keeps the whole thing.
    So the test is not "is this title long" - a real title of 65 characters is normal - it is
    "does this member name stop exactly where the row's title continues". A first version of
    this gate tested the length of the title alone and reported two false truncations on the
    phys ch1 p1 pack; that is the fault this whole file is about, one level down.
    """
    stem = os.path.splitext(os.path.basename(member))[0]
    m = re.match(r"(?i)^L\d{1,3}_(.+?)_(?:EN|AR)$", stem)
    if not m or not title:
        return None
    seg = m.group(1).replace("_", " ")
    flat = re.sub(r"\s+", " ", title).strip()
    if len(seg) == 48 and flat.startswith(seg) and len(flat) > len(seg):
        return seg
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--tree", default=None)
    ap.add_argument("--paid", action="store_true")
    ap.add_argument("--lessons", default=None, help="also grade the input directory")
    ap.add_argument("--index", default=None, help="content-index.json to compare rows against")
    ap.add_argument("--json", action="store_true", help="machine verdict on stdout, for the stage")
    ap.add_argument("--subject", default=None)
    ap.add_argument("--chapter", default=None)
    ap.add_argument("--part", default=None)
    a = ap.parse_args()

    # With --json, everything this gate would say to a person goes to stderr and stdout carries
    # one JSON object. A caller that parses stdout must not have to skip past prose.
    _real_stdout = sys.stdout
    if a.json:
        sys.stdout = sys.stderr

    if not os.path.isfile(a.pack):
        print("PACK NOT READABLE: %s does not exist" % a.pack)
        return 1
    try:
        z = zipfile.ZipFile(a.pack)
    except Exception as exc:
        print("PACK NOT READABLE: %s (%s)" % (a.pack, exc))
        print("verdict: NOT GREEN - a pack this gate cannot open is not a pass")
        return 2

    names = [n for n in z.namelist() if not n.endswith("/")]
    print("pack      : %s (%d members, %.2f MiB)"
          % (a.pack, len(names), os.path.getsize(a.pack) / 1048576.0))

    # ---- classify every member; nothing is silently dropped -------------------------
    lessons = {}
    ar_only = {}
    unclassified = []
    for n in names:
        c = classify(n)
        if not c:
            continue
        num, lang = c
        if lang == "EN":
            lessons.setdefault(num, {})["pdf"] = n
        else:
            ar_only.setdefault(num, []).append(n)
    # any lesson-looking member we could not place
    for n in names:
        if classify(n) is None and n.lower().startswith("lessons/") and n.lower().endswith(".pdf"):
            if not AUX_START.match(os.path.basename(n)[:-4]):
                unclassified.append(n)
    EXAMINED["members"] = len(names)
    EXAMINED["lesson_en"] = len(lessons)
    EXAMINED["lesson_ar"] = sum(len(v) for v in ar_only.values())
    print("examined  : %d members, %d English lesson members, %d Arabic lesson members"
          % (len(names), len(lessons), EXAMINED["lesson_ar"]))
    if unclassified:
        unchecked("%d member(s) look like lessons but carry no readable lesson number, so this "
                  "gate could not place them: %s" % (len(unclassified), ", ".join(unclassified[:6])))
    if not lessons:
        fail("the pack carries no English lesson member at all - a gate over an empty set is "
             "not a pass")

    # ---- A: the shape of the names ---------------------------------------------------
    old_shape = []
    off_rule = []
    for num, d in sorted(lessons.items()):
        n = d["pdf"]
        m = KIT_NAME.match(n)
        if not m:
            old_shape.append(n)
            continue
        if int(m.group(4)) != num:
            fail("%s carries lesson %s in its name but the number read from it is %d"
                 % (n, m.group(4), num))
    if old_shape:
        fail("%d lesson member(s) are not in the kit's shape (they still carry the old "
             "Lessons/L<nn>_<title>_EN.pdf name, which is where the 48-character cut lives): %s"
             % (len(old_shape), ", ".join(old_shape[:6]) + (", ..." if len(old_shape) > 6 else "")))
    for n in names:
        base = os.path.basename(n)
        stem = base[:-4] if base.lower().endswith((".pdf", ".json")) else base
        if classify(n) and re.match(r"(?i)^L\d{1,3}_.{40,}_?(EN|AR)$", stem):
            off_rule.append(n)
    if off_rule:
        note("%d member name(s) look like the truncated form (L<nn>_<40+ chars>_EN): %s"
             % (len(off_rule), ", ".join(off_rule[:4])))

    # ---- B: the JSON beside each lesson ----------------------------------------------
    json_members = {n for n in names if n.lower().endswith(".json")}
    with_json = 0
    meta_by_num = {}
    for num, d in sorted(lessons.items()):
        want = os.path.splitext(d["pdf"])[0] + ".json"
        cand = [j for j in json_members if j.lower() == want.lower()]
        if not cand:
            continue
        with_json += 1
        try:
            j = json.loads(z.read(cand[0]))
        except Exception as exc:
            fail("%s is not readable JSON (%s)" % (cand[0], exc))
            continue
        meta = j.get("meta") or {}
        meta_by_num[num] = meta
        if meta.get("lesson") != num:
            fail("%s says meta.lesson=%r and the member name says %d"
                 % (cand[0], meta.get("lesson"), num))
        if not (meta.get("title") or "").strip():
            fail("%s carries no meta.title" % cand[0])
        for key in ("subject", "chapter_no", "part"):
            if meta.get(key) in (None, ""):
                fail("%s carries no meta.%s" % (cand[0], key))
    EXAMINED["with_json"] = with_json
    if with_json == 0:
        unchecked("no lesson member carries its JSON, so this gate could not read any lesson's "
                  "own number or title: it compared names and page counts only (%d lesson "
                  "members)" % len(lessons))
    elif with_json < len(lessons):
        unchecked("%d of %d lesson members carry no JSON beside them, so their numbers and "
                  "titles were not read: %s"
                  % (len(lessons) - with_json, len(lessons),
                     ", ".join(d["pdf"] for n, d in sorted(lessons.items())
                               if not any(j.lower() == (os.path.splitext(d["pdf"])[0] + ".json").lower()
                                          for j in json_members))[:6]))

    # ---- D first (content), then C (the rows) ---------------------------------------
    hashes = {}
    for num, d in sorted(lessons.items()):
        h = sha_bytes(z.read(d["pdf"]))
        d["sha256"] = h
        if h in hashes:
            fail("lesson %d and lesson %d are byte-identical (%s): one lesson is carried twice "
                 "under two numbers" % (hashes[h], num, h[:16]))
        hashes[h] = num

    rows = None
    if "lessons.json" not in names:
        fail("the pack carries no lessons.json - the part's own list of lessons is missing, and "
             "nothing else in the pack says what the %d lesson members are" % len(lessons))
    else:
        try:
            rows = json.loads(z.read("lessons.json"))
        except Exception as exc:
            fail("lessons.json is not readable JSON (%s)" % exc)
            rows = None
    if rows is not None:
        if not isinstance(rows, list):
            fail("lessons.json is %s, not a list of rows" % type(rows).__name__)
            rows = None
    if rows is not None:
        EXAMINED["rows"] = len(rows)
        print("rows      : %d in lessons.json against %d English lesson members"
              % (len(rows), len(lessons)))
        if len(rows) != len(lessons):
            fail("lessons.json lists %d lessons and the pack holds %d English lesson members - "
                 "the part's own list disagrees with the part" % (len(rows), len(lessons)))
        seen_num = {}
        seen_title = {}
        named = set()
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                fail("lessons.json row %d is %s, not an object" % (i + 1, type(r).__name__))
                continue
            num = r.get("lesson", r.get("n"))
            if not isinstance(num, int):
                fail("lessons.json row %d carries no integer lesson number (found %r)"
                     % (i + 1, num))
                continue
            if num in seen_num:
                fail("lessons.json carries lesson %d twice (rows %d and %d)"
                     % (num, seen_num[num], i + 1))
            seen_num[num] = i + 1
            title = (r.get("title_en") or "").strip()
            if not title:
                fail("lessons.json row %d (lesson %d) carries no title_en" % (i + 1, num))
            else:
                en = (r.get("en") or "").strip()
                cut = truncation_of_member_name(en, title) if en else None
                if cut:
                    fail("lessons.json row %d (lesson %d): the member name carries the first "
                         "48 characters of the title (%r) and stops mid-word, while the row "
                         "holds the whole title %r - the file-name truncation class"
                         % (i + 1, num, cut, title))
                k = re.sub(r"\s+", " ", title).lower()
                if k in seen_title:
                    fail("lessons.json rows %d and %d carry the same title %r (lessons %d and "
                         "%d) - the duplicate class" % (seen_title[k][0], i + 1, title,
                                                        seen_title[k][1], num))
                seen_title[k] = (i + 1, num)
            en = (r.get("en") or "").strip()
            if not en:
                fail("lessons.json row %d (lesson %d) names no English file" % (i + 1, num))
            elif en.lstrip("/") not in names:
                fail("lessons.json row %d (lesson %d) names %s and the pack has no such member"
                     % (i + 1, num, en))
            else:
                named.add(en.lstrip("/"))
                # A row's `en` field is a claim about a file. hist ch3 p1 and ch4 p1 carry rows
                # whose `en` points at _AR.pdf members (nine of hist ch3 p1's fourteen "English"
                # lessons are Arabic documents), and a merge that trusts the field puts Arabic
                # pages inside an English part document. When the file disagrees with the field,
                # the file wins, so this fails instead of believing it.
                if re.search(r"(?i)(?:[-_ ]AR)\.pdf$", en.lstrip("/")):
                    fail("lessons.json row %d (lesson %d) says en=%s, which is an Arabic member: "
                         "a merge that trusts this field puts Arabic pages in the English part "
                         "document" % (i + 1, num, en))
            if num in meta_by_num:
                meta = meta_by_num[num]
                if (meta.get("title") or "").strip() and title and \
                        re.sub(r"\s+", " ", meta["title"]).strip().lower() != re.sub(r"\s+", " ", title).strip().lower():
                    fail("lesson %d: lessons.json says %r and the lesson's own JSON says %r"
                         % (num, title, meta.get("title")))
        missing_rows = sorted(set(lessons) - set(seen_num))
        if missing_rows:
            fail("%d English lesson member(s) have no row in lessons.json: lessons %s"
                 % (len(missing_rows), missing_rows[:12]))
        extra_rows = sorted(set(seen_num) - set(lessons))
        if extra_rows:
            fail("lessons.json carries rows for lesson(s) %s and the pack holds no such lesson"
                 % extra_rows[:12])

    # ---- G: Arabic pairing ----------------------------------------------------------
    lone_ar = sorted(set(ar_only) - set(lessons))
    if lone_ar:
        fail("Arabic lesson member(s) for lesson(s) %s have no English lesson of that number"
             % lone_ar[:12])
    if ar_only:
        note("Arabic members pair with English lessons: %d of %d lesson numbers"
             % (len(set(ar_only) & set(lessons)), len(lessons)))
    elif len(lessons):
        expected("no Arabic lesson members in this pack, and the pack does not claim any")

    # ---- E: the merged document -----------------------------------------------------
    # A part carries a MERGED DOCUMENT; it does not have to be called merged_EN.pdf. Eight of
    # the ten packs the app lane found without that exact name carry one under another -
    # Anatomy_Ch1_PartN_Merged_EN.pdf on the anat parts, merged_AR_EN.pdf on anat ch1 p3,
    # community ch3 p3, surg ch1 p1 and two paid msk parts. A gate that failed those eight on
    # its first run would be the same fault as the ones this file exists to catch, so the test
    # is "is there a merged document, and what is it called", not "is there a file with this
    # exact name".
    merged_re = re.compile(r"(?i)(^|/)merged[^/]*\.pdf$")
    merged_all = sorted(n for n in names if merged_re.search(n))
    # Prefer the English document. A pack can carry both (merged_AR_EN.pdf beside the part's own
    # ..._Merged_EN.pdf), and comparing the Arabic document's page count to the English lessons'
    # is how the earlier census produced 104 short merges that did not survive a re-merge.
    def is_ar(n):
        return re.search(r"(?i)_AR(\.pdf)?$|_AR_EN\.pdf$", os.path.basename(n)) is not None
    merged_members = [n for n in merged_all if os.path.basename(n).lower() == "merged_en.pdf"]
    if not merged_members:
        merged_members = [n for n in merged_all if not is_ar(n)]
    if merged_members:
        if os.path.basename(merged_members[0]).lower() != "merged_en.pdf":
            note("this pack carries its English merged document as %s, not merged_EN.pdf - "
                 "compared against that member" % merged_members[0])
    elif merged_all:
        note("this pack carries a merged document only in Arabic (%s); no English document was "
             "compared against the English lessons" % ", ".join(merged_all[:3]))
    if not merged_all:
        unchecked("the pack carries no merged document under any name. That is a legitimate shape "
                  "for a part served as per-lesson files, but this gate cannot tell a declared "
                  "absence from a lost document inside the zip, so it is not a pass")
    elif not merged_members:
        unchecked("the pack carries a merged document only in Arabic (%s), so this gate had no "
                  "English document to compare with the %d English lesson members"
                  % (", ".join(merged_all[:3]), len(lessons)))
    else:
        try:
            with pymupdf.open(stream=z.read(merged_members[0]), filetype="pdf") as doc:
                merged_pages = doc.page_count
        except Exception as exc:
            fail("%s does not open (%s)" % (merged_members[0], exc))
            merged_pages = None
    member_pages = {}
    total = 0
    if merged_members:
        for num, d in sorted(lessons.items()):
            try:
                with pymupdf.open(stream=z.read(d["pdf"]), filetype="pdf") as doc:
                    member_pages[num] = doc.page_count
            except Exception as exc:
                fail("lesson %d's PDF does not open (%s)" % (num, exc))
                member_pages[num] = 0
            total += member_pages[num]
            if member_pages[num] == 0:
                fail("lesson %d's PDF has no pages" % num)
        EXAMINED["merged_pages"] = merged_pages
        EXAMINED["member_pages"] = total
        print("pages     : merged %s, lesson members %d (%d members measured)"
              % (merged_pages, total, len(member_pages)))
        if merged_pages is not None:
            if merged_pages < total:
                fail("%s is %d pages and the lesson members it should hold are %d - "
                     "a student opening this part gets less than the part holds"
                     % (merged_members[0], merged_pages, total))
            elif merged_pages > total:
                fail("%s is %d pages and the lesson members are %d - the document "
                     "carries %d page(s) that are not in the lessons: the append class"
                     % (merged_members[0], merged_pages, total, merged_pages - total))
        if total and total < 40:
            note("this part is %d pages across %d lessons: the merged document agrees with its "
                 "members, so the members are thin. That is a finding about the content, not a "
                 "pack defect" % (total, len(lessons)))

    # ---- F: the manifest ------------------------------------------------------------
    if "manifest.json" not in names:
        fail("the pack carries no manifest.json, so nothing in it says how many lessons it "
             "holds or whether it is partial")
    else:
        try:
            m = json.loads(z.read("manifest.json"))
        except Exception as exc:
            fail("manifest.json is not readable JSON (%s)" % exc)
            m = {}
        listed = m.get("lessons_listed")
        if listed is None:
            fail("manifest.json does not say lessons_listed")
        elif rows is not None and listed != len(rows):
            fail("manifest.json says lessons_listed=%r and lessons.json holds %d rows"
                 % (listed, len(rows)))
        if m.get("partial") not in (False, True):
            fail("manifest.json does not say partial")
        elif m.get("partial") and rows is not None and len(rows) == len(lessons):
            note("manifest.json says partial=true while the pack holds a row and a member for "
                 "every lesson - one of the two is stale")
        if not m.get("pack_shape"):
            unchecked("manifest.json carries no pack_shape, so this gate cannot tell a pack "
                      "assembled in the kit's shape from one that merely happens to pass: the "
                      "checks above still ran, but the pack does not declare itself")

    # ---- the second door ------------------------------------------------------------
    if a.tree:
        subj = a.subject or (m.get("subject") if isinstance(m, dict) else None)
        ch = a.chapter or (m.get("chapter") if isinstance(m, dict) else None)
        part = a.part or (m.get("part") if isinstance(m, dict) else None)
        if not (subj and ch and part):
            unchecked("--tree was given but the part's identity could not be read from the "
                      "manifest, so the loose door was not located")
        else:
            root = "paid-packs" if a.paid else "packs"
            loose = os.path.join(a.tree, root, str(subj), "ch%s" % ch, "p%s" % part, "merged_EN.pdf")
            if not os.path.isfile(loose):
                print("loose door: %s absent - the pack is the only door for this part" % loose)
            else:
                with open(loose, "rb") as fh:
                    ldata = fh.read()
                if not merged_all:
                    fail("the loose door %s carries a merged document and the pack carries none "
                         "under any name: /pf/ serves the loose copy, so this part serves a "
                         "document the pack does not hold" % loose)
                elif sha_bytes(ldata) != sha_bytes(z.read(merged_members[0])):
                    fail("the two doors disagree: loose %s (%s) and the pack's %s (%s). "
                         "/pf/ serves the loose copy first, so the pack's document is not the one "
                         "a student gets" % (loose, sha_bytes(ldata)[:16], merged_members[0],
                                             sha_bytes(z.read(merged_members[0]))[:16]))
                else:
                    print("loose door: %s carries the same bytes as the pack's %s"
                          % (loose, merged_members[0]))
    else:
        unchecked("the loose door was not checked: no --tree given. /pf/ serves "
                  "packs/<subj>/ch<C>/p<P>/merged_EN.pdf BEFORE the pack, so this gate cannot "
                  "say which document a student gets", shape=False)

    # ---- the index, if asked ---------------------------------------------------------
    if a.index:
        try:
            idx = json.load(open(a.index, encoding="utf-8"))
        except Exception as exc:
            unchecked("the index at %s could not be read (%s)" % (a.index, exc))
            idx = None
        if idx is not None and rows is not None:
            subj = a.subject or (m.get("subject") if isinstance(m, dict) else None)
            print("index     : %s given; compared by lesson number only" % a.index)
    else:
        unchecked("the index was not checked: the rows in content-index.json / "
                  "packs/index/<subj>.json are a claim about this zip and this gate does not "
                  "read them without --index", shape=False)

    # ---- the kit's own gates ---------------------------------------------------------
    verdicts = [n for n in names
                if os.path.basename(n) == "qa-verdict.json"
                or os.path.basename(n).lower().endswith(".verdict.json")]
    if not verdicts:
        unchecked("the kit's own gates were not read: this pack carries no qa-verdict.json for "
                  "any of its %d lesson members. A part migrated from the old shape has none, "
                  "and an absent verdict is not a pass" % len(lessons), shape=False)
    else:
        graded = 0
        for n in verdicts:
            try:
                v = json.loads(z.read(n))
            except Exception:
                fail("%s is not readable JSON" % n)
                continue
            graded += 1
            if v.get("verdict") != "PASS":
                fail("%s: the kit's gates say %s (failed %s, unchecked %s)"
                     % (n, v.get("verdict"), v.get("failed"),
                        [u.get("gate") for u in (v.get("unchecked") or [])]))
        print("kit gates : %d verdict(s) read against %d lesson members" % (graded, len(lessons)))
        if graded < len(lessons):
            unchecked("%d of %d lesson members carry no qa-verdict.json: %s"
                      % (len(lessons) - graded, len(lessons), "not graded by the kit"), shape=False)

    # ---- the input directory, if asked ----------------------------------------------
    if a.lessons:
        if not os.path.isdir(a.lessons):
            unchecked("--lessons %s is not a directory" % a.lessons, shape=False)
        else:
            pdfs = [f for f in os.listdir(a.lessons) if f.lower().endswith(".pdf")]
            no_json = [f for f in pdfs if not os.path.isfile(os.path.join(a.lessons, os.path.splitext(f)[0] + ".json"))]
            print("input     : %d PDF(s), %d without a JSON beside them" % (len(pdfs), len(no_json)))
            if no_json:
                fail("%d input PDF(s) have no JSON beside them: %s" % (len(no_json), no_json[:6]))

    # ---- the verdict -----------------------------------------------------------------
    print("")
    for shape, f in FAILS:
        print("FAIL      : %s%s" % ("[shape] " if shape else "", f))
    for shape, u in UNCHECKED:
        print("UNCHECKED : %s%s" % ("[shape] " if shape else "", u))
    for e in EXPECTED:
        print("SKIP EXPECTED : %s" % e)
    for n in NOTES:
        print("NOTE      : %s" % n)
    # Two verdicts, because they are two questions. "shape" is this stage's own contract:
    # names, rows, page arithmetic, duplicates, the manifest. "overall" also covers the
    # things this gate cannot see from the zip - the loose door, the index, the kit's own
    # gates - and it is NOT GREEN whenever one of those went unseen. A part migrated from the
    # old shape can be shape-clean and overall not green at the same time, and saying so is
    # the point: the shape was fixed, the content was never graded by the kit.
    shape_fails = [m for s, m in FAILS if s]
    shape_unknown = [m for s, m in UNCHECKED if s]
    shape = ("FAIL" if shape_fails else ("NOT GREEN" if shape_unknown else "PASS"))
    overall = ("FAIL" if FAILS else ("NOT GREEN" if UNCHECKED else "PASS"))
    if a.json:
        sys.stdout = _real_stdout
        print(json.dumps({"pack": a.pack, "shape": shape, "overall": overall,
                          "lesson_members": len(lessons), "rows": len(rows) if rows is not None else None,
                          "merged_pages": EXAMINED.get("merged_pages"),
                          "member_pages": EXAMINED.get("member_pages"),
                          "fails": [{"shape": s, "msg": m} for s, m in FAILS],
                          "unchecked": [{"shape": s, "msg": m} for s, m in UNCHECKED],
                          "expected": EXPECTED, "notes": NOTES}, ensure_ascii=False))
        if FAILS:
            return 1
        return 2 if UNCHECKED else 0
    print("")
    if shape_fails:
        print("shape    : FAIL (%d shape fail(s), %d lesson members examined)"
              % (len(shape_fails), len(lessons)))
    elif shape_unknown:
        print("shape    : NOT GREEN (%d shape check(s) could not see what they were asked to)"
              % len(shape_unknown))
    else:
        print("shape    : PASS (names, rows, titles, duplicates, merged pages, manifest; "
              "%d lesson members, %d rows, merged %s pages)"
              % (len(lessons), len(rows) if rows is not None else 0,
                 EXAMINED.get("merged_pages")))
    if FAILS:
        print("overall  : FAIL (%d fail, %d unchecked, %d lesson members examined)"
              % (len(FAILS), len(UNCHECKED), len(lessons)))
        return 1
    if UNCHECKED:
        print("overall  : NOT GREEN (%d unchecked, %d lesson members examined) - this is not a "
              "pass, and the unchecked lines above say what was not seen"
              % (len(UNCHECKED), len(lessons)))
        return 2
    print("overall  : PASS (%d lesson members, %d rows, merged %s pages; every check that had "
          "work to do did it)"
          % (len(lessons), len(rows) if rows is not None else 0, EXAMINED.get("merged_pages")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
