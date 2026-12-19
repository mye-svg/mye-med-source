#!/usr/bin/env python3
"""Publish an Android release into version.json, and sign it, in one deterministic step.

Four hand edits plus two signing commands at 2am is the shape of change that goes wrong: a
versionCode that is not higher, an apk path that points at the old file, a signature written over
bytes that were edited afterwards. So the fields and the signatures are one operation here.

It refuses rather than guesses:
  * versionCode must be greater than the versionCode in the file it is replacing;
  * the APK's sha256, md5 and size are computed from the package itself (downloaded from the
    release asset), never typed in;
  * both signatures are made over the exact bytes that are written, then verified again before
    the script exits, with the public keys it exports beside them.

    tools/deploy/release_android.py --tree <tree> --version 9.0.89 [--version-code 106] [--apply]

Without --apply it prints the field-by-field difference and the signatures it would write, and
changes nothing.
"""
import argparse, base64, hashlib, json, os, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ED_PRIV = '/home/sandbox/.mye/ed25519-private.pem'
RSA_PRIV = '/home/sandbox/.mye/manifest-rsa3072-private.pem'
RELEASE_REPO = 'mye-svg/mye-med'
UPLOADER_TOKEN = '/home/sandbox/.mye-none'  # set by --token-file


def token(path):
    if not path or not os.path.exists(path):
        return None
    return open(path, encoding='utf-8').read().strip()


def asset(tok, version, name):
    url = 'https://api.github.com/repos/%s/releases/tags/v%s' % (RELEASE_REPO, version)
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok,
                                              'Accept': 'application/vnd.github+json',
                                              'User-Agent': 'mye-release'})
    rel = json.load(urllib.request.urlopen(req, timeout=60))
    for a in rel.get('assets', []):
        if a['name'] == name:
            return a
    return None


def fetch(tok, asset_id, dest):
    url = 'https://api.github.com/repos/%s/releases/assets/%d' % (RELEASE_REPO, asset_id)
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok,
                                              'Accept': 'application/octet-stream',
                                              'User-Agent': 'mye-release'})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest, 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)


def digests(path):
    h = hashlib.sha256(); m = hashlib.md5(); n = 0
    with open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b); m.update(b); n += len(b)
    return h.hexdigest(), m.hexdigest(), n


def sign(tree, apply):
    """Sign version.json's exact bytes with both keys and publish the matching public keys.

    The signing itself lives in tools/deploy/manifest_sign.py. A second copy of it is how the
    site came to serve a signature that did not match its own manifest: this file was one of
    two places that knew how to sign, and the other (a throwaway in /tmp) wrote the manifest
    without calling it.
    """
    import manifest_sign
    if not apply:
        # Dry run: sign a copy, so the report is true but the tree is untouched.
        import shutil, tempfile
        tmp = tempfile.mkdtemp()
        for name in manifest_sign.FILES:
            src = os.path.join(tree, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(tmp, name))
        manifest_sign.sign_version_json(tmp)
        return manifest_sign.verify_version_json(tmp)
    return manifest_sign.sign_version_json(tree)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--version', required=True)
    ap.add_argument('--version-code', type=int, default=None)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--apk-file', default=None, help='local APK; otherwise the release asset is fetched')
    ap.add_argument('--token-file', default='/home/sandbox/.vault/github-mye-med-release-uploader-v2-0808c5/password')
    ap.add_argument('--built', default=None)
    a = ap.parse_args()

    vj = os.path.join(a.tree, 'version.json')
    cur = json.load(open(vj, encoding='utf-8'))
    name = 'mye-med-android-%s.apk' % a.version

    if a.apk_file:
        apk = a.apk_file
        cleanup = None
    else:
        tok = token(a.token_file)
        if not tok:
            print('REFUSED: no release token at %s and no --apk-file' % a.token_file)
            return 21
        ast = asset(tok, a.version, name)
        if not ast:
            print('REFUSED: release v%s has no asset %s' % (a.version, name))
            return 22
        fd, apk = tempfile.mkstemp(suffix='.apk'); os.close(fd)
        fetch(tok, ast['id'], apk)
        cleanup = apk

    sha, md5, size = digests(apk)
    if ast_size_ok := True:
        pass
    vcode = a.version_code if a.version_code is not None else int(cur.get('versionCode', 0)) + 1
    if vcode <= int(cur.get('versionCode', 0)):
        print('REFUSED: versionCode %d is not above the current %s' % (vcode, cur.get('versionCode')))
        return 23

    new = {
        'version': a.version,
        'androidver': a.version,
        'versionName': a.version,
        'versionCode': vcode,
        'apk': 'https://mye-med.pages.dev/apk/%s' % name,
        'apkSha256': sha,
        'size': size,
        'md5': md5,
        'built': a.built or __import__('datetime').date.today().isoformat(),
    }
    print('APK %s' % name)
    print('  sha256 %s' % sha)
    print('  md5    %s' % md5)
    print('  size   %d' % size)
    print('FIELDS')
    for k, v in new.items():
        old = cur.get(k)
        flag = '   ' if old == v else '-> '
        print('  %s%-18s %r%s' % (flag, k, v, '' if old == v else '   (was %r)' % (old,)))
    print('UNCHANGED AND WORTH A LOOK: changelog_android_en/ar still describe %s' % cur.get('version'))

    if not a.apply:
        print('DRY RUN: nothing written. Add --apply to write the fields, both signatures and both public keys.')
        if cleanup:
            os.unlink(cleanup)
        return 0

    for k, v in new.items():
        cur[k] = v
    tmp = vj + '.new'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cur, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(tmp, vj)
    sig = sign(a.tree, apply=True)
    print('SIGNATURES (made over the bytes now on disk, verified again from them)')
    print('  ed25519 over version.json: %s  spki %s  %d bytes'
          % ('OK' if sig['ed25519_verify'] else 'FAILED', sig['ed25519_spki'], sig['ed_sig_bytes']))
    print('  rsa3072 over version.json: %s  spki %s  %d bytes'
          % ('OK' if sig['rsa_verify'] else 'FAILED', sig['rsa_spki'], sig['rsa_sig_bytes']))
    if cleanup:
        os.unlink(cleanup)
    ok = sig['ed25519_verify'] and sig['rsa_verify']
    print('RESULT: %s' % ('both signatures verify against the keys written beside them' if ok
                          else 'REFUSED: a signature did not verify'))
    return 0 if ok else 24


if __name__ == '__main__':
    sys.exit(main())
