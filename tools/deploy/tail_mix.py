#!/usr/bin/env python3
"""Classify a captured `wrangler pages deployment tail` log: what spends the Function quota.

Every entry is one Function invocation, so the mix here is the mix of the 100,000-a-day cap.
Prints the count by first path segment, the distinct paths, and the repeat factor, which is the
number that says whether the same lesson is opened over and over by the same visitors.

usage: tail_mix.py /tmp/tail.log [--top 15]
"""
import argparse, collections, json, sys

def events(path):
    txt = open(path, encoding='utf-8', errors='replace').read()
    dec = json.JSONDecoder()
    i, out = 0, []
    while i < len(txt):
        while i < len(txt) and txt[i] in ' \n\r\t':
            i += 1
        if i >= len(txt):
            break
        try:
            o, j = dec.raw_decode(txt, i)
            out.append(o)
            i = j
        except Exception:
            i += 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('log')
    ap.add_argument('--top', type=int, default=15)
    a = ap.parse_args()
    evs = events(a.log)
    paths = []
    for o in evs:
        u = ((o.get('event') or {}).get('request') or {}).get('url') or ''
        if not u:
            continue
        paths.append('/' + u.split('://', 1)[-1].split('/', 1)[-1])
    print('invocations captured: %d' % len(paths))
    if not paths:
        return 0
    seg = collections.Counter('/' + p.strip('/').split('/')[0].split('?')[0] for p in paths)
    total = len(paths)
    print('\nby first segment:')
    for k, n in seg.most_common():
        print('  %-18s %6d  %5.1f%%' % (k, n, 100.0 * n / total))
    clean = [p.split('?')[0] for p in paths]
    uniq = set(clean)
    print('\ndistinct paths: %d of %d requests (repeat factor %.2f)' % (len(uniq), total, total / max(len(uniq), 1)))
    print('\nmost requested paths:')
    for p, n in collections.Counter(clean).most_common(a.top):
        print('  %6d  %s' % (n, p[:110]))
    pf = [p for p in clean if p.startswith('/pf/')]
    if pf:
        print('\n/pf: %d requests, %d distinct, %.1f%% of the sample'
              % (len(pf), len(set(pf)), 100.0 * len(pf) / total))
        deep = [p for p in pf if p.count('/') > 5]
        print('/pf member opens: %d   part opens (/ar,/en): %d' % (len(deep), len(pf) - len(deep)))
    return 0

if __name__ == '__main__':
    sys.exit(main())
