#!/usr/bin/env python3
"""Write the static snapshot the app reads instead of calling Workers on every cold open.

Four Workers requests per cold open (bot /config.json, bot /ping, bot /pay/config, auth
/api/pay/public) is what puts a 100,000-a-day ceiling within reach of 25,000 opens. Three of
the four carry data that is identical for every visitor and changes rarely, so it belongs in a
file Pages can serve from cache with stale-while-revalidate, not in a function.

  tools/deploy/gen_remote_config.py --tree /tmp/d_drama

Writes <tree>/remote-config.json. Fails soft: a source that cannot be reached keeps the value
the previous snapshot carried, so a bad minute at the bot never blanks the app's paid list.
"""
import argparse, json, os, sys, urllib.request, datetime

SOURCES = {
    'bot': 'https://medmaster-bot.mye-med.workers.dev/config.json',
    'pay': 'https://medmaster-bot.mye-med.workers.dev/pay/config',
    'auth': 'https://mye-med-auth.mye-med.workers.dev/api/pay/public',
}

def get(url, timeout=8):
    req = urllib.request.Request(url, headers={'user-agent': 'mye-med-deploy'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    out = os.path.join(a.tree, 'remote-config.json')
    prev = {}
    if os.path.isfile(out):
        try:
            prev = json.load(open(out, encoding='utf-8'))
        except Exception:
            prev = {}
    got, failed = {}, []
    prev_fail = prev.get('_fail') or {}
    fail_counts = {}
    for name, url in SOURCES.items():
        try:
            got[name] = get(url)
            fail_counts[name] = 0
        except Exception as e:
            failed.append('%s (%s)' % (name, type(e).__name__))
            fail_counts[name] = int(prev_fail.get(name) or 0) + 1
    # A source that has been unreachable across two deploys is not "stale but fine": the snapshot
    # is then a lie about the live state, so the deploy refuses instead of shipping it silently.
    stuck = [n for n, c in fail_counts.items() if c >= 2]
    if stuck:
        print('REMOTE CONFIG REFUSED: unreachable on two deploys in a row: %s (previous snapshot kept, '
              'nothing shipped)' % ', '.join(stuck))
        return 3
    snap = {
        'ts': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        '_fail': fail_counts,
        'bc': (got.get('bot') or {}).get('bc', prev.get('bc')),
        'banner': (got.get('bot') or {}).get('banner', prev.get('banner')),
        'toggles': (got.get('bot') or {}).get('toggles', prev.get('toggles')),
        'links': (got.get('bot') or {}).get('links', prev.get('links')),
        'ext': (got.get('bot') or {}).get('ext', prev.get('ext')),
        'paid': (got.get('pay') or {}).get('paid', prev.get('paid', [])),
        'plans': (got.get('pay') or {}).get('plans', prev.get('plans')),
        'note': (got.get('pay') or {}).get('note', prev.get('note', '')),
        'wallet': (got.get('auth') or {}).get('wallet') or (got.get('pay') or {}).get('wallet') or prev.get('wallet', ''),
        'instapay': (got.get('auth') or {}).get('instapay') or (got.get('pay') or {}).get('instapay') or prev.get('instapay', ''),
    }
    # An empty paid list is a real state (nothing is paid right now), so only an unreachable
    # source with nothing to fall back on refuses the write.
    if len(failed) == len(SOURCES) and not prev:
        print('REMOTE CONFIG REFUSED: every source failed and there is no previous snapshot')
        return 2
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('remote-config.json: %d paid section(s), plans=%s, wallet=%s%s'
          % (len(snap['paid'] or []), 'yes' if snap['plans'] else 'no', 'yes' if snap['wallet'] else 'no',
             ('  UNREACHED: ' + ', '.join(failed)) if failed else ''))
    return 0

if __name__ == '__main__':
    sys.exit(main())
