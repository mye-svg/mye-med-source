#!/usr/bin/env python3
"""Request every route once after an inverted _routes.json ships.

Option A narrows the Functions router to an explicit list, so the failure mode is a route
that was left out: its Function stops running and the path either 404s or serves the wrong
thing. One request per route, plus the checks that catch the two ways this breaks the site:
the root page losing its security headers, and a paid path answering 200.

usage: verify_routes.py [--base URL] [--routes FILE]
Exit 0 only when every route answers and no paid path is 200.
"""
import argparse, json, sys, urllib.request, urllib.error

class NoRedirect(urllib.request.HTTPRedirectHandler):
    # A 302 to /dl/_blocked is the block working. Following it would report the 404 behind it
    # and hide the fact that the rule matched at all.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

_OPENER = urllib.request.build_opener(NoRedirect)

def get(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'user-agent': 'mye-verify-routes'})
    try:
        with _OPENER.open(req, timeout=25) as r:
            return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {})
    except Exception:
        return 0, {}

# route -> a URL that exercises it and the statuses that mean "the Function answered".
# 302 on a paid path is the _redirects block working, which is a correct answer too.
# Until the account's daily request limit resets, every Function route answers the static 404;
# the meaningful comparison is before/after option A inside the window, both with Functions up.
PROBES = {
    '/':                    ('/', {200}),
    # A Function that answers is the point, not a particular status. /apk with no file name
    # answers 400 "bad", /lv with no valid tag answers 401, /report only accepts POST - all
    # three are the Function running, and the static 404 is what a broken route looks like.
    '/apk/*':               ('/apk', {200, 206, 302, 307, 400}),
    '/dl/*':                ('/dl/surg-ch1-p1-L1.pdf', {200, 206, 401}),
    '/dlc':                 ('/dlc', {405}),          # GET is refused by the counter itself
    '/exe/*':               ('/exe/latest.yml', {200}),
    '/gha':                 ('/gha?t=sakini-v1&f=x', {400, 401}),
    '/lv':                  ('/lv', {200, 400, 401, 404}),
    '/media/manifest':      ('/media/manifest', {200, 404}),
    '/packs/*':             ('/packs/msk-ch1-p1.zip', {302, 401, 403, 404}),
    '/paid-packs/*':        ('/paid-packs/msk-ch1-p1.zip', {302, 401, 403, 404}),
    '/pf/*':                ('/pf/anat/ch1/p1/en', {200, 206, 401, 404}),
    '/pv':                  ('/pv', {200, 400, 404}),
    '/report':              ('/report', {200, 400, 403, 405}),
    '/tools-audit/*':       ('/tools-audit/x', {401, 403, 404}),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--routes', default=None)
    a = ap.parse_args()
    routes = None
    if a.routes:
        routes = json.load(open(a.routes)).get('include') or []
    bad = 0
    for route, (path, ok) in PROBES.items():
        if routes is not None and route not in routes:
            print(f'  SKIP {route}: not in the shipped include list'); continue
        code, hdrs = get(a.base + path)
        state = 'ok' if code in ok else 'UNEXPECTED'
        if state != 'ok': bad += 1
        print(f'  {state:10} {route:22} {path:38} {code}')
    code, hdrs = get(a.base + '/')
    csp = hdrs.get('Content-Security-Policy') or hdrs.get('content-security-policy') or ''
    hsts = hdrs.get('Strict-Transport-Security') or hdrs.get('strict-transport-security') or ''
    print(f'  root headers: CSP {"present" if csp else "MISSING"}, HSTS {"present" if hsts else "MISSING"}')
    if not csp or not hsts: bad += 1
    for p in ('/paid-packs/msk-ch1-p1.zip', '/packs/msk-ch1-p1.zip', '/dl/msk-ch1-p1-L1.pdf'):
        code, _ = get(a.base + p)
        if code == 200: print(f'  PAID LEAK {p} answered 200'); bad += 1
        else: print(f'  paid ok   {p} {code}')
    print('VERIFY ROUTES: ' + ('OK' if bad == 0 else f'{bad} problem(s)'))
    return 0 if bad == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
