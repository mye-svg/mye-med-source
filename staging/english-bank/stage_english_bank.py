#!/usr/bin/env python3
"""Stage the all-English question bank: hide the Arabic question fields at render time.

Nothing in the data is touched. Every qa / ea / oa field stays in every pack JSON; this only
stops the renderer from choosing it.

Usage:
  stage_english_bank.py --check    show what would change, write nothing
  stage_english_bank.py --write    write the staged copy to --out
"""
import argparse, hashlib, json, os, re, sys

SRC = '/tmp/msk22/js/app.js'
OUT = '/tmp/mye/staged/app.js'

# (label, pattern, replacement, expected count)
EDITS = [
    ('qbText question pick',
     r'const t=ar\?\(q\.qa\|\|q\.q\):\(q\.q\|\|q\.qa\)',
     'const t=(q.q||q.qa)', 1),
    ('qbOpts options pick',
     r'\(ar\?\(q\.oa&&q\.oa\.length\?q\.oa:q\.o\):\(q\.o&&q\.o\.length\?q\.o:q\.oa\)\)',
     '((q.o&&q.o.length?q.o:q.oa))', 1),
    ('qbExp explanation pick',
     r'\(ar\?\(q\.ea\|\|q\.e\):\(q\.e\|\|q\.ea\)\)',
     '(q.e||q.ea)', 1),
    ('lesson quiz question text',
     r'ar\?x\.qa:x\.q', 'x.q', 5),
    ('lesson quiz options',
     r'ar\?x\.oa:x\.o', 'x.o', 5),
    ('lesson quiz explanation',
     r'ar\?x\.ea:x\.e', 'x.e', 5),
    ('site bank card question text',
     r'\(ar\?\(x\.q_ar\|\|x\.q_en\):\(x\.q_en\|\|x\.q_ar\)\)',
     '(x.q_en||x.q_ar)', 1),
    ('pbNormItem stops carrying Arabic',
     r'qr=\(it\.q_ar&&String\(it\.q_ar\)\.trim\(\)\)\?it\.q_ar:null',
     'qr=null', 1),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()

    s = open(SRC, encoding='utf-8').read()
    before = hashlib.sha256(s.encode()).hexdigest()
    print('source %s  %d bytes  sha256 %s' % (SRC, len(s.encode()), before))

    total = 0
    for label, pat, rep, want in EDITS:
        got = len(re.findall(pat, s))
        flag = 'ok' if got == want else 'MISMATCH'
        print('  %-38s %-8s found %d, expected %d' % (label, flag, got, want))
        if got != want:
            print('refusing: a count did not match, so the file is not what this edit assumes')
            return 2
        s = re.sub(pat, rep, s)
        total += got

    # the numbering label stays: a student reading an English question keeps "س"
    label_sites = len(re.findall(r'ar\?"س":"Q"', s))
    print('  numbering label kept Arabic: %d site(s)' % label_sites)

    leftovers = [p for p in (r'ar\?x\.qa', r'ar\?x\.oa', r'ar\?x\.ea') if re.search(p, s)]
    print('  Arabic-selection leftovers: %s' % (leftovers or 'none'))
    print('  edits applied: %d' % total)

    after = hashlib.sha256(s.encode()).hexdigest()
    print('staged sha256 %s  (%d bytes, %+d)' % (after, len(s.encode()), len(s.encode()) - len(open(SRC, encoding='utf-8').read().encode())))

    if a.write:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        open(a.out, 'w', encoding='utf-8').write(s)
        print('written %s' % a.out)
    else:
        print('dry run, nothing written')
    return 0

if __name__ == '__main__':
    sys.exit(main())
