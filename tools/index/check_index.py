#!/usr/bin/env python3
"""Verify that every number in a lesson index is measured from the file it names.

Fails when:
  * a lesson row points at a file that does not exist under --root;
  * words_en / words_ar / pages do not match the file;
  * a row carries a number that was never measured (no matching file to check).

    tools/index/check_index.py --root . --index packs/index/anat.json
    tools/index/check_index.py --root . --index packs/index/anat.json --write
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from words import pdf_stats  # noqa: E402


def _resolve(root, sid, ch, pn, en):
    """Where a row's file actually lives.

    A row names either a published standalone download ("/dl/x.pdf", a path in the tree) or a
    member of its own part pack ("Lessons/L01_EN.pdf"). Joining the second shape onto the tree
    root made 17,264 legitimate rows read as missing files on 18 Dec 2026, so the pack is opened
    instead. Returns (path, tempdir-or-None, problem-or-None).
    """
    import tempfile, zipfile
    if en.startswith("/dl/") or en.startswith("/"):
        p = os.path.join(root, en.lstrip("/"))
        return (p, None, None) if os.path.isfile(p) else (None, None, "%s is not in the tree" % en)
    member = en.lstrip("/")
    for base in ("packs", "paid-packs"):
        zp = os.path.join(root, base, "%s-ch%s-p%s.zip" % (sid, ch, pn))
        if not os.path.isfile(zp):
            continue
        try:
            with zipfile.ZipFile(zp) as z:
                if member not in z.namelist():
                    return None, None, "%s is not a member of %s" % (en, os.path.basename(zp))
                d = tempfile.mkdtemp(prefix="idxchk-")
                out = os.path.join(d, os.path.basename(member))
                with z.open(member) as src, open(out, "wb") as dst:
                    dst.write(src.read())
                return out, d, None
        except Exception as e:
            return None, None, "%s: %s" % (os.path.basename(zp), e)
    return None, None, "no pack packs/%s-ch%s-p%s.zip for %s" % (sid, ch, pn, en)

MEASURED = ("words_en", "words_ar", "pages")


def check(root, index_path, write):
    with open(index_path, encoding="utf-8") as f:
        data = json.load(f)
    problems = []
    rows = 0
    fixed = 0
    sid = os.path.basename(index_path)[:-5]
    for ch, chv in data.get("chapters", {}).items():
        for pn, pv in chv.get("parts", {}).items():
            for lesson in pv.get("lessons", []):
                rows += 1
                where = "ch%s p%s L%s" % (ch, pn, lesson.get("n"))
                en = lesson.get("en")
                if not en:
                    problems.append("%s: no file named" % where)
                    continue
                path, tmp, why = _resolve(root, sid, ch, pn, en)
                if path is None:
                    problems.append("%s: %s" % (where, why))
                    continue
                st = pdf_stats(path)
                if tmp:
                    import shutil as _sh; _sh.rmtree(tmp, ignore_errors=True)
                want = {"words_en": st["words"], "pages": st["pages"]}
                for key, val in want.items():
                    if key not in lesson:
                        if write:
                            fixed += 1
                        else:
                            problems.append("%s: %s missing (measured %s)" % (where, key, val))
                    elif lesson[key] != val:
                        if write:
                            fixed += 1
                        else:
                            problems.append("%s: %s is %s, file says %s" % (where, key, lesson[key], val))
                if write:
                    lesson["words_en"] = st["words"]
                    lesson["pages"] = st["pages"]
                ar = lesson.get("ar")
                if ar:
                    ap = os.path.join(root, ar.lstrip("/"))
                    if not os.path.isfile(ap):
                        problems.append("%s: Arabic file %s does not exist" % (where, ar))
                    else:
                        a = pdf_stats(ap)
                        if write:
                            if lesson.get("words_ar") != a["words"]:
                                fixed += 1
                            lesson["words_ar"] = a["words"]
                        elif lesson.get("words_ar") != a["words"]:
                            problems.append("%s: words_ar is %s, file says %s"
                                            % (where, lesson.get("words_ar"), a["words"]))
                elif "words_ar" in lesson:
                    problems.append("%s: words_ar with no Arabic file behind it" % where)
    if write:
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("fixed %d number(s) from the files" % fixed)
    if write and not problems:
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("wrote %s (%d rows)" % (index_path, rows))
        return 0
    for p in problems[:40]:
        print("FAIL " + p)
    if problems:
        print("%d problem(s) in %d rows" % (len(problems), rows))
        return 1
    print("OK: %d rows, every number measured from its file" % rows)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--index", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    sys.exit(check(a.root, a.index, a.write))
