#!/usr/bin/env python3
"""Measure what the Functions router actually costs, from the account's own numbers.

Workers Free gives 100,000 requests per UTC day, shared by every Worker and every Pages
Function on the account, and the day resets at 00:00 UTC. Past it, every Function route
answers Cloudflare 1027 and Pages serves the static 404 instead. So the number that matters
is invocations per UTC day, and the only honest way to quote it is to read it back.

Three things this prints:
  totals      Pages Function invocations per UTC day, for the days named
  pace        today's invocations against the same hours of the comparison day, which is the
              before/after of a routing change once the change has been live for those hours
  ceiling     today's total divided by the share of the comparison day's requests that had
              arrived by the same hour - a projection, labelled as one
and, with --tail, the path mix from a captured `wrangler pages deployment tail` log, which is
the only place a path is visible: the analytics dataset has no path dimension.

usage: quota_report.py [--account ID] [--project mye-med] [--compare 2026-12-14]
                       [--today 2026-12-15] [--tail FILE]
Needs CLOUDFLARE_API_TOKEN in the environment.
"""
import argparse, collections, datetime, json, os, re, sys, urllib.request

GQL = 'https://api.cloudflare.com/client/v4/graphql'

def gql(token, query):
    body = json.dumps({'query': query}).encode()
    req = urllib.request.Request(GQL, data=body, method='POST',
                                 headers={'authorization': 'Bearer ' + token,
                                          'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=45) as r:
        j = json.load(r)
    if j.get('errors'):
        raise SystemExit('GraphQL error: %s' % json.dumps(j['errors'])[:400])
    return j['data']['viewer']['accounts'][0]

def buckets(acct, day):
    """15-minute buckets of Pages Function invocations for one UTC day."""
    q = ('{viewer{accounts(filter:{accountTag:"%s"}){'
         'pagesFunctionsInvocationsAdaptiveGroups('
         'filter:{date_geq:"%s",date_leq:"%s"},limit:1000,orderBy:[datetimeFifteenMinutes_ASC])'
         '{sum{requests} dimensions{datetimeFifteenMinutes}}}}}' % (acct, day, day))
    rows = gql(os.environ['CLOUDFLARE_API_TOKEN'], q)['pagesFunctionsInvocationsAdaptiveGroups']
    out = []
    for r in rows:
        t = datetime.datetime.strptime(r['dimensions']['datetimeFifteenMinutes'], '%Y-%m-%dT%H:%M:%SZ')
        out.append((t, r['sum']['requests']))
    return out

def cumulative(rows):
    c, out = 0, []
    for t, n in sorted(rows):
        c += n
        out.append((t, n, c))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--account', default=os.environ.get('CLOUDFLARE_ACCOUNT_ID', ''))
    ap.add_argument('--today', default=datetime.datetime.utcnow().strftime('%Y-%m-%d'))
    ap.add_argument('--compare', default=None, help='UTC day to compare against')
    ap.add_argument('--tail', default=None, help='captured wrangler pages deployment tail log')
    a = ap.parse_args()
    if not a.account:
        raise SystemExit('no account id (--account or CLOUDFLARE_ACCOUNT_ID)')
    tok = os.environ.get('CLOUDFLARE_API_TOKEN')
    if not tok:
        raise SystemExit('no CLOUDFLARE_API_TOKEN')

    days = [d for d in [a.compare, a.today] if d]
    data = {}
    for d in days:
        rows = buckets(a.account, d)
        data[d] = cumulative(rows)
        print('%s  %6d invocations in %d buckets' % (d, sum(n for _, n in rows), len(rows)))

    if a.compare and a.today:
        cur = data[a.today]
        if not cur:
            print('\ntoday has no invocations yet (quota exhausted or the day just started)')
        else:
            last_hour = cur[-1][0].hour
            yest = data[a.compare]
            yest_upto = sum(n for t, n, _ in yest if t.hour <= last_hour)
            yest_total = sum(n for _, n, _ in yest)
            today_total = cur[-1][2]
            def by_hour(rows):
                h = collections.Counter()
                for t, n, _ in rows:
                    h[t.hour] += n
                return h
            ht, hy = by_hour(cur), by_hour(yest)
            print('\nhour-for-hour, %s against %s:' % (a.today, a.compare))
            for h in sorted(ht):
                same = hy.get(h, 0)
                pct = ('   -' if not same else '%+4d%%' % round(100.0 * (ht[h] - same) / same))
                print('  %02d:00Z  today %6d   %s %6d   %s' % (h, ht[h], a.compare, same, pct))
            if yest_total and yest_upto:
                share = yest_upto / float(yest_total)
                print('\nby %02d:%02dZ, %s had received %.1f%% of its day'
                      % (last_hour, cur[-1][0].minute, a.compare, 100 * share))
                print('projected ceiling for %s: %d invocations (projection, not a measurement)'
                      % (a.today, int(today_total / share)))
                print('cap: 100000 per UTC day')

    if a.tail:
        counts = collections.Counter()
        total = 0
        with open(a.tail, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = re.search(r'"(?:url|path)"\s*:\s*"([^"]+)"', line) or \
                    re.search(r'(/[A-Za-z0-9._~%/-]*)', line)
                if not m:
                    continue
                p = m.group(1)
                if p.startswith('http'):
                    p = '/' + p.split('://', 1)[1].split('/', 1)[-1]
                seg = '/' + p.strip('/').split('/')[0]
                counts[seg or '/'] += 1
                total += 1
        print('\ntail: %d requests' % total)
        for seg, n in counts.most_common(25):
            print('  %-28s %5d  %5.1f%%' % (seg, n, 100.0 * n / total if total else 0))
    return 0

if __name__ == '__main__':
    sys.exit(main())
