#!/usr/bin/env python3
"""Prove that the copy of the production shell in this repo is what the site serves.

The site is a Cloudflare Pages project with no Git integration: production is uploaded with
`wrangler pages deploy` from a tree rebuilt out of the live deployment. That is how the repo came to
hold a 10.6 MB single-file `site/index.html` that production does not serve, while the shell that
production does serve (`/`, `/css/`, `/js/`, `/vendor/`) existed only on the live site. Every check
that compared the repo to production then measured something other than what students load.

This script closes that hole. The repo root mirrors the production URL space:

    /index.html                     ->  index.html
    /css/stylec2.css                ->  css/stylec2.css
    /js/app.js                      ->  js/app.js

`tools/deploy/live-shell.sha256` is the manifest: one `sha256  <served path>` line per file. The
script fetches each served path, hashes the bytes, and fails if the live bytes, the manifest and the
repo file do not agree. Run it before starting work on a screen, and after any deploy that changed
the shell.

    tools/deploy/check_shell_drift.py             # check; exit 0 = repo matches production
    tools/deploy/check_shell_drift.py --write     # refresh the repo copy and the manifest from live

`--write` is only for after a deploy that changed the shell. Using it to silence a failure hides
exactly the drift this exists to catch.
"""
import argparse
import hashlib
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://mye-med.pages.dev'
HERE = os.path.dirname(os.path.abspath(__file__))
# 18 Dec 2026: this lane's deploy tree is the mirror (MYE_MIRROR), not the repo root - the shell it
# ships lives there. MYE_SHELL_ROOT names that tree; without it the old repo-root default stands.
ROOT = os.environ.get('MYE_SHELL_ROOT') or os.path.dirname(os.path.dirname(HERE))
MANIFEST = os.path.join(HERE, 'live-shell.sha256')
UA = {'User-Agent': 'mye-med-shell-drift', 'Cache-Control': 'no-cache'}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_manifest(path):
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            digest, served = line.split(None, 1)
            rows.append((digest, served.strip()))
    return rows


def fetch(base, served):
    # /index.html is served at / (the site answers /index.html with a 308 to /), so ask for / and
    # hash the bytes a browser would actually parse.
    path = '/' if served.rstrip('/') == '/index.html' else served
    url = base + urllib.parse.quote(path, safe='/')
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=BASE)
    ap.add_argument('--manifest', default=MANIFEST)
    ap.add_argument('--write', action='store_true')
    # 18 Dec 2026: in the publish path the tree being stamped is the deploy tree, and writing the
    # live bytes back over it reverted an unpublished edit - the counts fix was clobbered that way.
    # --manifest-only refreshes the manifest from live and leaves the tree alone.
    ap.add_argument('--manifest-only', action='store_true')
    a = ap.parse_args()

    if not os.path.exists(a.manifest):
        print('manifest missing: ' + a.manifest)
        return 2
    rows = read_manifest(a.manifest)
    if not rows:
        print('manifest is empty: ' + a.manifest)
        return 2

    drift, errors, checked = [], [], 0
    new_rows = []
    for digest, served in rows:
        local = os.path.join(ROOT, served.lstrip('/'))
        try:
            live = fetch(a.base, served)
        except urllib.error.HTTPError as e:
            errors.append('%s: live returned HTTP %s' % (served, e.code))
            new_rows.append((digest, served))
            continue
        except Exception as e:
            errors.append('%s: live fetch failed (%s)' % (served, e))
            new_rows.append((digest, served))
            continue
        live_sha = sha(live)
        local_sha = sha(open(local, 'rb').read()) if os.path.exists(local) else None
        checked += 1
        if a.write or a.manifest_only:
            if a.write:
                os.makedirs(os.path.dirname(local) or ROOT, exist_ok=True)
                with open(local, 'wb') as f:
                    f.write(live)
            new_rows.append((live_sha, served))
            if live_sha != digest:
                print('updated %s  %s -> %s' % (served, digest[:12], live_sha[:12]))
            continue
        if live_sha != digest:
            drift.append('%s: live is %s, manifest says %s' % (served, live_sha[:12], digest[:12]))
        elif local_sha is None:
            errors.append('%s: missing in the repo' % served)
        elif local_sha != digest:
            drift.append('%s: repo file is %s, live is %s' % (served, local_sha[:12], live_sha[:12]))

    if a.write or a.manifest_only:
        with open(a.manifest, 'w', encoding='utf-8') as f:
            f.write('# production shell: sha256  <path as the site serves it>\n')
            f.write('# refresh with: tools/deploy/check_shell_drift.py --write\n')
            for digest, served in new_rows:
                f.write('%s  %s\n' % (digest, served))
        print('wrote %d files and %s' % (len(new_rows), a.manifest))
        return 0 if not errors else 2

    for line in drift:
        print('DRIFT  ' + line)
    for line in errors:
        print('ERROR  ' + line)
    if drift or errors:
        print('SHELL DRIFT: %d file(s) differ, %d error(s), %d checked against %s'
              % (len(drift), len(errors), checked, a.base))
        print('The repo copy is not what students load. Refresh it with --write only after a deploy '
              'that changed the shell; otherwise fix the repo copy.')
        return 1
    print('SHELL OK: %d file(s) match %s' % (checked, a.base))
    return 0


if __name__ == '__main__':
    sys.exit(main())
