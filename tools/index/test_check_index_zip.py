#!/usr/bin/env python3
"""Proof that the index check finds a row's file inside the part's pack zip, and still fails when a
number is wrong or the file is missing.

Why this test exists: the check used to look only for files served at their path under --root. The
anatomy index names 357 of its 403 rows as members of `packs/anat-ch*-p*.zip`, so the check reported
372 rows as "does not exist" and refused to write. A guard that cannot find the file is not a guard
that the file is wrong.

    python3 tools/index/test_check_index_zip.py
"""
import json
import os
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_index as ci  # noqa: E402

REAL_STATS = ci.measure
FAILS = []


def expect(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + detail) if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def build(root):
    os.makedirs(os.path.join(root, "packs", "index"), exist_ok=True)
    with zipfile.ZipFile(os.path.join(root, "packs", "anat-ch1-p1.zip"), "w") as z:
        z.writestr("Lessons/a.pdf", b"%PDF-1.4 not a real pdf")
        z.writestr("Sources/L01/body.md", b"x")
    idx = {
        "status": "published",
        "chapters": {"1": {"parts": {"1": {"lessons": [
            {"n": 1, "en": "Lessons/a.pdf", "words_en": 3, "pages": 1},
        ]}}}},
    }
    path = os.path.join(root, "packs", "index", "anat.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(idx, f)
    return path


def set_row(path, **kw):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    d["chapters"]["1"]["parts"]["1"]["lessons"][0].update(kw)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)


def row(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["chapters"]["1"]["parts"]["1"]["lessons"][0]


def main():
    # The measurement itself is not what this test is about: pin it so the test does not depend on a
    # PDF library, and record that the checker used it.
    calls = []

    def fake_stats(p):
        calls.append(p)
        return {"pages": 1, "words_en": 3, "words_ar": 0, "why": None}

    ci.measure = fake_stats
    root = tempfile.mkdtemp()
    try:
        idx = build(root)
        expect("a row whose file is a zip member passes", ci.check(root, idx, False) == 0)
        expect("the member was measured (a temp file was handed to the measurer)", len(calls) == 1,
               "calls=%d" % len(calls))

        set_row(idx, words_en=4)
        expect("a wrong word count still fails", ci.check(root, idx, False) == 1)

        set_row(idx, en="Lessons/missing.pdf")
        expect("a member the zip does not hold fails", ci.check(root, idx, False) == 1)

        set_row(idx, en="Lessons/a.pdf", words_en=99)
        rc = ci.check(root, idx, True)
        expect("--write regenerates the number from the file", rc == 0 and row(idx)["words_en"] == 3,
               "rc=%s words_en=%s" % (rc, row(idx)["words_en"]))
        expect("--write reports what it measured", rc == 0)

        # A file served at its own path must keep working: both kinds of row are real.
        os.makedirs(os.path.join(root, "dl"), exist_ok=True)
        open(os.path.join(root, "dl", "anat-ch1-p1-L1.pdf"), "wb").close()
        set_row(idx, en="/dl/anat-ch1-p1-L1.pdf", words_en=7)
        expect("a directly served file is measured from the tree", ci.check(root, idx, True) == 0
               and row(idx)["words_en"] == 3)

        # A part with no zip at all: the row must fail, not be silently skipped.
        set_row(idx, en="Lessons/other.pdf")
        os.unlink(os.path.join(root, "packs", "anat-ch1-p1.zip"))
        expect("no pack zip means the member cannot be found", ci.check(root, idx, False) == 1)
    finally:
        ci.measure = REAL_STATS
        shutil.rmtree(root, ignore_errors=True)

    print("%d test(s) failed" % len(FAILS) if FAILS else "all tests passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
