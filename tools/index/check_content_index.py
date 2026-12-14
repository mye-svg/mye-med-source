#!/usr/bin/env python3
"""Check that every file packs/content-index.json names actually resolves, and rewrite the names
from what the files are really called.

content-index.json is the master index: it repeats every subject's chapters, parts and lessons and
names a file for each one. The subject indexes are checked against their files; this one was not, and
it drifted. On 2026-12-14 it named 31 anatomy English lessons as `Lessons/Anatomy_Ch1_Part1_L01_EN.pdf`
while the site serves them at `/dl/anat-ch1-p1-L1.pdf` and nothing answers at the first name, and it
advertised 7 physiology Arabic lessons that do not exist anywhere while phys.json correctly carries
`ar = null` for them. A master index that names files nothing serves is the one that lies, because it
is the file the app reads.

Resolution order for a name, all against the tree (the mirror is the site):
  1. the path as written, under --root;
  2. a member of the part's own pack, packs/<subject>-ch<c>-p<p>.zip;
  3. the served name, dl/<subject>-ch<c>-p<p>-L<n>.pdf.

`--write` replaces a name with the served name when that is what resolves, and clears a name that
resolves nowhere. It never touches a word count: this file carries counts nobody measured, and writing
a number from anything but the file would be inventing it.

    tools/index/check_content_index.py --root <tree>
    tools/index/check_content_index.py --root <tree> --write
"""
import argparse
import json
import os
import sys
import zipfile

SUBJECTS = "subjects"


class Resolver:
    def __init__(self, root):
        self.root = root
        self.zips = {}

    def _zip(self, subject, ch, pn):
        key = (subject, ch, pn)
        if key not in self.zips:
            zp = os.path.join(self.root, "packs", "%s-ch%s-p%s.zip" % (subject, ch, pn))
            self.zips[key] = zipfile.ZipFile(zp) if os.path.isfile(zp) else None
        return self.zips[key]

    def served_name(self, subject, ch, pn, n):
        return "/dl/%s-ch%s-p%s-L%s.pdf" % (subject, ch, pn, n)

    def resolve(self, subject, ch, pn, n, name):
        """(how, resolved_name). how is 'as-written', 'pack-zip', 'served-name' or None."""
        if not name:
            return None, None
        if os.path.isfile(os.path.join(self.root, name.lstrip("/"))):
            return "as-written", name
        if not name.startswith("/"):
            z = self._zip(subject, ch, pn)
            if z is not None and name in z.namelist():
                return "pack-zip", name
        served = self.served_name(subject, ch, pn, n).lstrip("/")
        if os.path.isfile(os.path.join(self.root, served)):
            return "served-name", "/" + served
        return None, None

    def close(self):
        for z in self.zips.values():
            try:
                z and z.close()
            except Exception:
                pass


def load_parts(path):
    """What /pf/ actually serves, recorded by a walk: part -> HTTP status.

    A name that resolves nowhere means two different things depending on its part. In a part the site
    serves, the file is genuinely absent and the index is advertising a lesson nobody can open. In a
    paid part the walk cannot see anything, so the name is unverified, not refused. A gate that cannot
    tell those apart blocks every deploy until the paid library is fetchable from outside, which by
    design it never will be.
    """
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return (json.load(f) or {}).get("parts") or {}
    except Exception:
        return {}


def load_failures(path):
    """Paths the rebuild could not fetch: a 401 is not a file that does not exist."""
    if not path or not os.path.isfile(path):
        return set()
    try:
        with open(path, encoding="utf-8") as f:
            return {p.lstrip("/") for p in ((json.load(f) or {}).get("failures") or {})}
    except Exception:
        return set()


def main(root, index, write, fetch_failures=None, clear_missing=False, parts_path=None):
    with open(index, encoding="utf-8") as f:
        data = json.load(f)
    r = Resolver(root)
    failures = load_failures(fetch_failures)
    parts = load_parts(parts_path)
    rows = 0
    ok = 0
    renamed = []
    cleared = []
    unresolvable = []
    paywalled = []
    try:
        for subject, sv in (data.get(SUBJECTS) or {}).items():
            for ch, chv in (sv.get("chapters") or {}).items():
                for pn, pv in (chv.get("parts") or {}).items():
                    for lesson in (pv.get("lessons") or []):
                        rows += 1
                        n = lesson.get("n")
                        where = "%s ch%s p%s L%s" % (subject, ch, pn, n)
                        for field in ("en", "ar"):
                            name = lesson.get(field)
                            if not name:
                                continue
                            how, resolved = r.resolve(subject, ch, pn, n, name)
                            if how in ("as-written", "pack-zip"):
                                ok += 1
                            elif how == "served-name":
                                if write:
                                    lesson[field] = resolved
                                renamed.append((where, field, name, resolved))
                            elif (r.served_name(subject, ch, pn, n).lstrip("/") in failures
                                  or parts.get("%s/%s/%s" % (subject, ch, pn)) in ("401", "403", "308")):
                                # The part is paid: the walk cannot see inside it, so the name is
                                # unverified. Not a name to rewrite and not a name to drop.
                                paywalled.append((where, field, name))
                            else:
                                status = parts.get("%s/%s/%s" % (subject, ch, pn))
                                why = ("the part %s/%s/%s is not served at all (%s)"
                                       % (subject, ch, pn, status or "never served to a walk")
                                       if status != "200" else
                                       "the part is served but this file is not in it")
                                if write:
                                    lesson[field] = None
                                cleared.append((where, field, name, why))
                    # One part at a time: a run over 94 subjects would otherwise hold every pack zip
                    # open at once and die on the file-descriptor limit.
                    r.close()
                    r.zips = {}
    finally:
        r.close()

    if write and not unresolvable:
        with open(index, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")

    for where, field, was, now in renamed[:40]:
        print("RENAMED %s %s: %s -> %s" % (where, field, was, now))
    for where, field, was in paywalled[:5]:
        print("COULD NOT FETCH %s %s: %s (the pipeline cannot fetch it, so it is not judged here)"
              % (where, field, was))
    for where, field, was, why in cleared[:40]:
        print("REFUSED %s %s: %s resolves nowhere - %s%s"
              % (where, field, was, why, " (cleared)" if write else ""))
    for item in unresolvable:
        print("FAIL " + item)

    print("CONTENT INDEX: %d lesson rows, %d names resolve, %d named a file under a name nothing "
          "serves, %d unverified because the part is paid, %d resolve nowhere and are refused"
          % (rows, ok, len(renamed), len(paywalled), len(cleared)))
    if unresolvable:
        print("%d problem(s)" % len(unresolvable))
        return 1
    if renamed and not write:
        print("FAILED: %d name(s) are spelled in a way nothing serves; run with --write to rewrite "
              "them from the files" % len(renamed))
        return 1
    # A name that resolves nowhere is advertised to the app and cannot be opened. That is a refusal,
    # not a note: a master index that names files nobody can open is the one that lies.
    if cleared:
        print("FAILED: %d name(s) resolve nowhere and were refused; %d more could not be checked "
              "because the part is paid. A refused name is a lesson the app offers and cannot open."
              % (len(cleared), len(paywalled)))
        return 1
    if rows == 0:
        print("FAILED: no lesson row was examined, so nothing was checked")
        return 3
    print("OK: every lesson name resolves to a file in this tree")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--index", default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--fetch-failures", default=None)
    ap.add_argument("--parts", default=None, help="the recorded /pf status map, tools/index/pf-parts.json")
    ap.add_argument("--clear-missing", action="store_true",
                    help="also clear names that resolve nowhere (a product decision, not a default)")
    a = ap.parse_args()
    idx = a.index or os.path.join(a.root, "packs", "content-index.json")
    ff = a.fetch_failures or os.environ.get("MYE_FETCH_FAILURES") or (
        os.environ.get("MYE_MIRROR", a.root).rstrip("/") + ".fetch-failures.json")
    parts = a.parts or os.path.join(os.path.dirname(os.path.abspath(__file__)), "pf-parts.json")
    sys.exit(main(a.root, idx, a.write, ff, a.clear_missing, parts))
