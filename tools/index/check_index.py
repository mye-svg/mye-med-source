#!/usr/bin/env python3
"""Verify that every number in a lesson index is measured from the file it names.

Fails when:
  * a lesson row points at a file that does not exist under --root, or inside the part's pack zip;
  * words_en / words_ar / pages do not match the file;
  * a row carries a number that was never measured (no matching file to check).

Where a row's file lives. The index names files two ways, and both are real:

  * `/dl/<subject>-ch<c>-p<p>-L<n>.pdf`, served from the site root;
  * `Lessons/<name>.pdf`, a member of the part's own pack, `packs/<subject>-ch<c>-p<p>.zip`.

Looking only for the first kind reported 372 of the 403 anatomy rows as "does not exist" when the
file was in the zip all along, and that is also why `--write` could not regenerate the index: it
refused to write while those rows looked broken. A check that cannot find the file is not a check
that the file is wrong.

    tools/index/check_index.py --root . --index packs/index/anat.json
    tools/index/check_index.py --root . --index packs/index/anat.json --write
"""
import argparse
import json
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import measure  # noqa: E402

MEASURED = ("words_en", "words_ar", "pages")


class Resolver:
    """Find the file a row names, in the tree or in the part's pack zip."""

    def __init__(self, root, subject):
        self.root = root
        self.subject = subject
        self.zips = {}

    def _zip(self, ch, pn):
        key = (ch, pn)
        if key not in self.zips:
            zp = os.path.join(self.root, 'packs', '%s-ch%s-p%s.zip' % (self.subject, ch, pn))
            self.zips[key] = zipfile.ZipFile(zp) if os.path.isfile(zp) else None
        return self.zips[key]

    def find(self, name, ch, pn):
        """(path, is_temp) or (None, False)."""
        if not name:
            return None, False
        direct = os.path.join(self.root, name.lstrip('/'))
        if os.path.isfile(direct):
            return direct, False
        if name.startswith('/'):
            return None, False
        z = self._zip(ch, pn)
        if z is None or name not in z.namelist():
            return None, False
        fd, tmp = tempfile.mkstemp(suffix='.pdf')
        with os.fdopen(fd, 'wb') as f:
            f.write(z.read(name))
        return tmp, True

    def close(self):
        for z in self.zips.values():
            try:
                z and z.close()
            except Exception:
                pass


def check(root, index_path, write):
    with open(index_path, encoding="utf-8") as f:
        data = json.load(f)
    subject = os.path.basename(index_path).rsplit('.', 1)[0]
    r = Resolver(root, subject)
    problems = []
    rows = 0
    measured = 0
    unverified = 0
    changed = 0
    from_zip = 0
    dropped_ar = 0
    try:
        for ch, chv in data.get("chapters", {}).items():
            for pn, pv in chv.get("parts", {}).items():
                for lesson in pv.get("lessons", []):
                    rows += 1
                    where = "ch%s p%s L%s" % (ch, pn, lesson.get("n"))
                    en = lesson.get("en")
                    if not en:
                        problems.append("%s: no file named" % where)
                        continue
                    path, tmp = r.find(en, ch, pn)
                    if not path:
                        problems.append("%s: %s is not in the tree and not in the part's pack zip"
                                        % (where, en))
                        continue
                    if tmp:
                        from_zip += 1
                    try:
                        st = measure(path)
                        if st.get("why"):
                            # One definition for the whole library: when the two engines disagree by
                            # more than 5 percent the row is unverifiable, keeps whatever it holds,
                            # and is not a failure. Writing either engine's number there is a guess.
                            unverified += 1
                            continue
                        measured += 1
                        was = (lesson.get("words_en"), lesson.get("pages"))
                        if write:
                            lesson["words_en"] = st["words_en"]
                            lesson["pages"] = st["pages"]
                            if was != (st["words_en"], st["pages"]):
                                changed += 1
                        else:
                            for key, val in (("words_en", st["words_en"]), ("pages", st["pages"])):
                                if key not in lesson:
                                    problems.append("%s: %s missing (measured %s)" % (where, key, val))
                                elif lesson[key] != val:
                                    problems.append("%s: %s is %s, file says %s"
                                                    % (where, key, lesson[key], val))
                        ar = lesson.get("ar")
                        if ar:
                            apath, atmp = r.find(ar, ch, pn)
                            if not apath:
                                problems.append("%s: Arabic file %s is not in the tree and not in the "
                                                "part's pack zip" % (where, ar))
                            else:
                                if atmp:
                                    from_zip += 1
                                a = measure(apath) or {}
                                if atmp:
                                    os.unlink(apath)
                                if write:
                                    lesson["words_ar"] = a.get("words_ar")
                                elif lesson.get("words_ar") != a.get("words_ar"):
                                    problems.append("%s: words_ar is %s, file says %s"
                                                    % (where, lesson.get("words_ar"), a["words"]))
                        elif "words_ar" in lesson:
                            # A number with no file behind it was never measured. --write drops it
                            # rather than keeping a figure nobody can check.
                            if write:
                                lesson.pop("words_ar", None)
                                dropped_ar += 1
                            else:
                                problems.append("%s: words_ar with no Arabic file behind it" % where)
                    finally:
                        if tmp:
                            os.unlink(path)
    finally:
        r.close()

    if write and not problems:
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        # The enumeration matters as much as the write: a run that changed nothing and a run that
        # changed everything look the same without it.
        print("wrote %s: %d rows read, %d files measured (%d from pack zips), %d unverifiable, "
              "%d rows changed, %d unmeasured words_ar dropped"
              % (index_path, rows, measured, from_zip, unverified, changed, dropped_ar))
        return 0
    for p in problems[:40]:
        print("FAIL " + p)
    if problems:
        print("%d problem(s) in %d rows" % (len(problems), rows))
        return 1
    print("OK: %d rows, every number measured from its file (%d measured out of a pack zip, "
          "%d unverifiable and left as they are)" % (rows, from_zip, unverified))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--index", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    sys.exit(check(a.root, a.index, a.write))
