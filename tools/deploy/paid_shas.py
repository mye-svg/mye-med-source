#!/usr/bin/env python3
"""Record the sha256 of every paid pack, and of every member inside it, at deploy time.

Why
---
A paid publish cannot be verified the way every other publish is. /paid-packs/* is mapped
by _redirects to /dl/_blocked for every caller, including a Function reading it through
env.ASSETS, so nothing on the platform can read those bytes back to hash them. That left
paid publishes verified by the sha of the file we uploaded, which is evidence about what
was sent, not about what is served.

This writes data/paid-shas.json into the tree immediately before the upload. A Pages
deploy is atomic - one deployment is one file set - so the manifest a deployment carries
is a record of exactly the bytes that deployment serves. It is the strongest statement
available without opening a byte path through the paid gate.

Writes: <tree>/data/paid-shas.json
  {"generated_at": iso, "packs": {"<pack>.zip": {"bytes": n, "sha256": hex,
     "members": {"<member path>": {"bytes": n, "sha256": hex, "method": 0|8}}}},
   "indexes": {"<sid>.json": {"bytes": n, "sha256": hex}}}

Usage: paid_shas.py --tree /tmp/d_drama [--check]
  --check compares what is on disk with what the manifest says and exits 1 on any drift.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys
import zipfile

OUT = os.path.join("data", "paid-shas.json")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(tree, problems=None):
    if problems is None:
        problems = []
    packs = {}
    pdir = os.path.join(tree, "paid-packs")
    if not os.path.isdir(pdir):
        problems.append("no paid-packs/ directory in the tree")
        pdir = None
    if pdir:
        for name in sorted(os.listdir(pdir)):
            if not name.endswith(".zip"):
                continue
            path = os.path.join(pdir, name)
            try:
                raw = open(path, "rb").read()
            except OSError as e:
                problems.append("%s is unreadable (%s)" % (name, e))
                continue
            members = {}
            try:
                with zipfile.ZipFile(path) as z:
                    for info in z.infolist():
                        if info.filename.endswith("/"):
                            continue
                        try:
                            data = z.read(info.filename)
                        except (zipfile.BadZipFile, RuntimeError, OSError) as e:
                            problems.append("%s: member %s unreadable (%s)" % (name, info.filename, e))
                            continue
                        members[info.filename] = {
                            "bytes": len(data),
                            "sha256": sha(data),
                            "method": info.compress_type,
                        }
            except zipfile.BadZipFile as e:
                problems.append("%s is not a readable zip (%s)" % (name, e))
                continue
            if not members:
                problems.append("%s has no readable members" % name)
                continue
            packs[name] = {"bytes": len(raw), "sha256": sha(raw), "members": members}
    # Every part the site declares paid must have its pack in this tree. A manifest that
    # quietly omits one makes that pack unverifiable while looking verified.
    pp = os.path.join(tree, "data", "paid-parts.json")
    try:
        declared = json.load(open(pp, encoding="utf-8")).get("parts") or []
    except (OSError, ValueError) as e:
        declared = []
        problems.append("data/paid-parts.json is unreadable (%s)" % e)
    missing = []
    for part in declared:
        bits = part.split("/")
        if len(bits) != 3:
            continue          # a subject-wide entry, not a part pack
        want = "%s-ch%s-p%s.zip" % (bits[0], bits[1], bits[2])
        if want not in packs:
            missing.append(want)
    for w in missing:
        problems.append("declared paid but no pack in the tree: %s" % w)

    indexes = {}
    idir = os.path.join(tree, "packs", "index")
    if os.path.isdir(idir):
        for name in sorted(os.listdir(idir)):
            if not name.endswith(".json"):
                continue
            raw = open(os.path.join(idir, name), "rb").read()
            indexes[name] = {"bytes": len(raw), "sha256": sha(raw)}
    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_by": "tools/deploy/paid_shas.py",
        "note": "the sha256 of every paid pack, its members and the subject indexes, as carried by this deployment",
        "packs": packs,
        "indexes": indexes,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    problems = []
    want = build(a.tree, problems)
    out = os.path.join(a.tree, OUT)
    if problems:
        print("PAID SHAS REFUSED: %d problem(s) - no manifest written, because a manifest that"
              " omits a pack makes it unverifiable while looking verified:" % len(problems))
        for p in problems[:40]:
            print("  " + p)
        if len(problems) > 40:
            print("  ... and %d more" % (len(problems) - 40))
        return 1
    if a.check:
        if not os.path.isfile(out):
            print("PAID SHAS: no manifest at %s" % out)
            return 1
        have = json.load(open(out, encoding="utf-8"))
        bad = 0
        for name, rec in want["packs"].items():
            got = (have.get("packs") or {}).get(name)
            if not got:
                print("  MISSING %s" % name); bad += 1
            elif got["sha256"] != rec["sha256"]:
                print("  DRIFT   %s" % name); bad += 1
        for name, rec in want["indexes"].items():
            got = (have.get("indexes") or {}).get(name)
            if not got or got["sha256"] != rec["sha256"]:
                print("  DRIFT   index %s" % name); bad += 1
        print("PAID SHAS: %d pack(s), %d index(es), %d drift" % (len(want["packs"]), len(want["indexes"]), bad))
        return 1 if bad else 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(want, fh, ensure_ascii=False, separators=(",", ":"))
    members = sum(len(p["members"]) for p in want["packs"].values())
    print("PAID SHAS: %d pack(s), %d member(s), %d index(es) -> %s (%d bytes)"
          % (len(want["packs"]), members, len(want["indexes"]), OUT, os.path.getsize(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
