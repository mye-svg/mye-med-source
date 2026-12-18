#!/usr/bin/env python3
"""Assemble a part's pack from a seed pack and a directory of lesson PDFs.

This is the assembly half of publishing, and only the assembly half. It reads a seed
pack and a directory of lessons and writes a NEW zip to a path you name. It cannot
reach the site tree, the index or a deploy: there is no --publish, no default output
path inside the tree, and it refuses an --out that lands in the tree's packs/.

Why a separate script rather than a flag on publish_part.sh: that script edits the
pack in place where it lives and then deploys, so a flag on it would still be one
mistake away from the site. A lane needs to be able to build a pack without being
able to publish one.

What it does, in order, and it stops at the first thing it cannot do honestly:
  1. reads the seed's Lessons/ naming, including an offset naming (lesson 1 carried
     as L2_EN.pdf is the case that made two packs be assembled by hand);
  2. numbers the new PDFs from the meta.lesson in the JSON beside each one, never
     from the filename;
  3. refuses a count change - that is not a renumber and needs a person;
  4. copies every seed member, replacing the lesson members by position under the
     seed's own names, so the pack's naming convention survives;
  5. refreshes lessons.json (title and words_en) from the PDFs that were written;
  6. sets manifest lessons_listed and partial;
  7. builds merged_EN.pdf from the new lessons in order and refuses unless its page
     count equals the sum of the members;
  8. writes DELIVERY.md with each lesson's sha256 and page count;
  9. writes the new zip to --out and prints what it did.

    tools/deploy/assemble_part.py --seed packs/phys-ch6-p3.zip --lessons /tmp/phys63 \\
        --subject phys --chapter 6 --part 3 --out /tmp/phys-ch6-p3.assembled.zip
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
from words import pdf_stats  # noqa: E402

import pymupdf  # noqa: E402

LESSON_RE = re.compile(r"^Lessons/L(\d+)(.*)\.pdf$", re.I)


def fail(msg):
    print("REFUSED: %s" % msg)
    sys.exit(1)


def lesson_numbers(src):
    """(number, path) for every PDF in src, numbered by the JSON beside it."""
    out = subprocess.run([sys.executable, os.path.join(HERE, "lesson_nums.py"), "--check", src],
                         capture_output=True, text=True)
    if out.returncode != 0:
        fail("lesson numbers could not be resolved from the JSON beside each PDF:\n%s"
             % (out.stdout or out.stderr))
    rows = []
    for line in out.stdout.splitlines():
        if not line.strip():
            continue
        num, path = line.split("\t")[:2]
        rows.append((int(num), path))
    return sorted(rows)


def seed_lessons(zf):
    """{n: member name} for the seed's own lesson members, and the naming shape."""
    members = {}
    for n in zf.namelist():
        m = LESSON_RE.match(n)
        if m:
            members[int(m.group(1))] = n
    return members


def offset(members):
    """How far the seed's member numbers sit above its lesson positions.

    A pack whose members are L2..L19 for lessons 1..18 is offset by one; the position
    is what carries the lesson, and the name is only a name.
    """
    if not members:
        return 0
    nums = sorted(members)
    return nums[0] - 1


def member_for(position, members, off):
    """The seed member name a lesson at this position must be written under."""
    want = position + off
    if want in members:
        return members[want]
    fail("the seed carries no member numbered L%d to hold lesson %d (members: L%s)"
         % (want, position, ",".join(str(k) for k in sorted(members))))


def merge(pdfs):
    out = pymupdf.open()
    for p in pdfs:
        src = pymupdf.open(p)
        out.insert_pdf(src)
        src.close()
    data = out.tobytes(garbage=3, deflate=True)
    pages = out.page_count
    out.close()
    return data, pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True, help="the pack to take its structure from")
    ap.add_argument("--lessons", required=True, help="directory of the new lesson PDFs")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--chapter", required=True)
    ap.add_argument("--part", required=True)
    ap.add_argument("--out", required=True, help="where the assembled pack is written")
    ap.add_argument("--tree", default="", help="optional site tree, only to refuse an --out inside it")
    a = ap.parse_args()

    if not os.path.isfile(a.seed):
        fail("no seed pack at %s" % a.seed)
    if not os.path.isdir(a.lessons):
        fail("no lesson directory at %s" % a.lessons)
    out = os.path.abspath(a.out)
    if os.path.exists(out):
        fail("%s already exists - an assembled pack is written to a new path, never over one" % out)
    if a.tree:
        for d in ("packs", "paid-packs"):
            guard = os.path.join(os.path.abspath(a.tree), d) + os.sep
            if out.startswith(guard):
                fail("--out is inside %s; this script assembles, it does not publish" % guard)

    rows = lesson_numbers(a.lessons)
    if not rows:
        fail("no lessons in %s" % a.lessons)
    nums = [n for n, _ in rows]
    if nums != list(range(1, len(nums) + 1)):
        fail("the lessons are numbered %s, not 1..%d - a gap is not a renumber"
             % (nums, len(nums)))

    zf = zipfile.ZipFile(a.seed)
    members = seed_lessons(zf)
    if not members:
        fail("the seed carries no Lessons/L*_EN.pdf members")
    if len(members) != len(rows):
        fail("the seed carries %d lessons and the source has %d - a count change is not a "
             "renumber, so this part needs a person" % (len(members), len(rows)))
    off = offset(members)
    if off:
        print("seed naming: offset by %d (lesson 1 is %s)" % (off, members[1 + off]))

    written = {}
    for pos, (num, path) in enumerate(rows, 1):
        written[pos] = member_for(pos, members, off)

    st = {pos: pdf_stats(path) for pos, (num, path) in enumerate(rows, 1)}
    titles = {}
    for pos, (num, path) in enumerate(rows, 1):
        meta = os.path.splitext(path)[0] + ".json"
        title = ""
        if os.path.isfile(meta):
            try:
                j = json.load(open(meta, encoding="utf-8"))
                title = ((j.get("meta") or {}).get("title") or j.get("title") or "").strip()
            except Exception:
                title = ""
        if not title:
            fail("lesson %d (%s) has no title in the JSON beside it" % (num, os.path.basename(path)))
        titles[pos] = title

    merged_data, merged_pages = merge([p for _, p in rows])
    total = sum(s["pages"] for s in st.values())
    if merged_pages != total:
        fail("the merged document is %d pages and its lessons are %d - refusing to write it"
             % (merged_pages, total))

    delivery = ["# %s ch%s p%s - assembled pack" % (a.subject, a.chapter, a.part), "",
                "| lesson | file | pages | sha256 |", "| --- | --- | --- | --- |"]
    for pos, (num, path) in enumerate(rows, 1):
        h = hashlib.sha256(open(path, "rb").read()).hexdigest()
        delivery.append("| %d | %s | %d | %s |" % (pos, os.path.basename(path), st[pos]["pages"], h))
    delivery += ["", "merged: %d pages, the sum of the %d lessons above." % (merged_pages, len(rows)), ""]

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    replaced = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for item in zf.infolist():
            name = item.filename
            if name in written.values():
                pos = [p for p, n in written.items() if n == name][0]
                zo.writestr(name, open(rows[pos - 1][1], "rb").read())
                replaced += 1
                continue
            data = zf.read(name)
            if name == "lessons.json":
                try:
                    lj = json.loads(data)
                except Exception:
                    lj = []
                by_pos = {(e.get("n") if e.get("n") is not None else e.get("lesson")): e
                          for e in lj if isinstance(e, dict)}
                new = []
                for pos in range(1, len(rows) + 1):
                    e = dict(by_pos.get(pos) or {})
                    # two shapes are in the library: {"n": ...} and {"lesson": ...}. The number
                    # is written under whichever key the pack already uses, and n is added too.
                    if "lesson" in e:
                        e["lesson"] = pos
                    e["n"] = pos
                    e["title_en"] = titles[pos]
                    e.setdefault("title_ar", "")
                    e["en"] = written[pos]
                    e["words_en"] = st[pos]["words"]
                    e.setdefault("words_ar", 0)
                    # pages and bytes are part of the record too: on 17 Dec 2026 every pack
                    # assembled before this line carried rows with no page count, so the
                    # catalogue and the pack disagreed about how long a lesson was.
                    e["pages"] = st[pos]["pages"]
                    e["bytes"] = os.path.getsize(rows[pos - 1][1])
                    new.append(e)
                data = json.dumps(new, ensure_ascii=False, indent=1).encode("utf-8")
            elif name == "manifest.json":
                try:
                    j = json.loads(data)
                except Exception:
                    j = {}
                j["lessons"] = len(rows)
                j["lessons_listed"] = len(rows)
                j["partial"] = False
                data = json.dumps(j, ensure_ascii=False, indent=1).encode("utf-8")
            elif name.lower() == "merged_en.pdf":
                data = merged_data
            zo.writestr(name, data)
        zo.writestr("DELIVERY.md", "\n".join(delivery).encode("utf-8"))
    zf.close()

    size = os.path.getsize(out)
    print("assembled : %s" % out)
    print("lessons   : %d replaced under the seed's names (%s .. %s)"
          % (replaced, written[1], written[len(rows)]))
    print("merged    : %d pages = %d lesson pages" % (merged_pages, total))
    print("pack      : %d bytes (%.2f MiB)" % (size, size / 1048576.0))
    print("nothing was published: this is a file, not a deploy")


if __name__ == "__main__":
    main()
