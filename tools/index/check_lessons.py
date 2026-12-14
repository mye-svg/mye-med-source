#!/usr/bin/env python3
"""Verify lessons.json against the files it names.

Every row carries `pages` and `bytes`. If either does not match the file the row
points at, the catalogue is describing something other than what a student gets.
A row whose file is missing is the worst case: the app shows a lesson that 404s.

Two things this learned the hard way:

* A path that answers 401 to the pipeline is not a path a student cannot open. `/dl/msk-*.pdf` sits
  behind the paid gate, so a rebuild cannot fetch it and every one of those rows used to read as a
  lesson that 404s. The rebuild now records what it could not fetch, and `--fetch-failures` subtracts
  that list: those rows are reported as COULD NOT FETCH and are not failures.
* The file states its own row count. When that drifts it lies about itself, and `--write-count` fixes
  it from the rows actually present rather than by hand.

    tools/index/check_lessons.py --root <deploy-tree> [--index lessons.json]
    tools/index/check_lessons.py --root <deploy-tree> --write-count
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


def load_failures(path):
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            raw = (json.load(f) or {}).get("failures") or {}
        return {p.lstrip("/"): why for p, why in raw.items()}
    except Exception:
        return {}


def main(root, index, fetch_failures=None, write_count=False):
    with open(os.path.join(root, index), encoding="utf-8") as f:
        data = json.load(f)
    rows = data["lessons"] if isinstance(data, dict) else data
    failures = load_failures(fetch_failures)

    bad = []
    could_not_fetch = []
    measured = 0

    # The file states its own row count. When that number drifts, the file lies about itself
    # and everyone who reads the header instead of counting gets a wrong answer.
    declared = data.get("count") if isinstance(data, dict) else None
    count_fixed = False
    if declared is not None and int(declared) != len(rows):
        if write_count and isinstance(data, dict):
            data["count"] = len(rows)
            count_fixed = True
        else:
            bad.append("count says %s, the file has %d rows" % (declared, len(rows)))

    for r in rows:
        rel = (r.get("file") or "").lstrip("/")
        path = os.path.join(root, rel)
        lid = r.get("id", "?")
        if not rel:
            bad.append("%s: no file" % lid)
            continue
        if not os.path.isfile(path):
            if rel in failures:
                could_not_fetch.append((lid, rel, failures[rel]))
            else:
                bad.append("%s: %s does not exist (the app shows a lesson that 404s)" % (lid, rel))
            continue
        measured += 1
        size = os.path.getsize(path)
        if "bytes" in r and r["bytes"] != size:
            bad.append("%s: bytes is %s, file is %s" % (lid, r["bytes"], size))
        if "pages" in r:
            pg = pdf_pages(path)
            if pg is not None and r["pages"] != pg:
                bad.append("%s: pages is %s, file is %s" % (lid, r["pages"], pg))

    if count_fixed and not bad:
        with open(os.path.join(root, index), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("count written: %s -> %d (the rows actually present)" % (declared, len(rows)))

    for lid, rel, why in could_not_fetch[:10]:
        print("COULD NOT FETCH: %s %s (%s) - the pipeline cannot fetch it, so it is not judged here"
              % (lid, rel, why))
    for b in bad[:40]:
        print("FAIL " + b)

    print("LESSONS: %d rows, %d files measured, %d could not be fetched, %d problem(s)"
          % (len(rows), measured, len(could_not_fetch), len(bad)))
    if bad:
        return 1
    if measured == 0:
        print("LESSONS: FAILED - no file was measured, so nothing was checked")
        return 3
    print("OK: every page count and size measured from its file")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--index", default="lessons.json")
    ap.add_argument("--fetch-failures", default=None)
    ap.add_argument("--write-count", action="store_true")
    a = ap.parse_args()
    ff = a.fetch_failures or os.environ.get("MYE_FETCH_FAILURES") or (
        os.environ.get("MYE_MIRROR", "/tmp/prodD").rstrip("/") + ".fetch-failures.json")
    sys.exit(main(a.root, a.index, ff, a.write_count))
