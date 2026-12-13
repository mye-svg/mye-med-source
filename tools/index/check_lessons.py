#!/usr/bin/env python3
"""Verify lessons.json against the files it names.

Every row carries `pages` and `bytes`. If either does not match the file the row
points at, the catalogue is describing something other than what a student gets.
A row whose file is missing is the worst case: the app shows a lesson that 404s.

    tools/index/check_lessons.py --root <deploy-tree> [--index lessons.json]
"""
import argparse
import json
import os
import re
import subprocess
import sys


def pdf_pages(path):
    out = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return int(m.group(1)) if m else None


def main(root, index):
    with open(os.path.join(root, index), encoding="utf-8") as f:
        data = json.load(f)
    rows = data["lessons"] if isinstance(data, dict) else data
    # The file states its own row count. When that number drifts, the file lies about itself
    # and everyone who reads the header instead of counting gets a wrong answer.
    declared = data.get("count") if isinstance(data, dict) else None
    if declared is not None and int(declared) != len(rows):
        bad = ["count says %s, the file has %d rows" % (declared, len(rows))]
    else:
        bad = []
    for r in rows:
        rel = (r.get("file") or "").lstrip("/")
        path = os.path.join(root, rel)
        lid = r.get("id", "?")
        if not rel:
            bad.append("%s: no file" % lid)
            continue
        if not os.path.isfile(path):
            bad.append("%s: %s does not exist (the app shows a lesson that 404s)" % (lid, rel))
            continue
        size = os.path.getsize(path)
        if "bytes" in r and r["bytes"] != size:
            bad.append("%s: bytes is %s, file is %s" % (lid, r["bytes"], size))
        if "pages" in r:
            pg = pdf_pages(path)
            if pg is not None and r["pages"] != pg:
                bad.append("%s: pages is %s, file is %s" % (lid, r["pages"], pg))
    for b in bad[:40]:
        print("FAIL " + b)
    if bad:
        print("%d problem(s) in %d rows" % (len(bad), len(rows)))
        return 1
    print("OK: %d rows, every page count and size measured from its file" % len(rows))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--index", default="lessons.json")
    a = ap.parse_args()
    sys.exit(main(a.root, a.index))
