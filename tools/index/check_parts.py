#!/usr/bin/env python3
"""Check that a part is published only when it is whole.

A "Part 3" with 3 of 18 lessons looks more broken to a student than no part at
all. The catalogue under packs/index/<subject>.json says how many lessons a part
holds. This gate compares that against the rows in lessons.json:

  * every part whose row count differs from the catalogue, or whose expected
    count the catalogue does not state, is WARNED and counted;
  * a part that is NEW (it has no rows in the baseline, i.e. the live site) and
    is not whole is BLOCKED - that is the case that puts a fragment in front of
    a student.

Existing parts are only warned, because the index files still carry invented
counts and a hard block there would stop every publish. The counts printed here
are the measure of whether the catalogue is getting fixed or being lived with.

    tools/index/check_parts.py --root <deploy-tree> [--index lessons.json]
                              [--catalog packs/index] [--baseline <live lessons.json>]
                              [--log /tmp/part-gate-log.jsonl] [--json]

exit 0 = allowed (warnings only), exit 1 = a new part is not whole.
"""
import argparse
import json
import os
import sys
import time


def load_rows(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d["lessons"] if isinstance(d, dict) else d


def part_key(r):
    return (str(r.get("subject")), str(r.get("chapter")), str(r.get("part")))


def expected_counts(catalog_dir):
    """(subject, chapter, part) -> number of lessons the catalogue states, or None."""
    out = {}
    if not os.path.isdir(catalog_dir):
        return out
    for fn in sorted(os.listdir(catalog_dir)):
        if not fn.endswith(".json") or fn.endswith("-planned.json") or fn.endswith(".bak"):
            continue
        subj = fn[:-5]
        try:
            with open(os.path.join(catalog_dir, fn), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        for ch, chv in (d.get("chapters") or {}).items():
            for pn, pv in (chv.get("parts") or {}).items():
                lessons = pv.get("lessons")
                n = len(lessons) if isinstance(lessons, list) else None
                out[(subj, str(ch), str(pn))] = n
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--index", default="lessons.json")
    ap.add_argument("--catalog", default="packs/index")
    ap.add_argument("--baseline", default="")
    ap.add_argument("--log", default="/tmp/part-gate-log.jsonl")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    idx = os.path.join(a.root, a.index)
    if not os.path.isfile(idx):
        print("part gate: no %s - nothing to check" % a.index)
        return 0
    rows = load_rows(idx)
    exp = expected_counts(os.path.join(a.root, a.catalog))

    counts, numbers = {}, {}
    for r in rows:
        k = part_key(r)
        counts[k] = counts.get(k, 0) + 1
        numbers.setdefault(k, []).append(r.get("lesson"))

    baseline_parts = None
    if a.baseline:
        if os.path.isfile(a.baseline):
            baseline_parts = {part_key(r) for r in load_rows(a.baseline)}
        else:
            print("part gate: baseline %s not readable - new-part blocking skipped" % a.baseline)

    ok, warned, blocked = [], [], []
    for k in sorted(counts, key=lambda x: (x[0], int(x[1]) if x[1].isdigit() else 0,
                                           int(x[2]) if x[2].isdigit() else 0)):
        subj, ch, pn = k
        n = counts[k]
        e = exp.get(k)
        label = "%s ch%s p%s" % (subj, ch, pn)
        is_new = baseline_parts is not None and k not in baseline_parts
        if e is None:
            msg = "%s: %d rows, catalogue states no expected count" % (label, n)
            (blocked if is_new else warned).append(msg)
        elif n != e:
            msg = "%s: %d rows, catalogue says %d%s" % (
                label, n, e, "" if n < e else " (more rows than the part holds)")
            (blocked if is_new else warned).append(msg)
        else:
            ok.append(label)

    summary = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "parts": len(counts),
        "ok": len(ok),
        "warned": len(warned),
        "blocked": len(blocked),
        "baseline": bool(baseline_parts is not None),
        "warned_parts": warned,
        "blocked_parts": blocked,
    }
    try:
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(json.dumps(summary, ensure_ascii=False) + "\n")
    except OSError:
        pass

    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
    else:
        for m in warned:
            print("PART WARNING: " + m)
        for m in blocked:
            print("PART BLOCKED: " + m)
        print("part gate: %d parts, %d whole, %d warned, %d blocked (new incomplete)%s"
              % (len(counts), len(ok), len(warned), len(blocked),
                 "" if baseline_parts is not None else " [no baseline]"))
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
