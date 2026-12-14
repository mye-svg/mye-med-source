#!/usr/bin/env python3
"""How many parts can a student actually open, measured from outside.

Reads the live content-index.json, then asks the live site for each part's main document
at the URL the app itself builds (/pf/<subj>/ch<N>/p<M>/merged_EN.pdf) and counts the
answers. 200 = the document is served. 401/403 = the paid gate is answering. 404 = the
part's document is not there at all. 000 = the host could not be reached (UNVERIFIED,
never counted as missing).

Usage: reader_coverage.py [--base URL] [--workers N] [--json OUT]
"""
import argparse, json, sys, urllib.request, urllib.error, re
from concurrent.futures import ThreadPoolExecutor

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'user-agent': 'mye-reader-coverage'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b''
    except Exception:
        return 0, b''

def head(url, timeout=25):
    req = urllib.request.Request(url, method='HEAD', headers={'user-agent': 'mye-reader-coverage'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--sample', type=int, default=60,
                    help='probe only this many parts, spread evenly over the population '
                         '(0 = every part). Default 60: a full sweep is 1,532 Function '
                         'invocations against a 100,000/day account budget and needs a '
                         'deliberate --sample 0.')
    ap.add_argument('--json', default='/tmp/mye/reader-coverage.json')
    a = ap.parse_args()
    st, body = get(a.base + '/content-index.json')
    if st != 200:
        print(f"UNVERIFIED: content-index.json answered {st} - nothing measured")
        return 2
    keys = sorted({f"{m[0]}/ch{m[1]}/p{m[2]}" for m in re.findall(r'\b([a-z0-9]+)/ch(\d+)/p(\d+)/', body.decode('utf-8', 'replace'))})
    print(f"parts referenced by the live content-index.json: {len(keys)}")
    if a.sample and a.sample < len(keys):
        step = len(keys) / a.sample
        keys = [keys[int(i * step)] for i in range(a.sample)]
        print(f"probing a sample of {len(keys)} parts (--sample {a.sample}; use --sample 0 for all)")
    def probe(k):
        return k, head(f"{a.base}/pf/{k}/merged_EN.pdf")
    res = {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for k, code in ex.map(probe, keys):
            res[k] = code
    open_ = [k for k, c in res.items() if c == 200]
    gated = [k for k, c in res.items() if c in (401, 403)]
    missing = [k for k, c in res.items() if c == 404]
    other = {k: c for k, c in res.items() if c not in (200, 401, 403, 404)}
    print(f"open (200): {len(open_)}   gated (401/403): {len(gated)}   missing (404): {len(missing)}   unreachable/other: {len(other)}")
    if a.sample and a.sample < 1532:
        share = len(open_) / max(1, len(res))
        print(f"sampled share open: {share:.1%} (extrapolating to {round(share * 1532)} of 1532 is an estimate, not a count)")
    if other:
        print("  examples:", list(other.items())[:5])
    try:
        json.dump({'base': a.base, 'parts': len(keys), 'open': len(open_), 'gated': len(gated),
                   'missing': len(missing), 'other': len(other), 'codes': res}, open(a.json, 'w'))
        print("written:", a.json)
    except Exception as e:
        print("could not write json:", e)
    return 0 if not other else 1

if __name__ == '__main__':
    sys.exit(main())
