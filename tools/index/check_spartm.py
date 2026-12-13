#!/usr/bin/env python3
"""The app's part list exists twice and nothing compared them.

SPARTM is a literal array inside index.html: [subject, chapter, part, title_ar,
title_en, lang, pages]. It ships in site/index.html and again in the Android asset
copy android-app/app/src/main/assets/www/index.html. Both are hand-maintained, one is
5.5 MB, and a part that exists in one and not the other is a lesson some students see
and others do not.

    tools/index/check_spartm.py --root <repo-root>
    tools/index/check_spartm.py --root . --site site/index.html --android android-app/app/src/main/assets/www/index.html

exit 0 = identical, exit 1 = they differ (the diff is printed).
"""
import argparse
import json
import os
import re
import sys

PATTERN = re.compile(r"SPARTM\s*=\s*(\[\[.*?\]\])\s*;", re.S)


def load(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    m = PATTERN.search(src)
    if not m:
        return None, "no SPARTM literal found"
    try:
        return json.loads(m.group(1)), None
    except Exception as e:
        return None, "SPARTM literal does not parse: %s" % e


def key(row):
    return (str(row[0]), str(row[1]), str(row[2]), str(row[5]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--site", default="site/index.html")
    ap.add_argument("--android", default="android-app/app/src/main/assets/www/index.html")
    ap.add_argument("--live-url", default="", help="compare the bundled copy against the live site instead of the repo's site/index.html")
    a = ap.parse_args()
    and_p = os.path.join(a.root, a.android)
    if a.live_url:
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request(a.live_url, headers={"user-agent": "mye-spartm-gate"}), timeout=60) as r:
            live_html = r.read().decode("utf-8", "replace")
        m = PATTERN.search(live_html)
        site, e1 = (json.loads(m.group(1)), None) if m else (None, "no SPARTM literal on the live page")
        site_p = a.live_url
    else:
        site_p = os.path.join(a.root, a.site)
        if not os.path.isfile(site_p):
            print("SPARTM CHECK: %s is missing" % site_p)
            return 1
        site, e1 = load(site_p)
    if not os.path.isfile(and_p):
        print("SPARTM CHECK: %s is missing" % and_p)
        return 1
    android, e2 = load(and_p)
    for p, e in ((site_p, e1), (and_p, e2)):
        if e:
            print("SPARTM CHECK FAIL: %s: %s" % (p, e))
            return 1
    print("site SPARTM rows: %d, android SPARTM rows: %d" % (len(site), len(android)))
    s, d = {key(r) for r in site}, {key(r) for r in android}
    only_site, only_android = sorted(s - d), sorted(d - s)
    changed = []
    smap = {key(r): r for r in site}
    dmap = {key(r): r for r in android}
    for k in s & d:
        if smap[k] != dmap[k]:
            changed.append((k, smap[k], dmap[k]))
    for k in only_site[:20]:
        print("only in site:    %s" % (k,))
    for k in only_android[:20]:
        print("only in android: %s" % (k,))
    for k, x, y in changed[:20]:
        print("differs: %s  site=%s android=%s" % (k, x, y))
    if only_site or only_android or changed:
        print("SPARTM CHECK FAIL: %d only in site, %d only in android, %d rows differ"
              % (len(only_site), len(only_android), len(changed)))
        if len(only_site) > len(only_android):
            print("APK would ship %d rows, live has %d - %d parts missing. Run tools/make_assets.py before building."
                  % (len(android), len(site), len(only_site)))
        return 1
    print("SPARTM CHECK OK: the two copies are identical, row for row")
    return 0


if __name__ == "__main__":
    sys.exit(main())
