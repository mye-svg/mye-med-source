#!/usr/bin/env python3
"""Walk the whole paid chain, one measured step at a time, and put it back exactly as it was.

Written to be run the moment there is a panel session, so one six-digit code buys a finished
test instead of a queue of steps. Every step prints what it sent and what came back, and the
script refuses to call a step done on anything but the value it expected.

The save test is the first two steps and it is the reason this exists: on 5 Dec a panel save
failed silently (the whole object was posted and `paid` was rejected per field) and on 14 Dec
the write failed with 10048 (the KV namespace was over its 1,000 writes a day). Both looked
like success in the panel. The only proof is the read-back.

usage:
  pay_chain_check.py --panel-cookie /tmp/ptok.txt --student-token /tmp/stok.txt \
                     --section modules:anat --part msk/ch1/p1 --dl-name msk-ch1-p1.pdf [--apply]

Without --apply it only reads: it prints the baseline and the plan, and changes nothing.
With --apply it switches the section on, walks the chain, and ALWAYS restores the baseline -
on success, on failure, and on an exception. A paid path left half-wired is worse than one
that was never switched on.
"""
import argparse, json, sys, urllib.error, urllib.request

def call(base, path, method='GET', body=None, headers=None, timeout=40):
    h = {'accept': 'application/json', 'user-agent': 'mye-pay-chain'}
    if body is not None:
        h['content-type'] = 'application/json'
    if headers:
        h.update(headers)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, dict(r.headers), raw
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()
    except Exception as e:
        return 0, {}, str(e).encode()

def jget(raw):
    try:
        return json.loads(raw.decode() or '{}')
    except Exception:
        return {}

class Run:
    def __init__(self, base, cookie, token):
        self.base, self.cookie, self.token = base, cookie, token
        self.fails = []
    def panel(self, path, method='GET', body=None):
        return call(self.base, path, method, body, {'cookie': 'ptok=' + self.cookie})
    def student(self, path, method='GET', body=None):
        return call(self.base, path, method, body, {'authorization': 'Bearer ' + self.token})
    def public(self, path, method='GET', body=None):
        return call(self.base, path, method, body)
    def step(self, name, ok, detail):
        print(('  PASS  ' if ok else '  FAIL  ') + name + '  ' + detail)
        if not ok:
            self.fails.append(name)
        return ok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://medmaster-bot.mye-med.workers.dev')
    ap.add_argument('--site', default='https://mye-med.pages.dev')
    ap.add_argument('--panel-cookie', required=True, help='file holding the ptok value')
    ap.add_argument('--student-token', required=True, help='file holding the student bearer token')
    ap.add_argument('--section', default='modules:anat', help='a paid key the panel accepts')
    ap.add_argument('--part', default='msk/ch1/p1', help='a paid part for the /pf probe')
    ap.add_argument('--dl-name', default='msk-ch1-p1.pdf', help='a paid /dl name')
    ap.add_argument('--expect-wallet', default='01554979577')
    ap.add_argument('--student-email', default='', help='the test account address, needed to undo the entitlement')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    cookie = open(a.panel_cookie).read().strip()
    token = open(a.student_token).read().strip()
    r = Run(a.base, cookie, token)

    print('STEP 0  read the baseline')
    st, _, raw = r.panel('/admin/api/pay/state')
    j = jget(raw)
    if not r.step('panel session', st == 200 and j.get('ok'), 'status %s' % st):
        print('  the panel cookie is not a session; nothing else can run'); return 2
    baseline = list(j.get('cfg', {}).get('paid') or [])
    print('  paid before: %s' % (baseline or '[]'))
    print('  wallet in the store: %r' % (j.get('cfg', {}).get('wallet'),))
    if a.section in baseline:
        print('  %s is ALREADY on; pick a section that is off so the change is provable' % a.section)
        return 2
    if not a.apply:
        print('\nread-only run: would switch on %s, walk the chain, then restore %s'
              % (a.section, baseline or '[]'))
        return 0

    code_id = ''
    want = baseline + [a.section]
    try:
        print('\nSTEP 1  switch %s on through the panel API' % a.section)
        st, _, raw = r.panel('/admin/api/pay/cfg', 'POST', {'paid': want})
        j = jget(raw)
        r.step('save accepted', st == 200 and j.get('ok'), 'status %s rejected=%s' % (st, j.get('rejected')))

        print('\nSTEP 2  read it back (the save is only real if this shows it)')
        st, _, raw = r.panel('/admin/api/pay/state')
        j = jget(raw)
        got = list(j.get('cfg', {}).get('paid') or [])
        r.step('read-back', a.section in got, 'paid now %s' % got)

        print('\nSTEP 3  what the public config hands a signed-in student')
        st, _, raw = r.student('/pay/config')
        j = jget(raw)
        r.step('wallet', j.get('wallet') == a.expect_wallet, 'wallet %r' % j.get('wallet'))
        r.step('section visible', a.section in (j.get('paid') or []), 'paid %s' % j.get('paid'))

        print('\nSTEP 4  one code per payment')
        st, _, raw = r.panel('/admin/api/pay/gen', 'POST', {'plan': 'month', 'count': 1, 'note': 'chain test'})
        j = jget(raw)
        codes = j.get('codes') or []
        r.step('one code', st == 200 and len(codes) == 1, 'codes %d' % len(codes))
        if not codes:
            raise SystemExit(3)
        code = codes[0]['code']
        code_id = codes[0].get('id', '')

        print('\nSTEP 5  a student redeems it')
        st, _, raw = r.student('/pay/redeem', 'POST', {'code': code})
        j = jget(raw)
        r.step('redeem', st == 200 and j.get('ok'), 'status %s %s' % (st, str(j)[:120]))

        print('\nSTEP 6  the entitlement is written')
        st, _, raw = r.student('/pay/me')
        j = jget(raw)
        r.step('entitled', j.get('active') is True, 'active %r until %r' % (j.get('active'), j.get('until')))

        print('\nSTEP 7  the paid part opens for that student through /pf')
        st, hdr, _ = call(a.site, '/pf/%s/ar' % a.part, headers={'authorization': 'Bearer ' + token})
        r.step('pf with token', st == 200, 'status %s' % st)
        st2, _, _ = call(a.site, '/pf/%s/ar' % a.part)
        r.step('pf without token', st2 in (401, 403), 'status %s' % st2)

        print('\nSTEP 8  and through /dl')
        st, _, _ = call(a.site, '/dl/%s' % a.dl_name, headers={'authorization': 'Bearer ' + token})
        r.step('dl with token', st in (200, 206), 'status %s' % st)
        st2, _, _ = call(a.site, '/dl/%s' % a.dl_name)
        r.step('dl without token', st2 in (302, 401, 403), 'status %s' % st2)
    finally:
        print('\nRESTORE 1/3  the paid list goes back exactly as it was: %s' % (baseline or '[]'))
        st, _, raw = r.panel('/admin/api/pay/cfg', 'POST', {'paid': baseline})
        st2, _, raw2 = r.panel('/admin/api/pay/state')
        back = list(jget(raw2).get('cfg', {}).get('paid') or [])
        r.step('paid list restored', back == baseline, 'paid now %s' % back)

        print('\nRESTORE 2/3  the entitlement this run wrote is removed, not left behind')
        if not a.student_email:
            print('  SKIP  no --student-email given: the entitlement CANNOT be undone by this run')
            r.fails.append('entitlement not undone')
        else:
            st, _, raw = r.panel('/admin/api/pay/cancel-sub', 'POST', {'email': a.student_email})
            r.step('cancel-sub', st == 200 and jget(raw).get('ok'), 'status %s' % st)
            st, _, raw = r.panel('/admin/api/pay/lookup?email=' + a.student_email)
            j = jget(raw)
            r.step('lookup shows nothing active', j.get('active') is False,
                   'active %r until %r' % (j.get('active'), j.get('until')))
            try:
                st, _, raw = r.panel('/admin/api/pay/revoke', 'POST', {'id': code_id})
                print('  revoke the used code: status %s (not required for the entitlement, kept for tidiness)' % st)
            except Exception as e:
                print('  revoke the used code failed: %s' % e)

        print('\nRESTORE 3/3  the student is asked directly, through their own token')
        st, _, raw = r.student('/pay/me')
        j = jget(raw)
        r.step('student sees nothing active', j.get('active') is False,
               'active %r until %r' % (j.get('active'), j.get('until')))

    print('\n%s' % ('CHAIN PASSED' if not r.fails else 'CHAIN FAILED at: ' + ', '.join(r.fails)))
    return 0 if not r.fails else 1

if __name__ == '__main__':
    sys.exit(main())
