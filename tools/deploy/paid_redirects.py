#!/usr/bin/env python3
"""Derive the paid-subject block lines from data/paid-parts.json, and check that a
_redirects file carries every one of them.

    python3 paid_redirects.py --tree /tmp/msk22 --emit          print the block
    python3 paid_redirects.py --tree /tmp/msk22 --check         exit 1 if any line is missing
    python3 paid_redirects.py --tree /tmp/msk22 --diff          show what the file lacks

Why derived rather than hand-written: the block is what keeps a paid subject's question
bank and index out of public reach, and today it is a list of literal paths. A subject
added to paid-parts.json without a matching literal is public the moment its file exists,
and nothing fails. This makes the list a function of the data and makes a missing line a
non-zero exit.
"""
import argparse, json, os, re, sys

TARGET = '/dl/_blocked'
# Every public path shape that carries a paid subject's questions or catalogue rows.
SHAPES = ('/packs/{s}-*', '/packs/index/{s}.json', '/packs/qbank/{s}.json', '/packs/video-links/{s}.json')


def subjects(tree):
    p = os.path.join(tree, 'data', 'paid-parts.json')
    with open(p, encoding='utf-8') as f:
        j = json.load(f)
    parts = j.get('parts') if isinstance(j, dict) else j
    subs = []
    for x in parts or []:
        s = str(x).split('/')[0].strip().lower()
        if s and s not in subs:
            subs.append(s)
    return sorted(subs)


def required(tree):
    out = []
    for s in subjects(tree):
        for shape in SHAPES:
            out.append((shape.format(s=s), TARGET, '302'))
    return out


def parse(path):
    rows = []
    if not os.path.exists(path):
        return rows
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        f = line.split()
        if len(f) >= 2:
            rows.append((f[0], f[1]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--emit', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--diff', action='store_true')
    a = ap.parse_args()
    req = required(a.tree)
    if a.emit:
        print('# generated from data/paid-parts.json by tools/deploy/paid_redirects.py - do not hand-edit')
        for src, dst, code in req:
            print('%-38s %s %s' % (src, dst, code))
        return 0
    have = dict(parse(os.path.join(a.tree, '_redirects')))
    missing = [(s, d) for s, d, _ in req if have.get(s) != d]
    if a.diff:
        for s, d in missing:
            print('MISSING  %-38s -> %s' % (s, d))
        if not missing:
            print('all %d derived lines present' % len(req))
        return 0
    if a.check:
        if missing:
            print('FAIL: %d of %d paid-block lines missing:' % (len(missing), len(req)))
            for s, d in missing:
                print('  %-38s should be -> %s' % (s, d))
            return 1
        print('OK: all %d paid-block lines present for %d paid subjects' % (len(req), len(subjects(a.tree))))
        return 0
    ap.print_help()
    return 2


if __name__ == '__main__':
    sys.exit(main())
