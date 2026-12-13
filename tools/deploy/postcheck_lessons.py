#!/usr/bin/env python3
"""After a deploy, check what the site actually serves against what was intended.

The deploy step has no memory of intent, so a wrong tree ships silently: rows nobody
staged went live for a minute because a staged tree shared its lessons.json with the
tree it was copied from, and the only reason it was caught was a failed `cp`. This
reads the live file back and fails on the two things that matter:

  --expect-rows N     the live row count must be exactly N
  --prev FILE         the previous live file: no row may disappear (deleting a lesson
                      needs the owner's approval), and every added id is printed

    tools/deploy/postcheck_lessons.py --live /tmp/live.json --expect-rows 177 --prev /tmp/prev.json
"""
import argparse
import json
import sys


def rows(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d["lessons"] if isinstance(d, dict) else d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", required=True)
    ap.add_argument("--expect-rows", type=int)
    ap.add_argument("--prev")
    a = ap.parse_args()
    live = rows(a.live)
    print("live lessons.json: %d rows" % len(live))
    bad = 0
    if a.expect_rows is not None and len(live) != a.expect_rows:
        print("POSTCHECK FAIL: expected %d rows, the site serves %d" % (a.expect_rows, len(live)))
        bad = 1
    if a.prev:
        before = {r["id"] for r in rows(a.prev)}
        after = {r["id"] for r in live}
        removed = sorted(before - after)
        added = sorted(after - before)
        for r in removed:
            print("POSTCHECK FAIL: row disappeared: %s" % r)
            bad = 1
        if added:
            print("added: " + ", ".join(added))
        else:
            print("added: nothing")
        print("removed: %d, added: %d" % (len(removed), len(added)))
    if bad:
        print("POSTCHECK FAILED")
        return 1
    print("POSTCHECK OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
