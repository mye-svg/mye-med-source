#!/usr/bin/env python3
"""The door: refuse a delivery that does not carry the cut it was built on.

19 Dec 2026. Four of the seven lesson deliveries shipped that night carried no `kit:` line
anywhere in the artefact - the cut existed only in a message between agents. That is a
provenance claim that dies with the conversation: when the kit later names a regression, a part
whose cut was never written down cannot be re-checked, and the only way to find out is to guess.

    tools/deploy/check_delivery.py <delivery.zip> [...]        # check only
    tools/deploy/check_delivery.py <delivery.zip> --extract-to <dir>

WHAT IT REQUIRES: a MANIFEST member (MANIFEST.txt, MANIFEST.csv, MANIFEST.md, manifest.json) that
contains a kit line naming a cut - "kit: 6.814 sha256 c4c54a9006624019" or any line that pairs the
word kit with a 6.x cut. The identity hash is wanted but not required, because a lane that has the
cut and not the hash is still re-checkable; a lane with neither is not.

WHAT IT REFUSES: no manifest at all; a manifest with no kit line; a kit line with no cut number.
It does not judge the lessons - page counts, brand and high water are ship_part's business.
"""
import argparse, os, re, sys, zipfile

MANIFEST = re.compile(r'(^|/)(MANIFEST|manifest)(\.[a-z]+)?$', re.I)
KITLINE = re.compile(r'(?i)\bkit\b[^\n]{0,80}?\b(6\.\d{1,3}[a-z0-9.\-]*)')
CUT = re.compile(r'\b6\.\d{1,3}\b')


def check(path):
    try:
        z = zipfile.ZipFile(path)
    except Exception as e:
        return None, 'not a readable zip (%s)' % e
    names = z.namelist()
    mans = [n for n in names if MANIFEST.search(n)]
    if not mans:
        return None, 'no MANIFEST member at all'
    text = ''
    for m in mans:
        try:
            text += z.read(m).decode('utf-8', 'ignore') + '\n'
        except Exception:
            pass
    hit = KITLINE.search(text)
    if hit:
        return hit.group(1), None
    if CUT.search(text):
        return None, 'a cut number appears but no "kit:" line names it'
    return None, 'the manifest carries no kit line'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('zips', nargs='+')
    ap.add_argument('--extract-to', default='')
    a = ap.parse_args()
    bad = 0
    for p in a.zips:
        cut, why = check(p)
        if cut:
            print('OK       %s  kit %s' % (os.path.basename(p), cut))
            if a.extract_to:
                dest = os.path.join(a.extract_to, os.path.basename(p).rsplit('.', 1)[0])
                zipfile.ZipFile(p).extractall(dest)
                print('         extracted to %s' % dest)
        else:
            bad += 1
            print('REFUSED  %s  - %s' % (os.path.basename(p), why))
    if bad:
        print('\nDELIVERY REFUSED: %d of %d carry no cut. The cut has to travel with the file it '
              'describes, because a re-check against a regression is impossible without it. A lane '
              're-cuts with one line in its MANIFEST: "kit: 6.814 sha256 c4c54a9006624019".'
              % (bad, len(a.zips)))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
