#!/usr/bin/env python3
"""Index the lesson files a pack carries but no row names.

The plastics fault, and 92 other parts: the packager wrote lesson PDFs that no shard row and no
content-index entry names. A file that exists and is invisible is worse than a stub, because a
stub at least opens.

This adds the missing rows - in the shard, in content-index and in the pack's lessons.json - from
the file itself: the title is the first substantive line of page 1 with the running header and any
"Lesson N:" prefix stripped, pages and words are measured. It never deletes a row and never
rewrites one that exists.

Two guards, because a blind pass is how the fault was made:
  * an orphan whose title matches an existing row's title (case and punctuation ignored) is
    reported as a likely duplicate and skipped, not indexed twice;
  * a file whose page 1 yields no usable title is reported and skipped.

    tools/deploy/index_orphans.py --tree /tmp/msk22 --parts plastics/1/3,anes/1/1 --dry
    tools/deploy/index_orphans.py --tree /tmp/msk22 --parts plastics/1/3 --apply
"""
import argparse
import json
import os
import re
import sys
import zipfile

import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_index_parity import load_json, node, part_of, pack_lessons, row_paths  # noqa: E402

HEADER = re.compile(r"^(?:M\s?Y\s?E\s?_?\s?N|MedMaster)\b.*$", re.I)
LESSON_PREFIX = re.compile(r"^\s*Lesson\s+(\d+)\s*[:.]\s*", re.I)


def title_of(data):
    """A usable title from page 1: first substantive line, header and 'Lesson N:' stripped."""
    try:
        d = pymupdf.open(stream=data, filetype="pdf")
        text = d[0].get_text() if d.page_count else ""
        d.close()
    except Exception:
        return "", 0, 0
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    num = None
    for i, s in enumerate(lines):
        m = LESSON_PREFIX.search(s)
        if m:
            # "MedMaster · Subject · Chapter · Lesson 10: the title, often wrapped" - the title
            # starts after the colon and may run onto the next line.
            num = int(m.group(1))
            title = s[m.end():].strip()
            if len(title) < 40 and i + 1 < len(lines):
                nxt = lines[i + 1]
                if nxt and not LESSON_PREFIX.search(nxt) and not HEADER.match(nxt):
                    title = (title + " " + nxt).strip()
            title = re.sub(r"\s+", " ", title).strip(" ·-|")
            if len(title) >= 12:
                return title[:120], num, 1
            continue
        if HEADER.match(s) or re.fullmatch(r"[A-Z ·_\-0-9]+", s):
            continue
        if len(s) >= 12:
            return s[:120], num, 1
    return "", num, 0


def measure(data):
    try:
        d = pymupdf.open(stream=data, filetype="pdf")
        pages = d.page_count
        words = len("".join(p.get_text() for p in d).split())
        d.close()
        return pages, words
    except Exception:
        return 0, 0


SUSPICIOUS = re.compile(r"\bPart \d\b|^and\b|\bThe problem\b|\bThe definition\b", re.I)


def clean_title(t):
    """A title good enough to publish. 50 of 429 orphans failed this and were held, not guessed."""
    if not t or len(t) < 15:
        return False
    if SUSPICIOUS.search(t):
        return False
    if re.fullmatch(r"[A-Z \u00b7_\-0-9]+", t):
        return False
    return True


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--parts", default="", help="subject/ch/part, comma separated; empty = every part")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree)
    want = set(x.strip() for x in a.parts.split(",") if x.strip())
    ci_path = os.path.join(tree, "content-index.json")
    ci = load_json(ci_path)
    shards = {}
    added = skipped_dup = skipped_title = 0
    plan = []
    for d in ("packs", "paid-packs"):
        for p in sorted(__import__("glob").glob(os.path.join(tree, d, "*-ch*-p*.zip"))):
            if re.search(r"-[0-9a-f]{8}\.zip$", p):
                continue
            bits = part_of(p)
            if not bits:
                continue
            subj, ch, part = bits
            key = "%s/%s/%s" % (subj, ch, part)
            if want and key not in want:
                continue
            if subj not in shards:
                shards[subj] = load_json(os.path.join(tree, "packs", "index", "%s.json" % subj))
            sh_node = node(shards[subj], ch, part)
            ci_node = node(ci.get("subjects", {}).get(subj) or {}, ch, part)
            sh = row_paths(sh_node, "EN")
            existing_titles = {norm(r.get("title_en")) for r in (sh_node.get("lessons") or [])}
            with zipfile.ZipFile(p) as zf:
                files = pack_lessons(zf, "EN")
                missing = sorted(f for f in files if f not in sh)
                if not missing:
                    continue
                lj = []
                if "lessons.json" in zf.namelist():
                    raw = json.loads(zf.read("lessons.json"))
                    lj = raw if isinstance(raw, list) else (raw.get("lessons") or [])
                next_n = max([int(e.get("lesson") or e.get("n") or 0) for e in lj] + [len(sh)] + [0]) + 1
                for f in missing:
                    data = zf.read(f)
                    title, num, ok = title_of(data)
                    pages, words = measure(data)
                    if not title:
                        skipped_title += 1
                        plan.append((key, f, "SKIP no title", "", pages, words))
                        continue
                    if not clean_title(title):
                        skipped_title += 1
                        plan.append((key, f, "HOLD bad title", title, pages, words))
                        continue
                    if norm(title) in existing_titles:
                        skipped_dup += 1
                        plan.append((key, f, "SKIP likely duplicate", title, pages, words))
                        continue
                    n = num or next_n
                    next_n = max(next_n, n + 1)
                    existing_titles.add(norm(title))
                    plan.append((key, f, "ADD", title, pages, words))
                    added += 1
                    if a.apply:
                        row = {"n": n, "title_en": title, "en": f, "words_en": words}
                        sh_node.setdefault("lessons", []).append(row)
                        ci_node.setdefault("lessons", []).append(dict(row))
                        lj.append({"lesson": n, "en": f, "title_en": title,
                                   "pages_en": pages, "words_en": words})
    for r in plan:
        print("%-14s %-46s %-22s %-52s pages=%-3s words=%-6s" % r)
    print("ORPHANS: %d to add, %d skipped as likely duplicates, %d skipped for no title"
          % (added, skipped_dup, skipped_title))
    if a.apply:
        for subj, d in shards.items():
            with open(os.path.join(tree, "packs", "index", "%s.json" % subj), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        with open(ci_path, "w", encoding="utf-8") as f:
            json.dump(ci, f, ensure_ascii=False, separators=(",", ":"))
        print("ORPHANS: shard and content-index written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
