#!/usr/bin/env python3
"""The served-catalogue debt may only go down.

check_served.py --baseline refuses any finding that is absent from the
baseline file, or worse than the value recorded there. That stops a NEW fault
from shipping. It does not stop the other way of silencing one: adding a line
to the baseline file. So the file's length is capped by a separate, dated
record, and a longer file is refused here, before check_served ever reads it.

When the debt shrinks, this prints the new lower number and the file to write
next; it never edits the baseline itself. Raising the ceiling is a decision,
not a maintenance step: it means adding a dated record that says why.

Usage:
  check_debt_ceiling.py --baseline /tmp/mye/served-baseline.json \
                        --record /tmp/mye/served-debt-ceiling.json
"""
import argparse
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--record", required=True)
    ap.add_argument("--quiet-when-lower", action="store_true")
    a = ap.parse_args()

    if not os.path.isfile(a.baseline):
        print("DEBT CEILING: no baseline at %s - nothing carried, every finding is new" % a.baseline)
        return 0
    if not os.path.isfile(a.record):
        print("DEBT CEILING REFUSED: no ceiling record at %s." % a.record)
        print("  A baseline with no recorded ceiling can be edited to absorb any fault.")
        print("  Write the record: {\"file\": \"<baseline name>\", \"ceiling\": N, \"set_at\": \"YYYY-MM-DD\", \"sha256\": \"<sha>\"}")
        return 2

    try:
        findings = json.load(open(a.baseline, encoding="utf-8"))
    except json.JSONDecodeError as e:
        print("DEBT CEILING REFUSED: baseline is not JSON (%s)" % e)
        return 3
    if not isinstance(findings, list):
        print("DEBT CEILING REFUSED: baseline is %s, not a list of findings" % type(findings).__name__)
        return 3

    rec = json.load(open(a.record, encoding="utf-8"))
    ceiling = rec.get("ceiling")
    if not isinstance(ceiling, int):
        print("DEBT CEILING REFUSED: the record has no integer ceiling")
        return 3

    n = len(findings)
    if n > ceiling:
        print("DEBT CEILING REFUSED: the baseline carries %d finding(s) but the ceiling is %d (set %s, %s)."
              % (n, ceiling, rec.get("set_at", "?"), rec.get("file", "?")))
        print("  The debt may only go down. A new fault is fixed, not listed.")
        return 1
    if n < ceiling:
        if not a.quiet_when_lower:
            print("DEBT CEILING: %d carried, down from %d. Write the new dated record when this lands."
                  % (n, ceiling))
    else:
        print("DEBT CEILING: %d carried, at the ceiling set %s. The debt may only go down."
              % (n, rec.get("set_at", "?")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
