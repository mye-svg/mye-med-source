#!/usr/bin/env python3
"""Stop a publish from silently deleting a file that is live today.

A Cloudflare Pages deploy replaces the whole file set: anything the tree does
not contain disappears from the site. That is how a file deliberately served
without a lessons.json row (a held lesson, a withdrawn one) gets wiped by an
unrelated deploy built from an older tree.

  record --tree T --manifest M   remember what was just published
  check  --tree T --manifest M   refuse if a recorded file is missing from T

A removal the owner approved is named in the allowlist file (one path per line,
relative to the tree root) and is reported, not refused.

    tools/deploy/tree_manifest.py check --tree /tmp/prodD --manifest /tmp/mye/published-manifest.json
    tools/deploy/tree_manifest.py record --tree /tmp/prodD --manifest /tmp/mye/published-manifest.json
"""
import argparse
import json
import os
import sys


def scan(tree):
    out = {}
    for root, dirs, files in os.walk(tree):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        for fn in files:
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, tree).replace(os.sep, "/")
            try:
                out[rel] = os.path.getsize(p)
            except OSError:
                out[rel] = -1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["record", "check"])
    ap.add_argument("--tree", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--allow-delete", default=os.environ.get("MYE_ALLOW_DELETE", ""))
    ap.add_argument("--fetch-failures", default=None)
    a = ap.parse_args()

    now = scan(a.tree)
    if a.action == "record":
        os.makedirs(os.path.dirname(a.manifest) or ".", exist_ok=True)
        with open(a.manifest, "w", encoding="utf-8") as f:
            json.dump({"files": now}, f, sort_keys=True)
        print("manifest recorded: %d files from %s" % (len(now), a.tree))
        return 0

    # No manifest means nothing was compared, and a gate that compared nothing is not a pass. It used
    # to print "deletion check skipped" and exit 0, which is the same fault as a credit audit that
    # passes over zero images.
    if not os.path.isfile(a.manifest):
        print("PUBLISH REFUSED: no manifest at %s, so nothing was compared. Record one with "
              "`tree_manifest.py record` after a publish, or pass --manifest." % a.manifest)
        return 4
    with open(a.manifest, encoding="utf-8") as f:
        # Cloudflare records live paths with a leading slash; a walk of the tree gives them without.
        # Comparing the two as written makes every file both new and deleted at once, which is how a
        # real deletion hides: the gate refuses everything and stops being read.
        before = {p.lstrip("/"): v for p, v in ((json.load(f) or {}).get("files") or {}).items()}

    allowed = set()
    if a.allow_delete and os.path.isfile(a.allow_delete):
        with open(a.allow_delete, encoding="utf-8") as f:
            allowed = {ln.strip().lstrip("/") for ln in f if ln.strip() and not ln.startswith("#")}

    # Paths the rebuild could not fetch are not deletions. The rebuild records them; without that
    # list every 401 and 308 in the live set reads as a file this tree would delete.
    ff = a.fetch_failures or os.environ.get("MYE_FETCH_FAILURES") or (
        os.environ.get("MYE_MIRROR", "/tmp/prodD").rstrip("/") + ".fetch-failures.json")
    failures = {}
    if ff and os.path.isfile(ff):
        with open(ff, encoding="utf-8") as f:
            failures = {p.lstrip("/"): why for p, why in ((json.load(f) or {}).get("failures") or {}).items()}
        print("fetch failures read from %s (%d paths the rebuild could not fetch)" % (ff, len(failures)))
    else:
        print("WARNING: no fetch-failure list at %s. Every un-fetchable path will read as a deletion; "
              "run the rebuild with tools/rebuild_deploy_dir.py so it writes one." % (ff or "(none)"))

    missing = sorted(p for p in before if p not in now)
    could_not_fetch = [p for p in missing if p in failures]
    approved = [p for p in missing if p not in failures and p in allowed]
    refused = [p for p in missing if p not in failures and p not in allowed]
    added = sorted(p for p in now if p not in before)

    for p in approved:
        print("DELETE (approved): %s" % p)
    for p in refused:
        # The manifest value is a size or a content hash depending on who recorded it; print it as it
        # is rather than assuming a number.
        print("MISSING FROM TREE: %s (live: %s)" % (p, before[p]))
    for p in could_not_fetch[:10]:
        print("COULD NOT FETCH: %s (%s)" % (p, failures[p]))
    print("tree manifest: %d live files, %d in this tree, %d new, %d could not be fetched, "
          "%d would be deleted (%d approved)"
          % (len(before), len(now), len(added), len(could_not_fetch), len(refused) + len(approved),
             len(approved)))
    if refused:
        print("PUBLISH REFUSED: this tree would delete %d file(s) that are live now" % len(refused))
        return 1
    # Say what the number means. This gate compares the tree with the live file list and subtracts
    # what the rebuild could not fetch. So "0 would be deleted" is a statement about what this check
    # could see, not a promise about the deploy: a Pages deploy replaces the whole file set, and a
    # path that is live, unfetchable and absent from this tree will be gone when it lands.
    if could_not_fetch:
        print("NOTE: %d live path(s) are not in this tree because the rebuild could not fetch them. "
              "This gate does not call them deletions, but a Pages deploy replaces the whole file set, "
              "so they would be removed. Do not deploy this tree until they are in it: %d live files, "
              "%d in this tree."
              % (len(could_not_fetch), len(before), len(now)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
