#!/usr/bin/env python3
"""Tests for verify_manifest_hashes.py. Each one fails when the rule it guards is broken.

    python3 tools/deploy/test_verify_manifest_hashes.py

Keys are generated per run and the pins are passed through the same environment variables the
script reads, so the test never needs the real release keys and never touches them.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, 'verify_manifest_hashes.py')

GEN = r'''
const c = require('crypto'), fs = require('fs');
const dir = process.argv[1], manifest = process.argv[2];
const ed = c.generateKeyPairSync('ed25519');
const rsa = c.generateKeyPairSync('rsa', { modulusLength: 3072 });
const data = fs.readFileSync(manifest);
const spki = k => c.createHash('sha256').update(k.export({ type: 'spki', format: 'der' })).digest('hex');
fs.writeFileSync(dir + '/version.json.pub', ed.publicKey.export({ type: 'spki', format: 'pem' }));
fs.writeFileSync(dir + '/version.json.sig', c.sign(null, data, ed.privateKey).toString('base64'));
fs.writeFileSync(dir + '/version.json.rsa.pub', rsa.publicKey.export({ type: 'spki', format: 'pem' }));
fs.writeFileSync(dir + '/version.json.rsa.sig', c.sign('sha256', data, rsa.privateKey).toString('base64'));
console.log(JSON.stringify({ ed: spki(ed.publicKey), rsa: spki(rsa.publicKey) }));
'''

GOOD = {
    'version': '9.0.86',
    'versionCode': 103,
    'versionName': '9.0.86',
    'apk': 'https://mye-med.pages.dev/apk/mye-med-android-9.0.86.apk',
    'apkSha256': 'a' * 64,
    'exe': 'https://mye-med.pages.dev/exe/MYE_N-windows-setup.exe',
    'winSha256': 'b' * 64,
    'winver': '9.0.86',
    'winsize': 121426031,
    'winmd5': 'c' * 32,
    'winsha512': 'd' * 128,
}


def build(fields=None, gen=True):
    d = tempfile.mkdtemp(prefix='manifest-')
    with open(os.path.join(d, 'version.json'), 'w', encoding='utf-8') as f:
        json.dump(fields if fields is not None else GOOD, f)
    pins = None
    if gen:
        r = subprocess.run(['node', '-e', GEN, d, os.path.join(d, 'version.json')],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit('keygen failed: ' + r.stderr[:300])
        pins = json.loads(r.stdout)
    return d, pins


def run(tree, pins):
    env = dict(os.environ)
    if pins:
        env['MYE_EXPECT_ED_PIN'] = pins['ed']
        env['MYE_EXPECT_RSA_PIN'] = pins['rsa']
    r = subprocess.run([sys.executable, CHECK, tree], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def valid_tree_passes():
    d, pins = build()
    code, out = run(d, pins)
    assert code == 0, (code, out)
    assert '11 fields checked' in out, out
    assert '2 keys compared' in out, out
    assert '2 signatures verified' in out, out
    assert 'signing material, not the' in out, out


@case
def tampered_manifest_fails_the_signature():
    d, pins = build()
    p = os.path.join(d, 'version.json')
    data = open(p, 'rb').read().replace(b'9.0.86', b'9.0.87', 1)
    open(p, 'wb').write(data)
    code, out = run(d, pins)
    assert code == 1, (code, out)
    assert 'does not verify' in out, out


@case
def a_key_that_is_not_the_pinned_one_is_refused():
    d, pins = build()
    d2, pins2 = build()
    shutil.copy(os.path.join(d2, 'version.json.pub'), os.path.join(d, 'version.json.pub'))
    code, out = run(d, pins)  # pins of the first key, pub of the second
    assert code == 2, (code, out)
    assert 'not the pinned one' in out, out


@case
def a_missing_documented_field_is_refused():
    fields = dict(GOOD)
    del fields['apkSha256']
    d, pins = build(fields)
    code, out = run(d, pins)
    assert code == 2, (code, out)
    assert 'apkSha256' in out, out


@case
def a_hash_in_the_wrong_format_is_refused():
    fields = dict(GOOD)
    fields['winSha256'] = 'not-a-hash'
    d, pins = build(fields)
    code, out = run(d, pins)
    assert code == 2, (code, out)
    assert 'winSha256' in out, out


@case
def winsha512_must_be_hex_not_base64():
    fields = dict(GOOD)
    fields['winsha512'] = 'A' * 88  # base64-looking, wrong format for this field
    d, pins = build(fields)
    code, out = run(d, pins)
    assert code == 2, (code, out)
    assert 'winsha512' in out, out


@case
def a_broken_rsa_signature_warns_but_does_not_block():
    d, pins = build()
    p = os.path.join(d, 'version.json.rsa.sig')
    open(p, 'w').write('A' * 512)
    code, out = run(d, pins)
    assert code == 0, (code, out)
    assert 'WARNING' in out and 'RSA' in out, out


@case
def absent_signing_material_is_refused():
    d, pins = build(gen=False)
    code, out = run(d, pins)
    assert code == 2, (code, out)
    assert 'missing' in out, out


@case
def no_version_json_is_refused():
    d = tempfile.mkdtemp(prefix='manifest-')
    code, out = run(d, None)
    assert code == 2, (code, out)
    assert 'version.json is not in the tree' in out, out


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print('ok    ' + fn.__name__)
        except AssertionError as e:
            failed += 1
            print('FAIL  ' + fn.__name__ + '  ' + str(e)[:400])
    print('%d/%d passed' % (len(CASES) - failed, len(CASES)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
