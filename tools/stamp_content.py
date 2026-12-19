#!/usr/bin/env python3
"""The one writer of version.json's non-release fields. It signs what it writes.

version.json has exactly one writer, and this is it. Before this existed the stamp was
bumped by a throwaway script written per deploy in /tmp, with the value hard-coded, doing a
json.dump over the file and nothing else - never committed, never signed. That is how the
site came to serve a version.json written at 19 Dec 00:26 beside an Ed25519 signature from
17 Dec 21:44: the file moved and the signature did not.

What it will not do:
  * touch the release fields. version/apk/versionCode/apkSha256 belong to
    tools/deploy/release_android.py, which computes them from the package itself. This tool
    refuses to run if any of them would change.
  * leave a written file unsigned. If signing fails it restores every file it touched to
    the bytes it found and exits non-zero.

    tools/stamp_content.py --tree DIR --content 2026-12-10.143 [--swcache mye-med-v637] \
        [--note EN TEXT] [--webver 9.0.93] [--apply]

Without --apply it prints the field-by-field difference and changes nothing.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'deploy'))
import manifest_sign  # noqa: E402

RELEASE_FIELDS = ('version', 'versionName', 'androidver', 'exe', 'winver', 'versionCode',
                  'apk', 'apkSha256', 'winSha256', 'size', 'md5', 'winsize', 'winmd5',
                  'contentZip', 'contentSha256', 'winsha512', 'built')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--content', help='the content stamp, e.g. 2026-12-10.143')
    ap.add_argument('--swcache', help='service-worker cache name, e.g. mye-med-v637')
    ap.add_argument('--webver', help='web version literal source, e.g. 9.0.93')
    ap.add_argument('--note', help='version_note, appended as "| <text>" if it is not already there')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    vj = os.path.join(a.tree, manifest_sign.VJ)
    raw_before = open(vj, 'rb').read()
    j = json.loads(raw_before)
    before = dict(j)

    if a.content:
        j['content'] = a.content
    if a.swcache:
        j['swcache'] = a.swcache
    if a.webver:
        j['webver'] = a.webver
    if a.note and a.note not in (j.get('version_note') or ''):
        j['version_note'] = ((j.get('version_note') or '') + ' | ' + a.note).strip(' |')

    changed = {k: (before.get(k), j.get(k)) for k in j if before.get(k) != j.get(k)}
    if not changed:
        print('NOTHING TO WRITE: no field would change')
        return 0
    for k, (b, n) in changed.items():
        if k in RELEASE_FIELDS:
            print('REFUSED: %s is a release field (%r -> %r); that belongs to release_android.py'
                  % (k, b, n))
            return 22
        print('  %-14s %r -> %r' % (k, b, n))

    # Same serialisation the file already uses, so the diff is the fields and nothing else.
    text = json.dumps(j, ensure_ascii=False, indent=1)
    if not text.endswith('\n'):
        text += '\n'
    if not a.apply:
        print('DRY RUN: would write %d bytes and re-sign both pairs' % len(text.encode()))
        return 0

    # Snapshot everything signing will touch, so a failure can put it all back.
    snapshot = {}
    for name in manifest_sign.FILES:
        p = os.path.join(a.tree, name)
        snapshot[name] = open(p, 'rb').read() if os.path.exists(p) else None
    try:
        open(vj, 'wb').write(text.encode())
        res = manifest_sign.sign_version_json(a.tree)
    except Exception as e:
        for name, data in snapshot.items():
            p = os.path.join(a.tree, name)
            if data is None:
                if os.path.exists(p):
                    os.remove(p)
            else:
                open(p, 'wb').write(data)
        print('SIGNING FAILED, EVERYTHING RESTORED: %s' % e)
        print('  version.json is back to %d bytes, sha256 %s' % (len(raw_before), __import__('hashlib').sha256(raw_before).hexdigest()[:16]))
        return 27
    print('WROTE and SIGNED: version.json %d bytes' % res['version_bytes'])
    print('  ed25519  %s  spki %s' % ('verifies' if res['ed25519_ok'] else 'FAILS', (res['ed25519_spki'] or '')[:16]))
    print('  rsa3072  %s  spki %s' % ('verifies' if res['rsa_ok'] else 'FAILS', (res['rsa_spki'] or '')[:16]))
    return 0 if (res['ed25519_ok'] and res['rsa_ok']) else 27


if __name__ == '__main__':
    sys.exit(main())
