#!/usr/bin/env python3
"""Download every lesson file an index names, so the index can be checked against
the bytes the site actually serves rather than against a local copy.

    tools/index/fetch_refs.py <index.json> <root-dir>
"""
import json
import os
import sys
import urllib.request

BASE = "https://mye-med.pages.dev"


def main(index_path, root):
    with open(index_path, encoding="utf-8") as f:
        data = json.load(f)
    n = 0
    for chv in data.get("chapters", {}).values():
        for pv in chv.get("parts", {}).values():
            for lesson in pv.get("lessons", []):
                for key in ("en", "ar"):
                    rel = lesson.get(key)
                    if not rel:
                        continue
                    dest = os.path.join(root, rel.lstrip("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    urllib.request.urlretrieve(BASE + "/" + rel.lstrip("/"), dest)
                    n += 1
    print("downloaded %d file(s) named by %s" % (n, index_path))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: fetch_refs.py <index.json> <root-dir>")
    main(sys.argv[1], sys.argv[2])
