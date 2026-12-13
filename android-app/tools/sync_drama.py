#!/usr/bin/env python3
"""Keep the bundled drama player identical to the one the live site serves.

assets/www/drama/drama.js is carried over from the previous APK, so without this the app ships
whatever player that APK had - which is how the app ended up with an old player after the site was
fixed. The workflow step "Check the drama player matches the live site" runs this file; it was
referenced but missing from the tree, so every build stopped there.

Fails loudly: a 404, an HTML error page or a body without the MYEDrama entry point is not a player.
"""
import hashlib
import os
import sys
import time
import urllib.request

SITE = os.environ.get('MYE_SITE', 'https://mye-med.pages.dev').rstrip('/')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, 'app', 'src', 'main', 'assets', 'www', 'drama', 'drama.js')


def main():
    url = '%s/drama/drama.js?cb=%d' % (SITE, int(time.time() * 1000))
    req = urllib.request.Request(url, headers={'User-Agent': 'MYE_MED-build'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read().decode('utf-8')
    except Exception as e:
        print('drama: cannot fetch %s (%s)' % (url, e), file=sys.stderr)
        return 1
    if not body or 'MYEDrama' not in body or body.lstrip().lower().startswith(('<!doctype', '<html')):
        print('drama: %s did not return the player (%d bytes)' % (url, len(body)), file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    with open(DEST, 'w', encoding='utf-8', newline='') as f:
        f.write(body)
    with open(DEST, encoding='utf-8') as f:
        on_disk = f.read()
    if on_disk != body:
        print('drama: the bundled file does not match what was fetched', file=sys.stderr)
        return 1
    print('drama: synced from %s (%d bytes, sha256 %s)'
          % (SITE, len(body.encode('utf-8')), hashlib.sha256(on_disk.encode('utf-8')).hexdigest()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
