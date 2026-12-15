#!/usr/bin/env python3
"""Refuse a deploy whose index.html does not load the runtime error reporter.

On 15 Dec 2026 the reporter was proved working at 02:20 and gone by 09:00: the tag lived in
the published index.html but not in the tree every deploy is built from, and site/js/err.js
existed only on the main branch, so a correct 9.0.89 publish replaced index.html without the
tag and dropped /js/err.js from production entirely. Nothing reported it, because the thing
that would have reported it was the thing that was missing.

This checks the tree, not the live site: index.html carries the tag, and js/err.js exists and
is the reporter. Exit 34 on either fault.
"""
import argparse, os, sys

TAG = '<script src="/js/err.js" defer></script>'
MARK = 'MYE_N runtime error reporter'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    idx = os.path.join(a.tree, 'index.html')
    js = os.path.join(a.tree, 'js', 'err.js')
    bad = []
    if not os.path.exists(idx):
        bad.append('index.html is missing')
    else:
        html = open(idx, 'rb').read().decode('utf-8', 'replace')
        if TAG not in html:
            bad.append('index.html does not carry %s' % TAG)
    if not os.path.exists(js):
        bad.append('js/err.js is missing from the tree')
    else:
        body = open(js, 'rb').read()
        if len(body) < 1000:
            bad.append('js/err.js is only %d bytes' % len(body))
        elif MARK not in body.decode('utf-8', 'replace'):
            bad.append('js/err.js does not look like the reporter (no "%s")' % MARK)
    if bad:
        for b in bad:
            print('  ERR-REPORTER  %s' % b)
        print('DEPLOY REFUSED: the error reporter would not load on the site (see above)')
        return 34
    print('err reporter: tag present in index.html, js/err.js %d bytes' % os.path.getsize(js))
    return 0

if __name__ == '__main__':
    sys.exit(main())
