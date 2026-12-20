#!/usr/bin/env python3
"""Every img a practical card advertises must resolve before a deploy ships.

Reads practical/d/*.json and practical/data.json, collects (id, img) pairs, and GETs each
URL once. A URL that does not answer 200 stops the deploy and prints the id and the URL,
not a count: a count tells you a deploy is blocked, the pair tells you what to fix.

Cost control, because the assets host is shared:
  * one request per distinct URL per run, however many cards share it;
  * results are cached in --cache and a URL verified within --ttl-hours is not requested
    again, so a deploy only pays for new or changed images;
  * a light ranged GET, a small worker pool, and a hard cap on new requests per run
    (--max-new). If the cap is hit the run stops with exit 3 (NOT verified), never 0.

usage:
  check_img_assets.py --tree .                       # gate a deploy
  check_img_assets.py --tree . --prove URL           # must fail: a URL that should 404
"""
import argparse, glob, json, os, sys, time
import threading
from urllib import request, error

UA = 'MYE-deploy-img-check/1.0'


def collect(tree):
    """Returns (pairs, empty) where empty counts cards carrying img as an empty string.

    A present-but-empty img is not a URL, so it is not something this check can resolve - but it
    is also not a picture, and a run that stays silent about it reads as "every card has one".
    Count it and print it; never fail the deploy on it, or the known gaps block every deploy.
    """
    pairs = []
    empty = [0]
    files = sorted(glob.glob(os.path.join(tree, 'practical/d/*.json')))
    data = os.path.join(tree, 'practical/data.json')
    if os.path.exists(data):
        files.append(data)
    for p in files:
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            print('IMG CHECK: cannot read %s: %s' % (p, e))
            return None
        def walk(o):
            if isinstance(o, dict):
                img = o.get('img')
                if isinstance(img, str) and img.startswith('http'):
                    pairs.append((o.get('id') or '?', img))
                elif isinstance(img, str) and not img.strip():
                    empty[0] += 1
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(d)
    return pairs, empty[0]


def status(url, timeout):
    req = request.Request(url, headers={'User-Agent': UA, 'Range': 'bytes=0-0'})
    try:
        with request.urlopen(req, timeout=timeout) as r:
            return r.status
    except error.HTTPError as e:
        return e.code
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--cache', default='/tmp/mye/img-check-cache.json')
    ap.add_argument('--ttl-hours', type=float, default=168)
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--timeout', type=float, default=8)
    ap.add_argument('--max-new', type=int, default=4000)
    ap.add_argument('--budget-seconds', type=float, default=0,
                    help='stop after this long, saving the cache; exit 3 if not finished')
    ap.add_argument('--prove', action='append', default=[])
    a = ap.parse_args()

    got = collect(a.tree)
    if got is None:
        return 2
    pairs, empty = got
    by_url = {}
    for cid, url in pairs:
        by_url.setdefault(url, []).append(cid)
    print('IMG CHECK: %d cards, %d distinct urls' % (len(pairs), len(by_url)))
    if empty:
        print('IMG CHECK: %d card(s) carry img as an empty string - no picture, and nothing for '
              'this check to resolve. Not a deploy failure; the count is here so it cannot pass '
              'unnoticed.' % empty)

    cache = {}
    if os.path.exists(a.cache):
        try:
            cache = json.load(open(a.cache))
        except Exception:
            cache = {}
    cutoff = time.time() - a.ttl_hours * 3600

    if a.prove:
        # prove mode: check only the URLs named, so it answers in a second and always fails
        todo = list(dict.fromkeys(a.prove))
        print('IMG CHECK PROVE: checking %d named url(s), every one must trip the check' % len(todo))
    else:
        todo = [u for u in by_url if cache.get(u, {}).get('at', 0) < cutoff]
    if len(todo) > a.max_new:
        # 20 Dec 2026: this used to refuse with a message the caller rendered as "a practical card
        # advertises an image that does not resolve" - a content fault this check had not tested
        # and had not found. It says what it measured now: the cache is short, not the assets.
        print('IMG CHECK REFUSED: %d URL(s) need checking, above the per-run cap of %d. Raise '
              '--max-new or run again to extend the cache. NO FAILING URL WAS FOUND in this run.'
              % (len(todo), a.max_new))
        return 3

    bad = []
    lock = threading.Lock()
    idx = [0]
    stop = [False]

    def worker():
        while True:
            with lock:
                if stop[0] or idx[0] >= len(todo):
                    return
                url = todo[idx[0]]
                idx[0] += 1
            code = status(url, a.timeout)
            with lock:
                cache[url] = {'at': time.time(), 'code': code}
                if code not in (200, 206):
                    for cid in by_url.get(url, ['(prove)']):
                        bad.append((cid, url, code))

    t_start = time.time()
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(a.workers, max(1, len(todo))))]
    for t in threads:
        t.start()
    finished = False
    while True:
        time.sleep(1.0)
        alive = [t for t in threads if t.is_alive()]
        # the cache is the point: write it as we go, so a budget stop keeps the work done
        try:
            with lock:
                snapshot = dict(cache)
            json.dump(snapshot, open(a.cache, 'w'))
        except Exception:
            pass
        if not alive:
            finished = True
            break
        if a.budget_seconds and time.time() - t_start > a.budget_seconds:
            stop[0] = True
            for t in threads:
                t.join(timeout=5)
            break

    os.makedirs(os.path.dirname(a.cache), exist_ok=True)
    with lock:
        snapshot = dict(cache)
    json.dump(snapshot, open(a.cache, 'w'))

    unchecked = len(todo) - sum(1 for u in todo if u in cache)
    if a.budget_seconds and not finished and unchecked > 0:
        print('IMG CHECK INCOMPLETE: %d of %d urls still unchecked (budget %.0fs); cache saved, '
              'run again to continue' % (unchecked, len(todo), a.budget_seconds))
        return 3
    if bad:
        for cid, url, code in bad:
            print('BROKEN IMG: %s -> %s (%s)' % (cid, url, code if code else 'no answer'))
        print('IMG CHECK FAILED: %d card(s) advertise an image that does not resolve' % len(bad))
        return 2
    print('IMG CHECK OK: %d distinct urls resolve (checked %d this run)' % (len(by_url), len(todo)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
