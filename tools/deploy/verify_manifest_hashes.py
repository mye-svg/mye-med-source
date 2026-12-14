#!/usr/bin/env python3
"""Check the release signing material of a deploy tree before it ships.

What this verifies, and where each part is written down (`docs/RELEASE-KEYS.md`):

* `version.json` parses, and carries the fields the manifest is documented to carry: the version
  fields, the `apk` and `exe` the clients download, and the hashes they check (`apkSha256`,
  `winSha256`, `winsha512`, `winmd5`, `winsize`). Rule 3 also fixes the format: `winsha512` is hex in
  `version.json` while `sha512` in `latest.yml` is base64, so the two are never copied into each other.
* `version.json.pub` is the Ed25519 key the app pins, `version.json.rsa.pub` is the RSA-3072 key the
  site pins, compared by SPKI sha256 fingerprint.
* `version.json.sig` verifies over the exact bytes of `version.json` under that Ed25519 key. A bad
  signature means the client treats the manifest as unsigned, so it stops the deploy.
* `version.json.rsa.sig` is checked too, but a failure there is a warning rather than a refusal:
  `docs/RELEASE-RESIGN.md` records the RSA pair as inconsistent and notes the app never reads it.

What this does NOT verify, said here so nobody assumes otherwise: it does not check the contents of
the deploy. It does not download the exe or the apk and compare them to `winSha256` / `apkSha256`
(that is `scripts/verify-release.mjs`, run against the published site), and no manifest in the tree
records a hash per file, so "the manifest's hashes match the files" is a rule that does not exist yet.
Writing it here is what stops the next person believing this gate covers it.

Exit codes:
  0  the signing material is intact
  1  the Ed25519 manifest signature does not verify
  2  a documented field is missing or malformed, a key is not the pinned one, or material is absent
  3  nothing was compared or verified, so the check proves nothing

    tools/deploy/verify_manifest_hashes.py [tree]
"""
import json
import os
import re
import subprocess
import sys

ED_PIN = '209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7'
RSA_PIN = '27df86af73ebd9a0ac1f674814212d07773d9668e6d419b9fab59154c80d6159'
HERE = os.path.dirname(os.path.abspath(__file__))

# Field, why it is required, and the shape it must have.
REQUIRED = [
    ('version', 'the manifest version the clients print', None),
    ('versionCode', 'the Android versionCode', 'int'),
    ('versionName', 'the Android versionName', None),
    ('apk', 'the APK download the manifest names', None),
    ('apkSha256', 'the hash the APK is checked against', 'sha256'),
    ('exe', 'the Windows download the manifest names', None),
    ('winSha256', 'the hash the Windows build is checked against', 'sha256'),
    ('winver', 'the Windows version the self-update compares', None),
    ('winsize', 'the Windows size the self-update verifies', 'int'),
    ('winmd5', 'the Windows md5 the self-update verifies', 'md5'),
    ('winsha512', 'hex here, base64 in latest.yml (RELEASE-KEYS rule 3)', 'sha512'),
]
FORMATS = {
    'sha256': (re.compile(r'^[0-9a-f]{64}$', re.I), '64 hex characters'),
    'sha512': (re.compile(r'^[0-9a-f]{128}$', re.I), '128 hex characters'),
    'md5': (re.compile(r'^[0-9a-f]{32}$', re.I), '32 hex characters'),
}


def check_fields(tree):
    path = os.path.join(tree, 'version.json')
    if not os.path.isfile(path):
        return None, ['version.json is not in the tree']
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        return None, ['version.json is not readable JSON (%s)' % e]
    if not isinstance(data, dict):
        return None, ['version.json is not an object']
    problems = []
    for field, why, shape in REQUIRED:
        if field not in data or data[field] in (None, ''):
            problems.append('version.json has no %s (%s)' % (field, why))
            continue
        if shape == 'int':
            try:
                int(data[field])
            except (TypeError, ValueError):
                problems.append('version.json %s is not a number' % field)
        elif shape in FORMATS:
            pattern, what = FORMATS[shape]
            if not pattern.match(str(data[field])):
                problems.append('version.json %s is not %s' % (field, what))
    return data, problems


def check_crypto(tree, ed_pin, rsa_pin):
    js = os.path.join(HERE, 'manifest_crypto.js')
    if not os.path.isfile(js):
        return None, ['manifest_crypto.js is missing, so no signature can be verified']
    try:
        r = subprocess.run(['node', js, tree, ed_pin, rsa_pin], capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        return None, ['node is not available, so no signature can be verified']
    except subprocess.TimeoutExpired:
        return None, ['manifest_crypto.js timed out']
    if r.returncode != 0:
        return None, ['manifest_crypto.js failed: %s' % (r.stderr or r.stdout)[:200]]
    try:
        return json.loads(r.stdout), []
    except Exception as e:
        return None, ['manifest_crypto.js printed no JSON (%s)' % e]


def main(argv):
    tree = argv[1] if len(argv) > 1 else '.'
    ed_pin = os.environ.get('MYE_EXPECT_ED_PIN', ED_PIN)
    rsa_pin = os.environ.get('MYE_EXPECT_RSA_PIN', RSA_PIN)

    data, problems = check_fields(tree)
    if data is None:
        for p in problems:
            print('MANIFEST FAILED: ' + p)
        return 2

    fields_checked = len(REQUIRED)
    crypto, crypto_problems = check_crypto(tree, ed_pin, rsa_pin)
    problems.extend(crypto_problems)
    if crypto:
        problems.extend(crypto.get('errors') or [])

    keys_compared = 0
    sigs_verified = 0
    ed_ok = False
    if crypto:
        for kind, label in (('ed', 'Ed25519'), ('rsa', 'RSA-3072')):
            r = crypto.get(kind) or {}
            if r.get('spki'):
                keys_compared += 1
                if not r.get('pin_ok'):
                    problems.append('%s key is not the pinned one (tree %s, pin %s)'
                                    % (label, (r.get('spki') or '?')[:12], (r.get('pin') or '?')[:12]))
                else:
                    if r.get('sig_ok'):
                        sigs_verified += 1
                        print('%s: key pinned, signature verifies over version.json (%s signature, %s bytes%s)'
                              % (label, 'base64' if r.get('sig_decoded') else 'raw',
                                 r.get('sig_len'), ', %s-bit key' % r['bits'] if r.get('bits') else ''))
                        if kind == 'ed':
                            ed_ok = True
                    elif kind == 'ed':
                        problems.append('version.json.sig does not verify under the pinned Ed25519 key')
                    else:
                        print('WARNING: the RSA signature does not verify. docs/RELEASE-RESIGN.md records '
                              'this pair as inconsistent and says the app never reads it, so it does not '
                              'block the deploy.')

    for p in problems:
        print('MANIFEST FAILED: ' + p)

    print('MANIFEST CHECK: %d fields checked, %d keys compared, %d signatures verified, %d problem(s)'
          % (fields_checked, keys_compared, sigs_verified, len(problems)))

    if keys_compared == 0 and sigs_verified == 0:
        print('MANIFEST CHECK: FAILED - nothing was compared and no signature was verified, so this '
              'proves nothing about the release.')
    if any('does not verify' in p for p in problems):
        return 1
    if problems:
        return 2
    if sigs_verified == 0:
        return 3
    print('MANIFEST CHECK: OK - signing material is intact. This checks the signing material, not the '
          'contents of the deploy.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
