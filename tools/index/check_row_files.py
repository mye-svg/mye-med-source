#!/usr/bin/env python3
"""Every row that names a file must name a file that exists at one of its two doors.

A row is a promise to a reader. Tonight's fault was rows naming a file that was never
written: a paid lesson row pointing at /dl/<name>.pdf when no such file is in dl/ or
paid-packs/dl/, which reads as a working link and is a 404.

The convention, set by the parent on 14 Dec 2026:
  - For a paid part the PACK is the source of truth and the loose path is a second door.
  - A row for an unwritten lesson should be marked not-written rather than naming a file
    that does not exist.

So this reports three classes and never confuses them:
  ok          the file is at a door (loose path, /dl/ file, or a pack member)
  not-written the file is missing AND the row says the lesson is not written yet
              (no page count, or two pages or fewer)
  phantom     the file is missing AND the row says the lesson is real (three pages or more)

It changes nothing. --strict makes phantoms an error for a deploy gate; without it the
count is the report.

  check_row_files.py --tree /tmp/msk22
  check_row_files.py --tree /tmp/msk22 --strict
"""
import argparse
import glob
import json
import os
import re
import sys
import zipfile

PACK_RE = re.compile(r"^(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$")


def pack_path(tree, subj, ch, part):
    for d in ("packs", "paid-packs"):
        p = os.path.join(tree, d, "%s-ch%s-p%s.zip" % (subj, ch, part))
        if os.path.isfile(p):
            return p
    return None


def members(zpath):
    try:
        with zipfile.ZipFile(zpath) as z:
            return set(z.namelist())
    except Exception:
        return set()


class Doors:
    def __init__(self, tree):
        self.tree = tree
        self._members = {}

    def pack_members(self, subj, ch, part):
        k = (subj, str(ch), str(part))
        if k not in self._members:
            p = pack_path(self.tree, subj, ch, part)
            self._members[k] = members(p) if p else set()
        return self._members[k]

    def loose(self, rel):
        return os.path.isfile(os.path.join(self.tree, rel.lstrip("/")))

    def dl(self, name):
        for rel in ("dl/" + name, "paid-packs/dl/" + name):
            if os.path.isfile(os.path.join(self.tree, rel)):
                return True
        return False

    def pack_member(self, subj, ch, part, member):
        return member in self.pack_members(subj, ch, part)


def content_index_rows(tree, doors):
    p = os.path.join(tree, "content-index.json")
    try:
        ci = json.load(open(p, encoding="utf-8"))
    except Exception:
        return []
    out = []
    for key, rec in (ci.get("partpdfs") or {}).items():
        bits = key.split("/")
        if len(bits) != 4:
            continue
        subj, ch, part, lang = bits
        rec = rec or {}
        f = rec.get("file") or ""
        pages = rec.get("pages")
        if not f:
            out.append((key, "not-written", "no file named", pages))
            continue
        if "::" in f:
            zp, member = f.split("::", 1)
            if os.path.isfile(os.path.join(tree, zp)) and doors.pack_member(subj, ch, part, member):
                out.append((key, "ok", "", pages))
            else:
                out.append((key, "phantom", f, pages))
            continue
        if doors.loose(f):
            out.append((key, "ok", "", pages))
            continue
        if doors.pack_member(subj, ch, part, os.path.basename(f)):
            out.append((key, "ok", "", pages))
            continue
        cls = "not-written" if (pages is None or int(pages or 0) <= 2) else "phantom"
        out.append((key, cls, f, pages))
    return out


def index_rows(tree, doors):
    out = []
    for ip in sorted(glob.glob(os.path.join(tree, "packs", "index", "*.json"))):
        if ip.endswith(".bak"):
            continue
        subj = os.path.basename(ip)[:-5]
        try:
            idx = json.load(open(ip, encoding="utf-8"))
        except Exception:
            continue
        for ch, chd in (idx.get("chapters") or {}).items():
            for part, pd in ((chd or {}).get("parts") or {}).items():
                for row in ((pd or {}).get("lessons") or []):
                    n = row.get("n")
                    pages = row.get("pages")
                    for field, lang in (("en", "EN"), ("ar", "AR")):
                        en = (row.get(field) or "").strip()
                        key = "%s/%s/%s/%s/L%s" % (subj, ch, part, lang, n)
                        if not en:
                            out.append((key, "not-written", "no path", pages))
                            continue
                        if en.startswith("/dl/"):
                            ok = doors.dl(en[len("/dl/"):])
                        elif en.startswith("Lessons/"):
                            ok = doors.pack_member(subj, ch, part, en)
                        elif en.startswith("/pf/"):
                            # /pf/<subj>/ch<C>/p<P>/<member>: the door is the pack member the
                            # route reads, so the row is good when that member is in the pack.
                            bits = en.split("/")
                            ok = (len(bits) > 5 and doors.pack_member(bits[2], bits[3][2:],
                                                                       bits[4][1:], "/".join(bits[5:])))
                        else:
                            ok = doors.loose(en)
                        if ok:
                            out.append((key, "ok", "", pages))
                        else:
                            cls = "not-written" if (pages is None or int(pages or 0) <= 2) else "phantom"
                            out.append((key, cls, en, pages))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--sample", type=int, default=25)
    a = ap.parse_args()
    tree = os.path.abspath(a.tree)
    doors = Doors(tree)
    ci = content_index_rows(tree, doors)
    ix = index_rows(tree, doors)
    bad = 0
    for label, rows in (("content-index partpdfs", ci), ("packs/index lesson rows", ix)):
        counts = {"ok": 0, "not-written": 0, "phantom": 0}
        for _, cls, _, _ in rows:
            counts[cls] = counts.get(cls, 0) + 1
        print("%s: %d row(s) - ok %d, not-written %d, PHANTOM %d"
              % (label, len(rows), counts["ok"], counts["not-written"], counts["phantom"]))
        ph = [r for r in rows if r[1] == "phantom"]
        for key, _cls, f, pages in ph[:a.sample]:
            print("   phantom  %-34s pages=%s  -> %s" % (key, pages, f))
        if len(ph) > a.sample:
            print("   ... %d more" % (len(ph) - a.sample))
        bad += len(ph)
    print("TOTAL PHANTOM ROWS: %d" % bad)
    if a.strict and bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
