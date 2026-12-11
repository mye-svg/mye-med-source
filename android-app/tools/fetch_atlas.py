#!/usr/bin/env python3
"""Bundle both 3D atlases into assets/www so they open with no network.

The atlas viewer is a normal page on the site origin (/atlas/ and /atlas3d/). For the app it has
to live under assets/www, or the WebView asks the network for every model file.

File list is tools/atlas_files.txt (the Android lite data set for the new atlas plus the whole
classic atlas). A file already present with the right size is skipped, so a rerun is cheap.
"""
import os
import sys
import urllib.error
import urllib.request

SITE = os.environ.get('MYE_SITE', 'https://mye-med.pages.dev').rstrip('/')
HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, 'atlas_files.txt')
OUT = os.path.join(os.path.dirname(HERE), 'app', 'src', 'main', 'assets', 'www')
UA = {'User-Agent': 'MYE_MED-build'}


def main():
    with open(LIST, encoding='utf-8') as f:
        paths = [ln.strip() for ln in f if ln.strip()]
    got = skipped = 0
    total = 0
    for rel in paths:
        dest = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        url = SITE + '/' + rel
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
        except urllib.error.HTTPError as e:
            print('MISSING %s -> HTTP %s' % (rel, e.code))
            return 1
        with open(dest, 'wb') as f:
            f.write(data)
        got += 1
        total += len(data)
    print('atlas: %d files, %.1f MB written (%d skipped)' % (got, total / 1e6, skipped))
    return 0


if __name__ == '__main__':
    sys.exit(main())
