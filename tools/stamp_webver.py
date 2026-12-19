#!/usr/bin/env python3
"""Stamp the web build's version into the app.js literal from version.json.

Why this exists: _verSync compares version.json's `webver` with the BUILD_VER literal inside
js/app.js, and on 19 Dec 2026 the served page said webver 9.0.93 while its own app.js said
BUILD_VER="9.0.89". Nothing wrote that literal on the web side - tools/stamp_version.py writes it
inside the APK build - so the comparison could never agree, and every visit refreshed the service
worker, set mmUpdPending and offered a reload that changed nothing. When a real update lands the
prompt has already been crying wolf.

One source, one place: version.json is the published pointer, so the literal is stamped from it at
publish time. The APK build still stamps its own copy with the version it is building, which is
right for the app shell; this is the site's copy.

    tools/stamp_webver.py --tree /tmp/d_drama [--apply] [--check]

Without --apply it prints what it would write. --check exits 1 when the literal and the published
pointer disagree, so a deploy can refuse instead of shipping the mismatch.
"""
import argparse
import json
import os
import re
import sys

LINE = re.compile(r'var BUILD_VER="([0-9.]*)";var APP_VER=BUILD_VER;var APP_CODE=(\d+)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()

    vj = os.path.join(a.tree, 'version.json')
    js = os.path.join(a.tree, 'js', 'app.js')
    for p in (vj, js):
        if not os.path.isfile(p):
            print('REFUSED: %s is missing' % p)
            return 1
    j = json.load(open(vj, encoding='utf-8'))
    want = str(j.get('webver') or j.get('version') or '')
    if not want:
        print('REFUSED: version.json names no webver and no version')
        return 1
    s = open(js, encoding='utf-8').read()
    m = LINE.search(s)
    if not m:
        print('REFUSED: js/app.js has no BUILD_VER literal of the expected shape')
        return 1
    have, code = m.group(1), m.group(2)
    if have == want:
        print('stamp      : BUILD_VER %s already matches version.json webver' % have)
        return 0
    if a.check:
        print('MISMATCH   : js/app.js says BUILD_VER="%s" and version.json says webver %s - '
              'the update prompt would fire on every visit' % (have, want))
        return 1
    print('stamp      : BUILD_VER "%s" -> "%s" (APP_CODE %s kept)' % (have, want, code))
    if not a.apply:
        print('REHEARSAL: nothing written (pass --apply)')
        return 0
    s2 = LINE.sub('var BUILD_VER="%s";var APP_VER=BUILD_VER;var APP_CODE=%s' % (want, code), s, count=1)
    open(js, 'w', encoding='utf-8').write(s2)
    print('written    : js/app.js')
    return 0


if __name__ == '__main__':
    sys.exit(main())
