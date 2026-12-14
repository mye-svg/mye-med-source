#!/usr/bin/env python3
"""Measure every subject index against its files, one row at a time, and keep the measurements.

The subject indexes carry word counts and page counts nobody has checked. This walks them all and
answers, per subject: how many rows, how many numbers disagree with the file, how many could not be
measured at all, and the worst disagreement.

It caches each measurement so a run can be stopped and continued: measuring 17,000 PDFs takes longer
than one sitting, and measuring the same file twice is waste.

    tools/index/sweep_indexes.py --root <mirror> --budget 100
    tools/index/sweep_indexes.py --root <mirror> --report      # print what is known so far
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from words import pdf_stats  # noqa: E402
from check_index import Resolver  # noqa: E402

CACHE = "/tmp/index-sweep-cache.json"


def load_cache(path):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(path, cache):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    os.replace(tmp, path)


def rows_of(index_path):
    with open(index_path, encoding="utf-8") as f:
        data = json.load(f)
    subject = os.path.basename(index_path).rsplit(".", 1)[0]
    for ch, cv in (data.get("chapters") or {}).items():
        for pn, pv in (cv.get("parts") or {}).items():
            for lesson in (pv.get("lessons") or []):
                yield subject, ch, pn, lesson


def measure(root, subject, ch, pn, lesson):
    """{'pages':int|None,'words_en':int|None,'words_ar':int|None,'why':str|None}"""
    r = Resolver(root, subject)
    out = {"pages": None, "words_en": None, "words_ar": None, "why": None}
    try:
        en = lesson.get("en")
        path, tmp = r.find(en, ch, pn)
        if not path:
            out["why"] = "no file: %s is not in the tree and not in the part's pack zip" % (en or "(none)")
            return out
        try:
            st = pdf_stats(path)
            out["pages"] = st["pages"]
            out["words_en"] = st["words"]
        finally:
            if tmp:
                os.unlink(path)
        ar = lesson.get("ar")
        if ar:
            apath, atmp = r.find(ar, ch, pn)
            if apath:
                try:
                    out["words_ar"] = pdf_stats(apath)["words"]
                finally:
                    if atmp:
                        os.unlink(apath)
            else:
                out["why"] = "Arabic file named but not found"
    finally:
        r.close()
    return out


def main(root, budget, report_only, cache_path):
    cache = load_cache(cache_path)
    started = time.time()
    indexes = sorted(f for f in os.listdir(os.path.join(root, "packs", "index"))
                     if f.endswith(".json") and not f.endswith("-planned.json"))
    done_now = 0
    for name in indexes:
        path = os.path.join(root, "packs", "index", name)
        for subject, ch, pn, lesson in rows_of(path):
            key = "%s|%s|%s|%s" % (name, ch, pn, lesson.get("n"))
            if key in cache:
                continue
            if report_only:
                break
            if time.time() - started > budget:
                print("budget reached: %d measurements this run" % done_now)
                save_cache(cache_path, cache)
                print("remaining unmeasured rows: %d" % remaining(root, cache))
                return 0
            cache[key] = measure(root, subject, ch, pn, lesson)
            done_now += 1
        if report_only:
            break
    save_cache(cache_path, cache)
    if not report_only:
        print("measured %d rows this run" % done_now)
    summarise(root, cache)
    return 0


def remaining(root, cache):
    n = 0
    for name in os.listdir(os.path.join(root, "packs", "index")):
        if not name.endswith(".json") or name.endswith("-planned.json"):
            continue
        for subject, ch, pn, lesson in rows_of(os.path.join(root, "packs", "index", name)):
            if "%s|%s|%s|%s" % (name, ch, pn, lesson.get("n")) not in cache:
                n += 1
    return n


def summarise(root, cache):
    print("%-22s %5s %5s %5s %5s  %s" % ("index", "rows", "meas", "agree", "diff", "worst disagreement"))
    for name in sorted(f for f in os.listdir(os.path.join(root, "packs", "index"))
                       if f.endswith(".json") and not f.endswith("-planned.json")):
        rows = meas = agree = diff = unmeas = 0
        worst = None
        for subject, ch, pn, lesson in rows_of(os.path.join(root, "packs", "index", name)):
            rows += 1
            m = cache.get("%s|%s|%s|%s" % (name, ch, pn, lesson.get("n")))
            if m is None:
                continue
            if m.get("why"):
                unmeas += 1
                continue
            meas += 1
            bad = False
            for key, got in (("pages", m.get("pages")), ("words_en", m.get("words_en"))):
                if got is None or lesson.get(key) in (None, 0):
                    continue
                if lesson[key] != got:
                    bad = True
                    delta = abs(lesson[key] - got)
                    if worst is None or delta > worst[0]:
                        worst = (delta, ch, pn, lesson.get("n"), key, lesson[key], got)
            if bad:
                diff += 1
            else:
                agree += 1
        flag = ""
        if rows and meas < rows:
            flag = " (%d could not be measured)" % (rows - meas)
        w = ("ch%s p%s L%s %s %s -> %s" % worst[1:]) if worst else "-"
        print("%-22s %5d %5d %5d %5d  %s%s" % (name, rows, meas, agree, diff, w, flag))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--budget", type=int, default=90)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--cache", default=CACHE)
    a = ap.parse_args()
    sys.exit(main(a.root, a.budget, a.report, a.cache))
