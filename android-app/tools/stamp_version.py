#!/usr/bin/env python3
"""Write the build's own version into the app.js literal.

The literal used to be typed by hand and drifted: the 9.0.91 APK shipped
BUILD_VER="9.0.83" while the site served 9.0.89. This step runs inside the build,
reads the version the build is actually being made with (the same VERSION_NAME and
VERSION_CODE that gradle writes into the APK manifest), and writes that value into
the literal. It then compares against version.json and says so when they differ,
because version.json is the public release pointer and moving it is a separate,
deliberate act.
"""
import argparse, json, re, sys

LINE = re.compile(r'var BUILD_VER="[0-9.]*";var APP_VER=BUILD_VER;var APP_CODE=\d+')


def stamp_inner_manifest(path, name, code, built, a_manifest_path=None):
    """The APK ships assets/www/version.json and its own local server answers /version.json
    from it, so this copy is what the app reads for its date and code when it is offline.
    It said 9.0.86 (105) inside a 9.0.91 build. Write the build's values here too."""
    try:
        j = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        print('inner manifest unreadable (%s); not stamped' % e)
        return
    before = (j.get('version'), j.get('versionCode'), j.get('built'))
    j['version'] = name
    j['versionName'] = name
    j['androidver'] = name
    j['versionCode'] = code
    j['built'] = built
    # 17 Dec 2026: apkSha256 in this copy named a DIFFERENT apk - the bundle inside the 9.0.89
    # build said 9.0.86 / 105 / b912971f while the apk was 9.0.89 / 108 / cc851edd. A bundle
    # cannot know its own hash, so the only honest value here is the published one, and only
    # when the published pointer names THIS build. Otherwise the key goes: a stale hash reads
    # exactly like a live one.
    try:
        pub = json.load(open(a_manifest_path, encoding='utf-8')) if a_manifest_path else {}
    except Exception:
        pub = {}
    pubver = str(pub.get('version') or '')
    if pubver and pubver == str(name) and pub.get('apkSha256'):
        j['apkSha256'] = pub['apkSha256']
        if pub.get('apk'):
            j['apk'] = pub['apk']
    else:
        # the apk link goes with the hash: a link to another build's file, offered as this
        # build's download, is the same stale record as a hash that names another build
        had = [k for k in ('apkSha256', 'apk') if j.pop(k, None)]
        print('inner manifest: removed %s (pointer names %s, this build is %s)'
              % (', '.join(had) or 'nothing', pubver or 'no pointer', name))
    json.dump(j, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('inner manifest: %s -> %s (%s), built %s' % (before, name, code, built))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    ap.add_argument('--version-name', required=True)
    ap.add_argument('--version-code', required=True, type=int)
    ap.add_argument('--manifest', default='/tmp/d_drama/version.json')
    ap.add_argument('--inner-manifest')
    ap.add_argument('--built')
    a = ap.parse_args()

    src = open(a.file, encoding='utf-8').read()
    hits = LINE.findall(src)
    if len(hits) != 1:
        sys.exit('stamp_version: expected exactly one BUILD_VER line, found %d' % len(hits))
    old = hits[0]
    new = 'var BUILD_VER="%s";var APP_VER=BUILD_VER;var APP_CODE=%d' % (a.version_name, a.version_code)
    open(a.file, 'w', encoding='utf-8').write(src.replace(old, new))
    print('stamped: %s' % new)

    if a.inner_manifest:
        stamp_inner_manifest(a.inner_manifest, a.version_name, a.version_code, a.built or '', a.manifest)

    try:
        j = json.load(open(a.manifest, encoding='utf-8'))
    except Exception as e:
        print('manifest unreadable (%s); no comparison' % e)
        return
    mv, mc = str(j.get('version', '')), j.get('versionCode')
    if mv == a.version_name and mc == a.version_code:
        print('manifest agrees: version.json %s (%s)' % (mv, mc))
    else:
        print('MANIFEST DIFFERS: version.json says %s (%s); this build is %s (%s).'
              % (mv, mc, a.version_name, a.version_code))
        print('  The public pointer has NOT moved. The footer in this build reads the build.')
        print('  Moving version.json to match is a separate decision and was not taken.')

if __name__ == '__main__':
    main()
