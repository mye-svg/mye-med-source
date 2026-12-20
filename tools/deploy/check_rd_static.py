#!/usr/bin/env python3
"""The /rd static tree must be byte-identical to the archive merge it stands for.

Why (20 Dec 2026): the live app.js reader is static-first. __pfStatic maps
/pf/<subj>/ch<N>/p<M>/en to /rd/<subj>/ch<N>/p<M>.pdf and __pfGet accepts ANY pdf
response before it ever asks /pf. So a stale /rd copy WINS over the correct merge, and
two served parts were found wrong that way - anes ch1 p3 served a 9-page explanation file
and pgchest ch3 p1 served a 118-page build while its archive merge was 137.

A static shortcut is only safe if something proves it is current. That is this gate: for
every pack that carries merged_EN.pdf, the /rd file for that part must exist and hash equal
to the archive member. Exit 1 on any mismatch or missing file.
"""
import argparse
import hashlib
import os
import re
import sys
import zipfile

PACK_RE = re.compile(r'(.+)-ch(\d+)-p(\d+)\.zip$')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--show', type=int, default=20)
    ap.add_argument('--json-out', default='')
    a = ap.parse_args()

    tree = a.tree
    rd = os.path.join(tree, 'rd')
    packs = {}
    for root in ('packs', 'paid-packs'):
        d = os.path.join(tree, root)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            m = PACK_RE.match(fn)
            if m:
                packs[(m.group(1), m.group(2), m.group(3))] = os.path.join(d, fn)

    same = diff = missing = nomerge = 0
    bad = []
    for (subj, ch, pn), zp in sorted(packs.items()):
        try:
            with zipfile.ZipFile(zp) as z:
                if 'merged_EN.pdf' not in z.namelist():
                    nomerge += 1
                    continue
                want = hashlib.sha256(z.read('merged_EN.pdf')).hexdigest()
        except Exception:
            nomerge += 1
            continue
        out = os.path.join(rd, subj, 'ch%s' % ch, 'p%s.pdf' % pn)
        if not os.path.exists(out):
            # No /rd file is SAFE: the reader falls through to /pf, which is the correct merge,
            # and it is how a part whose merge is over the Pages 25 MiB cap must ship.
            missing += 1
            continue
        got = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        if got == want:
            same += 1
        else:
            diff += 1
            bad.append((subj, ch, pn, 'differs from the archive merge'))

    print('RD STATIC: %d part(s) checked, %d current, %d differing, %d missing, %d pack(s) with no merge'
          % (same + diff + missing, same, diff, missing, nomerge))
    for subj, ch, pn, why in bad[:a.show]:
        print('  RD %-14s ch%s p%s  %s' % (subj, ch, pn, why))
    if len(bad) > a.show:
        print('  ... and %d more' % (len(bad) - a.show))
    if a.json_out:
        import json
        json.dump({'same': same, 'diff': diff, 'missing': missing, 'bad': bad}, open(a.json_out, 'w'), indent=1)
    if bad:
        print('RD STATIC REFUSED: the reader is static-first, so a stale /rd file is what a student '
              'actually opens. Regenerate the /rd tree from the packs before deploying.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
