#!/usr/bin/env python3
"""A paid subject must have no file in the free static root.

20 Dec 2026: /rd/<subj>/ch<n>/p<m>.pdf is a static copy of a part document, and sync_rd_static.py
wrote it from every pack in packs/ AND paid-packs/ without asking whether the subject is paid. 38
files under msk, pgneph and pgnutrition were live and served 200 with no token: a paid document
behind a public URL. The paywall is the /pf function; a static file in front of it is not a gate.

This gate refuses the deploy if any file exists under rd/<paid-subject>/. The paid subjects come
from the tree, not from a hand list: every paid-packs/<subj>-ch<n>-p<m>.zip name, plus every
subject named in data/paid-parts.json.

    check_rd_paid.py --tree <deploy tree>
    exit 0 = no paid subject has a file under /rd, exit 1 = at least one does (each printed)
"""
import argparse, glob, json, os, sys


def paid_subjects(tree):
    subs = set()
    for p in glob.glob(os.path.join(tree, 'paid-packs', '*.zip')):
        b = os.path.basename(p)
        if '-ch' in b:
            subs.add(b.split('-ch')[0].lower())
    try:
        with open(os.path.join(tree, 'data', 'paid-parts.json')) as fh:
            j = json.load(fh)
        for row in (j.get('parts') or []):
            subs.add(str(row).split('/')[0].lower())
    except Exception:
        pass
    return sorted(s for s in subs if s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    subs = paid_subjects(a.tree)
    if not subs:
        print('RD PAID: no paid subject found in the tree - nothing to check')
        return 0
    bad = []
    for s in subs:
        d = os.path.join(a.tree, 'rd', s)
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                bad.append(os.path.relpath(os.path.join(root, f), a.tree))
    print('RD PAID: %d paid subject(s) checked (%s); %d file(s) under /rd'
          % (len(subs), ', '.join(subs), len(bad)))
    if bad:
        for p in sorted(bad)[:40]:
            print('  LEAK %s' % p)
        if len(bad) > 40:
            print('  ... and %d more' % (len(bad) - 40))
        print('RD PAID REFUSED: a paid subject has a static file in the free root; '
              'delete it and let sync_rd_static skip paid subjects')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
