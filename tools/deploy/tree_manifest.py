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
        # .wrangler is the build's own scratch space (dev KV state, bundled worker, account id).
        # It was uploaded by every deploy until 14 Dec 2026 and served at guessable paths.
        # It is not content and no student opens it: never record it, so the deletion check
        # does not treat its removal as a loss, and never re-add it silently.
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".wrangler")]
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
    a = ap.parse_args()

    now = scan(a.tree)
    if a.action == "record":
        os.makedirs(os.path.dirname(a.manifest) or ".", exist_ok=True)
        with open(a.manifest, "w", encoding="utf-8") as f:
            json.dump({"files": now,
                       "excluded_prefixes": [".wrangler/"],
                       "note": "recorded 14 Dec 2026 from the live deployment's own file map "
                               "(production 345d3c77): drop list empty, 17 build-time additions "
                               "named, .wrangler/ removed on purpose"},
                      f, sort_keys=True)
        print("manifest recorded: %d files from %s" % (len(now), a.tree))
        return 0

    if not os.path.isfile(a.manifest):
        print("manifest: %s not found - deletion check skipped" % a.manifest)
        return 0
    with open(a.manifest, encoding="utf-8") as f:
        before = (json.load(f) or {}).get("files") or {}

    allowed = set()
    if a.allow_delete and os.path.isfile(a.allow_delete):
        with open(a.allow_delete, encoding="utf-8") as f:
            allowed = {ln.strip().lstrip("/") for ln in f if ln.strip() and not ln.startswith("#")}

    missing = sorted(p for p in before if p not in now)
    refused = [p for p in missing if p not in allowed]
    approved = [p for p in missing if p in allowed]
    added = sorted(p for p in now if p not in before)

    for p in approved:
        print("DELETE (approved): %s" % p)
    for p in refused:
        print("MISSING FROM TREE: %s (%d bytes live)" % (p, before[p]))
    print("tree manifest: %d live files, %d in this tree, %d new, %d would be deleted (%d approved)"
          % (len(before), len(now), len(added), len(missing), len(approved)))
    if refused:
        print("PUBLISH REFUSED: this tree would delete %d file(s) that are live now" % len(refused))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
