#!/usr/bin/env python3
"""Rewrite every subject index from the files, under one definition, keeping every old value.

The rule lives in measure.py: PyMuPDF, Latin tokens only, and a row where the two engines differ by
more than 5 percent is unmeasurable and keeps its old number, marked.

Nothing is destroyed. Every value this changes is copied to the sidecar first, keyed by index and row,
with what it was and what it became, so the previous state is recoverable by reading one file.

A row that cannot be measured keeps its numbers and gains `unverified` saying why. A later pass must
never write a zero there to make a count look clean: zero is a claim about the content, and nobody
measured this content.

    tools/index/regenerate_indexes.py --root <mirror> --budget 100
    tools/index/regenerate_indexes.py --root <mirror> --report
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_index import Resolver  # noqa: E402
from measure import ENGINE, RULE, measure  # noqa: E402

CACHE = "/tmp/regenerate-cache.json"
SIDECAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "superseded-numbers.json")


def load(path, default):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def indexes(root):
    d = os.path.join(root, "packs", "index")
    return sorted(f for f in os.listdir(d) if f.endswith(".json") and not f.endswith("-planned.json"))


def rows_of(data):
    """Walk the dict that will be written, never a second copy read back from disk.

    This used to take a path and re-read the file, so every change was made to objects that were then
    thrown away: the write pass dumped the original data and the sidecar recorded changes that never
    landed. Read once, change those objects, write the same objects.
    """
    for ch, cv in (data.get("chapters") or {}).items():
        for pn, pv in (cv.get("parts") or {}).items():
            for lesson in (pv.get("lessons") or []):
                yield ch, pn, lesson


def main(root, budget, write, report_only):
    cache = load(CACHE, {})
    sidecar = load(SIDECAR, {"engine": ENGINE, "rule": RULE, "recorded_on": "2026-12-14",
                             "note": "Every value this pass replaced, keyed by index and row, with the "
                                     "old value, the new one and the reason.", "replaced": {}})
    started = time.time()
    done = 0
    for name in indexes(root):
        path = os.path.join(root, "packs", "index", name)
        subject = name.rsplit(".", 1)[0]
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        changed = False
        for ch, pn, lesson in rows_of(data):
            key = "%s|%s|%s|%s" % (name, ch, pn, lesson.get("n"))
            if key not in cache:
                if report_only:
                    continue
                if time.time() - started > budget:
                    save(CACHE, cache)
                    print("budget reached: %d measurements this run, %d rows still unmeasured"
                          % (done, count_missing(root, cache)))
                    return 0
                cache[key] = measure_file(root, subject, ch, pn, lesson)
                done += 1
            m = cache[key]
            if m.get("why"):
                if lesson.get("unverified") != m["why"]:
                    changed = True
                lesson["unverified"] = m["why"]
                lesson["measured_by"] = None
                continue
            if lesson.pop("unverified", None) is not None:
                changed = True
            old = {"words_en": lesson.get("words_en"), "pages": lesson.get("pages"),
                   "words_ar": lesson.get("words_ar")}
            new = {"words_en": m["words_en"], "pages": m["pages"]}
            if m.get("words_ar") is not None and lesson.get("ar"):
                new["words_ar"] = m["words_ar"]
            if any(old.get(k) != v for k, v in new.items()):
                sidecar["replaced"].setdefault(name, {})["ch%s p%s L%s" % (ch, pn, lesson.get("n"))] = {
                    "row": "ch%s p%s L%s" % (ch, pn, lesson.get("n")), "file": lesson.get("en"),
                    "old": {k: old.get(k) for k in new}, "new": new}
            for k, v in new.items():
                if lesson.get(k) != v:
                    lesson[k] = v
                    changed = True
            if lesson.get("measured_by") != ENGINE:
                lesson["measured_by"] = ENGINE
                changed = True
        if write and changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
                f.write("\n")
    save(CACHE, cache)
    if write:
        save(SIDECAR, sidecar)
    if not report_only:
        print("measured %d rows this run, %d still unmeasured" % (done, count_missing(root, cache)))
    summarise(root, cache, sidecar)
    return 0


def measure_file(root, subject, ch, pn, lesson):
    r = Resolver(root, subject)
    try:
        path, tmp = r.find(lesson.get("en"), ch, pn)
        if not path:
            return {"why": "no file: %s is not in this tree and not in the part's pack zip"
                           % (lesson.get("en") or "(none)")}
        try:
            return measure(path)
        finally:
            if tmp:
                os.unlink(path)
    finally:
        r.close()


def count_missing(root, cache):
    n = 0
    for name in indexes(root):
        with open(os.path.join(root, "packs", "index", name), encoding="utf-8") as f:
            index_data = json.load(f)
        for ch, pn, lesson in rows_of(index_data):
            if "%s|%s|%s|%s" % (name, ch, pn, lesson.get("n")) not in cache:
                n += 1
    return n


def summarise(root, cache, sidecar):
    print("%-26s %5s %6s %8s %8s  %s" % ("index", "rows", "wrote", "unverif", "changed", "largest correction"))
    tot = {}
    for name in indexes(root):
        rows = wrote = unver = changed = 0
        worst = None
        with open(os.path.join(root, "packs", "index", name), encoding="utf-8") as f:
            index_data = json.load(f)
        for ch, pn, lesson in rows_of(index_data):
            rows += 1
            m = cache.get("%s|%s|%s|%s" % (name, ch, pn, lesson.get("n")))
            if m is None:
                continue
            if m.get("why"):
                unver += 1
                continue
            wrote += 1
            rep = (sidecar.get("replaced", {}).get(name) or {}).get(str(lesson.get("n")))
            if rep and "words_en" in rep["new"]:
                changed += 1
                old = rep["old"].get("words_en")
                new = rep["new"]["words_en"]
                if isinstance(old, int) and isinstance(new, int):
                    d = abs(new - old)
                    if worst is None or d > worst[0]:
                        worst = (d, rep["row"], old, new)
        tot[name] = (rows, wrote, unver, changed)
        w = ("%s %s -> %s" % (worst[1], worst[2], worst[3])) if worst else "-"
        print("%-26s %5d %6d %8d %8d  %s" % (name, rows, wrote, unver, changed, w))
    print("TOTAL rows %d, measured %d, unverifiable %d, rows changed %d"
          % (sum(v[0] for v in tot.values()), sum(v[1] for v in tot.values()),
             sum(v[2] for v in tot.values()), sum(v[3] for v in tot.values())))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--budget", type=int, default=90)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    sys.exit(main(a.root, a.budget, a.write, a.report))
