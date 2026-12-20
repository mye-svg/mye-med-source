#!/usr/bin/env python3
"""Write the /rd static tree from the packs, so the static-first reader cannot serve a stale copy.

The reader (app.js __pfStatic/__pfGet) tries /rd/<subj>/ch<N>/p<M>.pdf and accepts any PDF before
it asks /pf, so the /rd file IS what a student opens. This script makes that file a byte copy of
the part's merged_EN.pdf, and runs in the deploy pipeline before the gates, so a pack published in
a run gets its /rd file in the same run.

A merge larger than the Pages 25 MiB per-file cap cannot ship as a static file; that part's /rd
file is REMOVED so the reader falls through to /pf, which serves the same bytes from the function.
"""
import argparse
import hashlib
import os
import re
import sys
import zipfile

PACK_RE = re.compile(r'(.+)-ch(\d+)-p(\d+)\.zip$')
CAP = 8 * 1024 * 1024


def paid_subjects(tree):
    """A paid subject's bytes live in paid-packs/ and are served only by the /pf gate.
    20 Dec 2026: this script wrote them into the free static root anyway, and 38 files under
    msk, pgneph and pgnutrition served 200 with no token. A static file in front of a paywall
    is not a gate, so /rd is never written for a subject that is paid."""
    subs = set()
    d = os.path.join(tree, 'paid-packs')
    if os.path.isdir(d):
        for fn in os.listdir(d):
            if fn.endswith('.zip') and '-ch' in fn:
                subs.add(fn.split('-ch')[0].lower())
    try:
        import json as _json
        with open(os.path.join(tree, 'data', 'paid-parts.json')) as fh:
            for row in (_json.load(fh).get('parts') or []):
                subs.add(str(row).split('/')[0].lower())
    except Exception:
        pass
    return subs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    tree = a.tree
    rd = os.path.join(tree, 'rd')
    written = removed = unchanged = nocap = paid = 0
    PAID_SUBJECTS = paid_subjects(tree)
    for root in ('packs', 'paid-packs'):
        d = os.path.join(tree, root)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            m = PACK_RE.match(fn)
            if not m:
                continue
            subj, ch, pn = m.group(1), m.group(2), m.group(3)
            try:
                with zipfile.ZipFile(os.path.join(d, fn)) as z:
                    if 'merged_EN.pdf' not in z.namelist():
                        continue
                    data = z.read('merged_EN.pdf')
            except Exception:
                continue
            out = os.path.join(rd, subj, 'ch%s' % ch, 'p%s.pdf' % pn)
            if subj.lower() in PAID_SUBJECTS:
                if os.path.exists(out):
                    if not a.dry_run:
                        os.remove(out)
                    removed += 1
                paid += 1
                continue
            if len(data) > CAP:
                if os.path.exists(out):
                    if not a.dry_run:
                        os.remove(out)
                    removed += 1
                nocap += 1
                continue
            want = hashlib.sha256(data).hexdigest()
            if os.path.exists(out) and hashlib.sha256(open(out, 'rb').read()).hexdigest() == want:
                unchanged += 1
                continue
            if not a.dry_run:
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, 'wb') as fh:
                    fh.write(data)
            written += 1
    print('RD SYNC: %d written, %d removed (over the 25 MiB cap: %d), %d already current, %d paid part(s) kept out of /rd'
          % (written, removed, nocap, unchanged, paid))
    return 0


if __name__ == '__main__':
    sys.exit(main())
