#!/usr/bin/env python3
"""One reader for both shapes of Bank/question_bank.json.

Shape A ("counts"):  {"total": 265, "mcq": 168, "short": 97, "items": [265 items], "sources": {...}}
Shape B ("lists"):   {"counts": {"mcq": 216, "short": 0, "essay": 0},
                      "mcq": [216 items], "short": [], "essay": []}

Both are legitimate. Counting by reading only one shape reports the other as
zero, which is how hist parts came back as "0 questions" while their packs
carried 265-346 items. Count from the item lists when they exist, and fall
back to the declared counts only when no list is present; report which
number came from which source so a declared count is never mistaken for a
counted one.

Usage:
  read_bank.py --pack packs/hist-ch1-p1.zip
  read_bank.py --tree /tmp/d_drama --json > /tmp/bank_audit.json
"""
import argparse
import json
import os
import sys
import zipfile

BANK_MEMBER = "Bank/question_bank.json"


def _as_list(v):
    return v if isinstance(v, list) else []


def _as_int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


SHORT_TYPES = {"short", "short_answer", "sa", "written"}


def _count_types(items):
    """Split an items[] pool by its own `type` field. Returns (mcq, short, essay)."""
    mcq = short = essay = 0
    for it in items:
        t = str(it.get("type", "mcq")).strip().lower() if isinstance(it, dict) else "mcq"
        if t in SHORT_TYPES:
            short += 1
        elif t in ("essay", "long"):
            essay += 1
        else:
            mcq += 1
    return mcq, short, essay


def read_bank_bytes(raw):
    """Return a normalized record for one question_bank.json body.

    Four shapes are in circulation, all legitimate:
      B  {"counts": {...}, "mcq": [...], "short": [...], "essay": [...]}   854 packs
      C  {"mcq_count": n, "short_count": n, "total": n, "items": [...]}     13
      A  {"total": n, "mcq": n, "short": n, "items": [...]}                  7
      D  {"meta": {...}, "items": [...]}                                     6
    Count from the item pool whenever there is one; the declared numbers are
    only a fallback, and `source` says which you got.
    """
    d = json.loads(raw)
    if isinstance(d, list):
        mcq, short, essay = _count_types(d)
        return {"shape": "bare-list", "items": len(d), "mcq": mcq, "short": short,
                "essay": essay, "source": "counted", "declared": None,
                "part_title": None}

    meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
    counts = d.get("counts") if isinstance(d.get("counts"), dict) else {}
    items = d.get("items") if isinstance(d.get("items"), list) else []
    lists = {k: (d.get(k) if isinstance(d.get(k), list) else []) for k in ("mcq", "short", "essay")}

    declared_total = _as_int(d.get("total"))
    if declared_total is None:
        declared_total = _as_int(counts.get("mcq"))

    if items:
        mcq, short, essay = _count_types(items)
        # explicit declarations win over type inference where they exist
        mcq = _as_int(d.get("mcq_count")) or _as_int(counts.get("mcq")) or mcq
        short = _as_int(d.get("short_count")) or _as_int(counts.get("short")) or short
        essay = _as_int(counts.get("essay")) or essay
        shape = "items+counts"
        source = "counted"
        total = len(items)
    elif any(lists.values()):
        mcq, short, essay = len(lists["mcq"]), len(lists["short"]), len(lists["essay"])
        total = mcq + short + essay
        shape = "lists+counts"
        source = "counted"
    else:
        mcq = _as_int(d.get("mcq_count")) or _as_int(d.get("mcq"))
        short = _as_int(d.get("short_count")) or _as_int(d.get("short"))
        essay = _as_int(d.get("essay"))
        total = declared_total if declared_total is not None else (mcq or 0) + (short or 0) + (essay or 0)
        shape = "declared-only"
        source = "declared"

    title = d.get("part_title") or d.get("title") or meta.get("part_en")
    return {"shape": shape, "items": total, "mcq": mcq, "short": short,
            "essay": essay, "source": source, "declared": declared_total,
            "part_title": title}


def read_pack_zip(path):
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.replace("\\", "/").endswith(BANK_MEMBER)]
            if not names:
                return None
            return read_bank_bytes(z.read(names[0]))
    except (zipfile.BadZipFile, json.JSONDecodeError, KeyError, OSError) as e:
        return {"error": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack")
    ap.add_argument("--tree")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.pack:
        r = read_pack_zip(a.pack)
        print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else r)
        return 0 if r and "error" not in r else 1

    if not a.tree:
        ap.error("need --pack or --tree")

    packs_dir = os.path.join(a.tree, "packs")
    out = {}
    for name in sorted(os.listdir(packs_dir)):
        if not name.endswith(".zip"):
            continue
        r = read_pack_zip(os.path.join(packs_dir, name))
        if r is not None:
            out[name] = r

    if a.json:
        json.dump(out, sys.stdout, ensure_ascii=False)
    else:
        shapes = {}
        for k, v in out.items():
            shapes[v.get("shape", "error")] = shapes.get(v.get("shape", "error"), 0) + 1
        print(f"packs with {BANK_MEMBER}: {len(out)}")
        for s, n in sorted(shapes.items()):
            print(f"  {s}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
