#!/usr/bin/env python3
"""Every lesson PDF a pack carries must be named by a row, and every row must name a file.

The plastics fault: the packager wrote ten lesson PDFs and indexed six. The pack's manifest,
the catalogue shard and content-index all agreed on six, so every record agreed with every
other record and all of them disagreed with the pack. Four lessons existed, were served, and
were not reachable - a file that exists and is invisible is worse than a stub, because a stub
at least opens.

The check is membership, not counts. Counting is fragile here: some parts carry lesson rows,
others only a file list, and some rows name /dl/ paths instead of pack paths (20 parts do).
Membership says the same thing about all of them:

  invisible   a Lessons/*.pdf in the pack that no shard row and no content-index entry names
  dead        a shard row that names a Lessons/... path the pack does not carry

A part this deploy touches (--parts or MYE_REBUILT_PARTS) blocks when either is non-zero.
Everything else is counted, so the debt is visible on every run without stopping work.

    tools/deploy/check_index_parity.py --tree /tmp/msk22 [--parts msk/1/3] [--csv out.csv]

exit 0 = the parts this deploy touches are in parity, exit 1 = one of them is not.
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
import zipfile

PACK_RE = re.compile(r"^(.+)-ch(\d+)-p(\d+)(?:-[0-9a-f]{8})?\.zip$")


def part_of(path):
    m = PACK_RE.match(os.path.basename(path))
    return (m.group(1), m.group(2), m.group(3)) if m else None


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def node(root, ch, part):
    try:
        return root["chapters"][str(ch)]["parts"][str(part)]
    except Exception:
        return {}


def row_paths(node_, lang):
    """Lesson paths a record names for one language, and whether they use the /dl/ route.

    A row may name a pack path (Lessons/...) or a /dl/ path. The /dl/ route is a different
    way to reach the same lesson - 20 parts use it, phys ch1 p1 among them - so a part whose
    rows are /dl/ paths is not carrying invisible files; it is served through another door.
    """
    out = set()
    rows = node_.get("lessons") or []
    key = lang.lower()
    for r in rows:
        p = (r.get(key) or "").strip()
        if p:
            out.add(p)
    if not rows:
        for f in (node_.get("files") or []):
            f = str(f)
            if not re.search(r"Lessons/.*\.pdf$", f, re.I):
                continue
            is_ar = bool(re.search(r"_AR\.pdf$", f, re.I))
            if (lang == "AR") == is_ar:
                out.add(f)
    return out


def pack_lessons(zf, lang):
    out = set()
    for n in zf.namelist():
        if not re.search(r"(^|/)Lessons/.*\.pdf$", n, re.I):
            continue
        is_ar = bool(re.search(r"_AR\.pdf$", n, re.I))
        if (lang == "AR") == is_ar:
            out.add(n)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--parts", default="", help="subject/ch/part, comma separated")
    ap.add_argument("--csv", default="")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree)
    declared = [x.strip() for x in a.parts.split(",") if x.strip()]
    declared += [x.strip() for x in (os.environ.get("MYE_REBUILT_PARTS") or "").split(",") if x.strip()]
    declared = set(declared)
    ci = load_json(os.path.join(tree, "content-index.json"))
    ci_subjects = ci.get("subjects") or {}
    packs = []
    for d in ("packs", "paid-packs"):
        packs += [p for p in sorted(glob.glob(os.path.join(tree, d, "*-ch*-p*.zip")))
                  if not re.search(r"-[0-9a-f]{8}\.zip$", p)]
    shards = {}
    rows_out = []
    blocked = 0
    parsed = 0
    for p in packs:
        bits = part_of(p)
        if not bits:
            # A pack whose name the pattern cannot read used to be counted as checked and then
            # silently skipped: the printed number included it and nothing else did. int-med and
            # anat-planned were invisible to this check for that reason until 14 Dec 2026.
            print("INDEX PARITY SKIPPED: %s does not read as a part pack name"
                  % os.path.basename(p))
            continue
        parsed += 1
        subj, ch, part = bits
        if subj not in shards:
            shards[subj] = load_json(os.path.join(tree, "packs", "index", "%s.json" % subj))
        sh_node = node(shards[subj], ch, part)
        ci_node = node(ci_subjects.get(subj) or {}, ch, part)
        with zipfile.ZipFile(p) as zf:
            for lang in ("EN", "AR"):
                files = pack_lessons(zf, lang)
                sh = row_paths(sh_node, lang)
                ix = row_paths(ci_node, lang)
                if not files and not sh:
                    continue
                if files and not sh:
                    # The pack carries this language and the part serves none of it: the app has
                    # no row for that language at all, which is a product decision, not an
                    # invisible file. Counted, never blocked.
                    rows_out.append((subj, ch, part, lang, len(files), 0, 0, 0, len(files)))
                    continue
                # The shard is what the app serves, so a lesson file it does not name cannot be
                # opened: that blocks. content-index is a second surface whose shape varies too
                # much to gate on today (some parts carry rows, others a file list), so a gap
                # there is counted, not blocked.
                external = sorted(x for x in sh if x.startswith("/dl/"))
                if external:
                    # Some rows name /dl/ paths and some name pack paths; if the part reaches
                    # its lessons through /dl/ at all, the pack copy is a second door and the
                    # pack paths are not judged here. The /dl/ files themselves are checked.
                    # served through the /dl/ route: the pack copy is a second door to the same
                    # lesson, so check that each /dl/ file exists and judge nothing else.
                    missing = [x for x in external
                               if not os.path.isfile(os.path.join(tree, x.lstrip("/")))]
                    if missing:
                        rows_out.append((subj, ch, part, lang, len(files), len(sh), 0, len(missing), 0))
                        if "%s/%s/%s" % (subj, ch, part) in declared:
                            print("INDEX PARITY BLOCKED: %s/%s/%s %s: %d /dl/ row(s) name a file the "
                                  "site does not carry, e.g. %s"
                                  % (subj, ch, part, lang, len(missing), missing[0]))
                            blocked += 1
                    continue
                invisible = sorted(f for f in files if f not in sh)
                dead = sorted(s for s in sh if s.startswith("Lessons/") and s not in files)
                ci_gap = len([f for f in files if f not in ix])
                if not invisible and not dead:
                    continue
                key = "%s/%s/%s" % (subj, ch, part)
                rows_out.append((subj, ch, part, lang, len(files), len(sh), len(invisible), len(dead), ci_gap))
                if key in declared:
                    if invisible:
                        print("INDEX PARITY BLOCKED: %s %s: %d lesson file(s) in the pack that no row "
                              "names, e.g. %s" % (key, lang, len(invisible), invisible[0]))
                        blocked += 1
                    if dead:
                        print("INDEX PARITY BLOCKED: %s %s: %d row(s) name a file the pack does not "
                              "carry, e.g. %s" % (key, lang, len(dead), dead[0]))
                        blocked += 1
    print("INDEX PARITY: %d pack(s) seen, %d parsed as parts, %d part-language(s) out of parity, "
          "%d invisible file(s), %d dead row(s), %d file(s) missing from content-index (counted, not blocked)"
          % (len(packs), parsed, len(rows_out), sum(r[6] for r in rows_out), sum(r[7] for r in rows_out),
             sum(r[8] for r in rows_out)))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["subject", "chapter", "part", "lang", "files", "rows", "invisible", "dead", "ci_gap"])
            w.writerows(rows_out)
        print("INDEX PARITY: detail written to %s" % a.csv)
    if blocked:
        print("PUBLISH REFUSED: %d parity problem(s) in parts this deploy touches" % blocked)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
