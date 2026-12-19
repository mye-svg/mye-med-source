#!/usr/bin/env python3
"""Refuse a pack that carries a placeholder lesson.

19 Dec 2026. A student could open lessons whose whole text was template filler - "The set gene of
the brake holds the cell in the set rest in the normal tissue" - served as real lessons in 329
packs, 2,856 of them across 29 subjects. The smallest real lesson anywhere is 22,574 bytes and
these are 2.6-2.9 KB, so size alone separates them: a one-page PDF with a page of prose cannot be
under ten kilobytes unless the prose was never written.

    check_stubs.py --tree DIR                 report, exit 0
    check_stubs.py --tree DIR --refuse        exit 1 when any pack carries a stub
    check_stubs.py --tree DIR --subject pat   one subject

Nothing is deleted and no row is touched: this only says what is there. Dropping the stub rows
from the catalogue is a separate, deliberate act - a stub row is the only record of a lesson that
still has to be written.
"""
import argparse, glob, json, os, sys, zipfile

FLOOR = 10000


def scan(tree, subject=None):
    rows = []
    pat = os.path.join(tree, 'packs', ('%s-*.zip' % subject) if subject else '*.zip')
    for p in sorted(glob.glob(pat)):
        try:
            z = zipfile.ZipFile(p)
        except Exception:
            continue
        stub, real, names = 0, 0, []
        for n in z.namelist():
            if not n.startswith('Lessons/') or not n.lower().endswith('.pdf'):
                continue
            info = z.getinfo(n)
            if info.file_size < FLOOR:
                stub += 1
                names.append((n.split('/')[-1], info.file_size))
            else:
                real += 1
        if stub:
            rows.append({'pack': os.path.basename(p), 'stub': stub, 'real': real, 'names': names})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', default='')
    ap.add_argument('--refuse', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    rows = scan(a.tree, a.subject or None)
    stubs = sum(r['stub'] for r in rows)
    reals = sum(r['real'] for r in rows)
    if a.json:
        print(json.dumps({'packs': len(rows), 'stubs': stubs, 'real': reals, 'detail': rows}, indent=1))
    else:
        print('STUB CHECK: %d pack(s) carry a lesson under %d bytes' % (len(rows), FLOOR))
        print('STUB CHECK: %d stub lesson(s), %d real lesson(s) in those packs' % (stubs, reals))
        for r in rows[:12]:
            print('  %-40s stub %2d  real %2d' % (r['pack'], r['stub'], r['real']))
        if len(rows) > 12:
            print('  ... %d more pack(s), see --json' % (len(rows) - 12))
    if a.refuse and stubs:
        print('REFUSED: a pack carries a placeholder lesson - a stub is a lesson that was announced '
              'and never written, and it must not ship as one')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
