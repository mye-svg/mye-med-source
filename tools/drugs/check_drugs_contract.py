#!/usr/bin/env python3
"""Check a candidate drugs.json against the live contract (see CONTRACT.md).

Fails closed: a shape problem is reported and the exit code is non-zero, so nothing
downstream can treat a malformed file as publishable.

  check_drugs_contract.py --candidate new.json [--live https://mye-med.pages.dev/data/drugs.json]
"""
import argparse, json, sys, urllib.request

TOP = ['v', 'src', 'n', 'sci', 'mfr', 'cls', 'frm', 'r']


def load(url):
    if url.startswith('http'):
        with urllib.request.urlopen(url) as r:
            return json.load(r)
    return json.load(open(url, encoding='utf-8'))


def check(doc):
    bad = []
    if list(doc) != TOP:
        bad.append('top-level keys %r, expected %r' % (list(doc), TOP))
    if not isinstance(doc.get('v'), int):
        bad.append('v is not an int')
    for k in ('sci', 'mfr', 'cls', 'frm'):
        v = doc.get(k)
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            bad.append('%s is not a list of strings' % k)
    rows = doc.get('r')
    if not isinstance(rows, list):
        bad.append('r is not a list')
        return bad
    if doc.get('n') != len(rows):
        bad.append('n (%r) does not equal len(r) (%d)' % (doc.get('n'), len(rows)))
    sizes = {k: len(doc.get(k, [])) for k in ('sci', 'mfr', 'cls', 'frm')}
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 10:
            bad.append('row %d is not a 10-element array' % i)
            continue
        for pos, key in ((2, 'sci'), (3, 'mfr'), (4, 'cls'), (5, 'frm')):
            v = row[pos]
            if not isinstance(v, int) or not (0 <= v < sizes[key]):
                bad.append('row %d: %s index %r out of range' % (i, key, v))
        if not isinstance(row[6], float):
            bad.append('row %d: price is %s, must be float' % (i, type(row[6]).__name__))
        if not (row[7] is None or isinstance(row[7], float)):
            bad.append('row %d: oldprice is %s, must be float or null' % (i, type(row[7]).__name__))
        if not isinstance(row[8], str) or not isinstance(row[9], str):
            bad.append('row %d: barcode/barcode_valid must be strings' % i)
        if len(bad) > 20:
            bad.append('... stopped after 20 problems')
            break
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidate', required=True)
    ap.add_argument('--live', default='https://mye-med.pages.dev/data/drugs.json')
    a = ap.parse_args()
    cand = load(a.candidate)
    bad = check(cand)
    if bad:
        print('REFUSED: %d shape problem(s)' % len(bad))
        for b in bad[:20]:
            print('  -', b)
        return 2
    print('shape ok: %d rows, %d sci / %d mfr / %d cls / %d frm'
          % (cand['n'], len(cand['sci']), len(cand['mfr']), len(cand['cls']), len(cand['frm'])))
    if a.live:
        live = load(a.live)
        print('live: %d rows' % live['n'])
        if cand['frm'] != live['frm']:
            print('NOTE: frm dictionary differs from live - that is a form-name change, not a data change')
        for k in ('sci', 'mfr', 'cls'):
            print('  %s: %d candidate vs %d live' % (k, len(cand[k]), len(live[k])))
        d = cand['n'] - live['n']
        print('row delta: %+d (%+.2f%%)' % (d, 100.0 * d / max(1, live['n'])))
        # compare only the fields that are direct copies of the source
        def key(doc, r):
            return (r[0], r[1], doc['mfr'][r[3]], r[8])
        lm = {}
        for r in live['r']:
            lm.setdefault(key(live, r), r)
        same = diff = 0
        moved = []
        for r in cand['r']:
            k = key(cand, r)
            if k in lm:
                o = lm[k]
                if r[6] == o[6] and r[7] == o[7]:
                    same += 1
                else:
                    diff += 1
                    if len(moved) < 5:
                        moved.append((r[0][:40], o[6], r[6]))
        print('matched by (name, arabic, company, barcode): %d same price, %d changed' % (same, diff))
        for m in moved:
            print('   price move:', m)
    return 0


if __name__ == '__main__':
    sys.exit(main())
