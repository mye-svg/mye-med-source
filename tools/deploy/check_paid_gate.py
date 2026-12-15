#!/usr/bin/env python3
"""After any publish: a paid path must refuse an anonymous caller.

On 15 Dec 2026 a hand-built manifest deployment shipped with no Functions bundle at all and
reported success: /dl/msk-ch1-p1-L1.pdf answered 200 with the paid PDF, "/" answered 500 and
/gha and /pf answered 404. A paywall that disappears quietly is the worst failure this product
has, and it is one request to detect.

This asks the live site for paid paths with no cookie and no token. It passes only when every
one of them refuses, and it reads the body rather than trusting the status: a 200 that carries
a PDF, or a redirect that ends in one, is a leak.

Standalone on purpose, so any lane can run it after any publish, whatever tool published:
  tools/deploy/check_paid_gate.py                      # production
  tools/deploy/check_paid_gate.py --base https://<preview>.pages.dev
Exit 0 refused, 35 leaked or unreachable.
"""
import argparse, sys, urllib.error, urllib.request

PATHS = ['/dl/msk-ch1-p1-L1.pdf', '/paid-packs/msk-ch1-p1.zip', '/packs/index/msk.json']
OK = {401, 402, 403, 302, 303, 307, 308}

def fetch(url, follow):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={'user-agent': 'mye-paid-gate/1.0'})
    try:
        r = op.open(req, timeout=30)
        return r.status, dict(r.headers), r.read(2048)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read(2048)
    except Exception as e:
        return 0, {}, str(e).encode()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--path', action='append', default=[])
    a = ap.parse_args()
    paths = a.path or PATHS
    bad = []
    for p in paths:
        url = a.base.rstrip('/') + p + '?cb=paidgate'
        st, hdr, body = fetch(url, follow=False)
        if st == 0:
            bad.append('%s unreachable (%s)' % (p, body[:80].decode('utf-8', 'replace')))
            print('  FAIL  %-32s unreachable' % p)
            continue
        if st == 200:
            kind = 'PDF' if body[:5] == b'%PDF-' else (hdr.get('content-type') or 'unknown')
            bad.append('%s answered 200 (%s)' % (p, kind))
            print('  LEAK  %-32s 200 with %s' % (p, kind))
            continue
        if st in (301, 302, 303, 307, 308):
            loc = hdr.get('location') or ''
            st2, hdr2, body2 = fetch(loc if loc.startswith('http') else a.base.rstrip('/') + loc, follow=True)
            if st2 == 200 and body2[:5] == b'%PDF-':
                bad.append('%s redirected to a PDF at %s' % (p, loc))
                print('  LEAK  %-32s redirects to a PDF (%s)' % (p, loc))
            else:
                print('  ok    %-32s refuses (%d -> %d)' % (p, st, st2))
            continue
        if st in OK:
            print('  ok    %-32s refuses (%d)' % (p, st))
            continue
        bad.append('%s answered %d' % (p, st))
        print('  FAIL  %-32s %d' % (p, st))
    if bad:
        print('PAID GATE FAILED: ' + '; '.join(bad))
        return 35
    print('PAID GATE OK: %d paid path(s) refuse an anonymous caller' % len(paths))
    return 0

if __name__ == '__main__':
    sys.exit(main())
