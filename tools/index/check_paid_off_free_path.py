#!/usr/bin/env python3
"""A paid part must not still be downloadable from the free path.

Reads data/paid-parts.json (the same file /pf and the offline checks read) and, for every
listed part, asserts on the live site that:
  /packs/<subj>-ch<c>-p<p>.zip           -> 404   (the archive moved to /paid-packs/)
  /packs/<subj>/ch<c>/p<p>/merged_EN.pdf -> 404   (the loose copy moved too)
  /paid-packs/<subj>-ch<c>-p<p>.zip      -> 401   (gated, without a token)
and, when a token is supplied, that the paid copy is 200 with it.

A gate that cannot fail is not a gate, so --prove runs the same checks against parts that
are still free and must FAIL with the reason. Run it that way before trusting a green run.

usage:
  check_paid_off_free_path.py                      # parts from data/paid-parts.json
  check_paid_off_free_path.py --prove msk/2/1      # must fail: this part is still free
  check_paid_off_free_path.py --parts msk/2/1 --base https://preview.example
  check_paid_off_free_path.py --token <bearer>     # also assert the paid copy is 200
"""
import argparse, json, os, subprocess, sys

FREE_ZIP = '{base}/packs/{subj}-ch{ch}-p{p}.zip'
FREE_LOOSE = '{base}/packs/{subj}/ch{ch}/p{p}/merged_EN.pdf'
PAID_ZIP = '{base}/paid-packs/{subj}-ch{ch}-p{p}.zip'


UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'


def status(url, token=None):
    # curl, not urllib: the CDN answers 403 to a bare library user agent, which would make
    # every check look "blocked" instead of measuring what a browser actually gets.
    # A cache-buster is not optional: run seconds after a deploy, the edge still serves the
    # old 200 for a moved file, and this check then reports a violation that is not there
    # (it rolled back a correct flip on 13 Dec 07:07 for exactly that reason).
    import time as _t, random as _r
    url = url + ('&' if '?' in url else '?') + 'cb=%d%d' % (int(_t.time() * 1000), _r.randint(0, 999))
    cmd = ['curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', '-A', UA, url]
    if token:
        cmd += ['-H', 'authorization: Bearer ' + token]
    try:
        return int(subprocess.run(cmd, capture_output=True, text=True, timeout=40).stdout.strip() or 0)
    except Exception:
        return 0


def parts_from_tree(tree):
    f = os.path.join(tree, 'data/paid-parts.json')
    if not os.path.exists(f):
        return []
    j = json.load(open(f, encoding='utf-8'))
    return [str(x) for x in (j.get('parts') or [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--tree', default='/tmp/msk21U2')
    ap.add_argument('--parts', nargs='*')
    ap.add_argument('--token')
    ap.add_argument('--prove', nargs='*', help='parts that are still free; the run must fail')
    a = ap.parse_args()

    if a.prove is not None:
        keys = a.prove
        expect_fail = True
        print('PROVE MODE: these parts are still free, every one of them must trip the check')
    else:
        keys = a.parts if a.parts else parts_from_tree(a.tree)
        expect_fail = False
        if not keys:
            print('no paid parts listed in data/paid-parts.json - nothing to check')
            print('RESULT: 0 paid part(s), 0 violation(s)')
            return 0

    bad = 0
    for key in keys:
        try:
            subj, ch, p = key.split('/')
        except ValueError:
            # A bare subject key (`msk`, `pgnutrition`) gates the whole subject, not one part.
            # It has no zip of its own, so it is listed, not counted as a violation.
            print(f'SUBJECT KEY {key}: gates the whole subject, no part zip to probe'); continue
        fz = status(FREE_ZIP.format(base=a.base, subj=subj, ch=ch, p=p))
        fl = status(FREE_LOOSE.format(base=a.base, subj=subj, ch=ch, p=p))
        pz = status(PAID_ZIP.format(base=a.base, subj=subj, ch=ch, p=p))
        line = f'{key:24} free_zip={fz} free_loose={fl} paid_no_token={pz}'
        problems = []
        if fz not in (401, 404):
            problems.append(f'/packs/{subj}-ch{ch}-p{p}.zip returns {fz}, must be 401 or 404 - the part is paid but still free')
        if fl not in (401, 404):
            problems.append(f'/packs/{subj}/ch{ch}/p{p}/merged_EN.pdf returns {fl}, must be 401 or 404 - the loose copy is still free')
        if pz != 401:
            problems.append(f'/paid-packs/{subj}-ch{ch}-p{p}.zip returns {pz} without a token, must be 401')
        if a.token:
            pt = status(PAID_ZIP.format(base=a.base, subj=subj, ch=ch, p=p), a.token)
            line += f' paid_with_token={pt}'
            if pt != 200:
                problems.append(f'/paid-packs/... returns {pt} with an active token, must be 200')
        print(line)
        for pr in problems:
            print('   VIOLATION:', pr)
        bad += len(problems)

    print(f'RESULT: {len(keys)} part(s), {bad} violation(s)')
    if expect_fail and bad == 0:
        print('PROVE FAILED: the check passed on a part that is still free - it is blind')
        return 2
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
