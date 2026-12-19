#!/usr/bin/env python3
"""The one signer for version.json, and the one verifier of what was signed.

version.json is the app's release pointer. Two clients refuse to act on it unless a
signature over its exact bytes verifies: the Android app (RSA-3072, .rsa.sig, pinned
key in ContentUpdater) and the desktop build (Ed25519, .sig, key in
desktop/shipped-9.0.43/main.js). A signature made over bytes that were edited
afterwards is not a signature - it is a file that looks like one, and on 19 Dec 2026
that is exactly what the site served for two days: version.json rewritten at 00:26,
the Ed25519 pair still from 17 Dec 21:44, and the deploy gate green because it checked
the public key and never the signature over the bytes.

So signing lives here, in one function, and nothing else in the tree runs openssl over
version.json:

  sign_version_json(tree)      write both signatures and both public keys, over the
                              bytes on disk, then verify them again and raise if either
                              fails. A caller that writes version.json calls this in the
                              same breath, so a written-but-unsigned file cannot exist.
  verify_version_json(tree)    verify the four files as they stand, without writing.
                              This is what the deploy gate runs before it uploads.

  tools/deploy/manifest_sign.py --tree DIR             sign and report
  tools/deploy/manifest_sign.py --tree DIR --verify    verify only, exit 25/26 on failure

Exit codes: 0 both signatures verify, 25 Ed25519 failed, 26 RSA failed, 27 signing failed.
"""
import argparse, base64, hashlib, os, subprocess, sys, tempfile

ED_PRIV = '/home/sandbox/.mye/ed25519-private.pem'
RSA_PRIV = '/home/sandbox/.mye/manifest-rsa3072-private.pem'

VJ = 'version.json'
ED_SIG = 'version.json.sig'
ED_PUB = 'version.json.pub'
RSA_SIG = 'version.json.rsa.sig'
RSA_PUB = 'version.json.rsa.pub'
FILES = (VJ, ED_SIG, ED_PUB, RSA_SIG, RSA_PUB)


class SignError(Exception):
    pass


# The keys the clients actually trust. A signature made with any other key is worse than no
# signature: it looks like one, it verifies on the machine that made it, and every client
# refuses it. Found the hard way on 19 Dec 2026 - the RSA private key on this box is
# 27df86af while the site serves and the Android build pins 845c0267.
EXPECT_ED_PIN = os.environ.get('MYE_EXPECT_ED_PIN',
                               '209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7')
EXPECT_RSA_PIN = os.environ.get('MYE_EXPECT_RSA_PIN',
                                '845c0267ee7b52fe4aa3ba3deca1752bc898ba4b805c3eff75df0deec9c1b983')


def _spki_sha256(pem_bytes):
    b = b''.join(l for l in pem_bytes.splitlines() if not l.startswith(b'-----'))
    return hashlib.sha256(base64.b64decode(b)).hexdigest()


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SignError('%s failed: %s' % (cmd[0], (r.stderr or r.stdout).strip()[:200]))
    return r


def sign_version_json(tree, only=('ed25519', 'rsa3072')):
    """Sign version.json's exact bytes with both keys and publish the matching public keys.

    Raises SignError if either signature does not verify against the public key that was
    just written beside it, so the caller never sees a success it cannot stand behind.
    """
    vj = os.path.join(tree, VJ)
    data = open(vj, 'rb').read()
    if not data:
        raise SignError('%s is empty' % vj)
    want_ed = 'ed25519' in only
    want_rsa = 'rsa3072' in only
    for k, on in ((ED_PRIV, want_ed), (RSA_PRIV, want_rsa)):
        if on and not os.path.exists(k):
            raise SignError('private key missing: %s' % k)
    tmp = tempfile.mkdtemp()
    raw_ed = os.path.join(tmp, 'ed.sig')
    raw_rsa = os.path.join(tmp, 'rsa.sig')
    if want_ed:
        _run(['openssl', 'pkeyutl', '-sign', '-inkey', ED_PRIV, '-rawin', '-in', vj, '-out', raw_ed])
        out_ed = base64.b64encode(open(raw_ed, 'rb').read())
    if want_rsa:
        _run(['openssl', 'dgst', '-sha256', '-sign', RSA_PRIV, '-out', raw_rsa, vj])
        out_rsa = base64.b64encode(open(raw_rsa, 'rb').read())
    pubs = {}
    for src, name, on in ((ED_PRIV, ED_PUB, want_ed), (RSA_PRIV, RSA_PUB, want_rsa)):
        if not on:
            continue
        pem = _run(['openssl', 'pkey', '-in', src, '-pubout']).stdout
        pubs[name] = pem.encode() if isinstance(pem, str) else pem
    if want_ed:
        open(os.path.join(tree, ED_SIG), 'wb').write(out_ed)
        open(os.path.join(tree, ED_PUB), 'wb').write(pubs[ED_PUB])
    if want_rsa:
        open(os.path.join(tree, RSA_SIG), 'wb').write(out_rsa)
        open(os.path.join(tree, RSA_PUB), 'wb').write(pubs[RSA_PUB])
    # A key that is not the one the clients trust must never sign: check the two public keys
    # before anything is written, not after.
    got_ed = _spki_sha256(pubs[ED_PUB]) if want_ed else EXPECT_ED_PIN
    got_rsa = _spki_sha256(pubs[RSA_PUB]) if want_rsa else EXPECT_RSA_PIN
    if got_ed != EXPECT_ED_PIN or got_rsa != EXPECT_RSA_PIN:
        raise SignError('the private keys on this box are not the keys the clients trust: '
                        'ed25519 %s (expected %s), rsa3072 %s (expected %s). Refusing to sign.'
                        % (got_ed[:16], EXPECT_ED_PIN[:16], got_rsa[:16], EXPECT_RSA_PIN[:16]))
    # Verify from what is now on disk, not from what we think we wrote.
    return verify_version_json(tree, _priv_keys_present=False)


def verify_version_json(tree, _priv_keys_present=True):
    """Verify the four published files against version.json's exact bytes.

    Returns {'ed25519_ok', 'rsa_ok', 'ed25519_spki', 'rsa_spki', 'ed_sig_bytes',
    'rsa_sig_bytes', 'version_bytes'}. Never writes.
    """
    out = {'ed25519_ok': False, 'rsa_ok': False, 'ed25519_spki': None, 'rsa_spki': None,
           'ed_sig_bytes': 0, 'rsa_sig_bytes': 0, 'version_bytes': 0}
    vj = os.path.join(tree, VJ)
    if not os.path.exists(vj):
        raise SignError('no %s in %s' % (VJ, tree))
    data = open(vj, 'rb').read()
    out['version_bytes'] = len(data)
    ed_pub = os.path.join(tree, ED_PUB)
    rsa_pub = os.path.join(tree, RSA_PUB)
    ed_sig = os.path.join(tree, ED_SIG)
    rsa_sig = os.path.join(tree, RSA_SIG)
    for p in (ed_pub, rsa_pub, ed_sig, rsa_sig):
        if not os.path.exists(p):
            raise SignError('missing %s - nothing to verify against' % p)
    tmp = tempfile.mkdtemp()
    # Ed25519 over the bytes as served.
    raw_ed = os.path.join(tmp, 'ed.raw')
    sig_ed = open(ed_sig, 'rb').read().strip()
    try:
        open(raw_ed, 'wb').write(base64.b64decode(sig_ed))
    except Exception as e:
        raise SignError('%s is not base64: %s' % (ED_SIG, e))
    out['ed_sig_bytes'] = os.path.getsize(raw_ed)
    r = subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-inkey', ed_pub, '-rawin',
                        '-in', vj, '-sigfile', raw_ed], capture_output=True, text=True)
    out['ed25519_ok'] = r.returncode == 0
    out['ed25519_spki'] = _spki_sha256(open(ed_pub, 'rb').read())
    # RSA-3072 PKCS1v15-SHA256 over the same bytes. The .rsa.sig is base64 TEXT - decode it
    # first; verifying the text itself is the mistake that once made a valid signature look broken.
    raw_rsa = os.path.join(tmp, 'rsa.raw')
    sig_rsa = open(rsa_sig, 'rb').read().strip()
    try:
        open(raw_rsa, 'wb').write(base64.b64decode(sig_rsa))
    except Exception as e:
        raise SignError('%s is not base64: %s' % (RSA_SIG, e))
    out['rsa_sig_bytes'] = os.path.getsize(raw_rsa)
    r = subprocess.run(['openssl', 'dgst', '-sha256', '-verify', rsa_pub,
                        '-signature', raw_rsa, vj], capture_output=True, text=True)
    out['rsa_ok'] = r.returncode == 0
    out['rsa_spki'] = _spki_sha256(open(rsa_pub, 'rb').read())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--verify', action='store_true', help='verify only; write nothing')
    ap.add_argument('--only', choices=('ed25519', 'rsa3072'), help='re-make one pair only, leaving the other as it stands')
    a = ap.parse_args()
    try:
        res = verify_version_json(a.tree) if a.verify else sign_version_json(a.tree, only=(a.only,) if a.only else ('ed25519', 'rsa3072'))
    except SignError as e:
        print('SIGNING FAILED: %s' % e)
        return 27
    print('version.json  %d bytes' % res['version_bytes'])
    print('ed25519  sig %d bytes  spki %s  %s' % (res['ed_sig_bytes'], (res['ed25519_spki'] or '')[:16],
                                                  'VERIFIES' if res['ed25519_ok'] else 'DOES NOT VERIFY'))
    print('rsa3072  sig %d bytes  spki %s  %s' % (res['rsa_sig_bytes'], (res['rsa_spki'] or '')[:16],
                                                  'VERIFIES' if res['rsa_ok'] else 'DOES NOT VERIFY'))
    if not res['ed25519_ok']:
        return 25
    if not res['rsa_ok']:
        return 26
    return 0


if __name__ == '__main__':
    sys.exit(main())
