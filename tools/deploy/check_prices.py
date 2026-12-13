#!/usr/bin/env python3
"""The prices are the owner's, and a release must not change them.

Asserts the live /pay/config answers exactly 75 / 350 / 700 with 30 / 180 / 365 days, and that
it is not serving the "unavailable" shape. Exits 1 with the observed values on any difference,
so a publish stops instead of shipping a different price.

  check_prices.py                 # live
  check_prices.py --base URL      # another deployment
  check_prices.py --prove         # must FAIL: run against a deliberately wrong expectation
"""
import argparse, json, sys, urllib.request

EXPECT = {'month': (75, 30), 'term': (350, 180), 'year': (700, 365)}
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36'


def fetch(base):
    req = urllib.request.Request(base.rstrip('/') + '/pay/config', headers={'user-agent': UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def check(base, expect=EXPECT):
    d = fetch(base)
    bad = []
    if d.get('unavailable'):
        bad.append('config answers unavailable: %r' % (d.get('note') or ''))
    if not (d.get('note') or '').strip():
        bad.append('note: empty - the payment instructions would be blank')
    # wallet and instapay are only returned to a signed-in caller (payHandle sets them only when
    # payEmail succeeds), so an anonymous check can only prove they are hidden, not that they exist.
    if d.get('wallet'):
        bad.append('wallet: returned to an anonymous caller - it must require a session')
    plans = d.get('plans') or {}
    for k, (price, days) in expect.items():
        p = plans.get(k)
        if not p:
            bad.append('%s: missing' % k)
            continue
        if int(p.get('price', -1)) != price:
            bad.append('%s: price %r != %d' % (k, p.get('price'), price))
        if int(p.get('days', -1)) != days:
            bad.append('%s: days %r != %d' % (k, p.get('days'), days))
    return bad, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://medmaster-bot.mye-med.workers.dev')
    ap.add_argument('--prove', action='store_true')
    a = ap.parse_args()
    expect = dict(EXPECT)
    if a.prove:
        expect['term'] = (999, 999)
        print('PROVE MODE: expecting a wrong term price, this run must FAIL')
    bad, d = check(a.base, expect)
    if bad:
        print('PRICE CHECK FAILED (%s)' % a.base)
        for b in bad:
            print('  ' + b)
        print('  observed: %s' % json.dumps(d.get('plans'), ensure_ascii=False))
        return 1
    print('PRICE CHECK OK: %s -> 75/350/700 with 30/180/365 days' % a.base)
    return 0


if __name__ == '__main__':
    sys.exit(main())
