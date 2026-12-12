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

MEASURED = ("words_en", "words_ar", "pages")


def check(root, index_path, write):
    with open(index_path, encoding="utf-8") as f:
        data = json.load(f)
    problems = []
    rows = 0
    for ch, chv in data.get("chapters", {}).items():
        for pn, pv in chv.get("parts", {}).items():
            for lesson in pv.get("lessons", []):
                rows += 1
                where = "ch%s p%s L%s" % (ch, pn, lesson.get("n"))
                en = lesson.get("en")
                if not en:
                    problems.append("%s: no file named" % where)
                    continue
                path = os.path.join(root, en.lstrip("/"))
                if not os.path.isfile(path):
                    problems.append("%s: %s does not exist" % (where, en))
                    continue
                st = pdf_stats(path)
                want = {"words_en": st["words"], "pages": st["pages"]}
                for key, val in want.items():
                    if key not in lesson:
                        problems.append("%s: %s missing (measured %s)" % (where, key, val))
                    elif lesson[key] != val:
                        problems.append("%s: %s is %s, file says %s" % (where, key, lesson[key], val))
                    elif write:
                        pass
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
                            lesson["words_ar"] = a["words"]
                        elif lesson.get("words_ar") != a["words"]:
                            problems.append("%s: words_ar is %s, file says %s"
                                            % (where, lesson.get("words_ar"), a["words"]))
                elif "words_ar" in lesson:
                    problems.append("%s: words_ar with no Arabic file behind it" % where)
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
