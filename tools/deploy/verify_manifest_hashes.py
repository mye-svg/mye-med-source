#!/usr/bin/env python3
"""Refuse a release publish when version.json's hash fields do not match the
exact artifacts it points at. A release is detected by version.json differing
from the live copy; ordinary content publishes only warn about a mismatch.

14 Dec 2026: this used to exit 0 while printing "HASH WARNING: apkSha256 mismatch ... file=ERR:HTTP
Error 404", which is a check reporting success for something it never checked. The rule now:

  - exit 0 only when every hash was fetched and matched;
  - a hash that could not be fetched blocks, whatever kind of publish this is;
  - unless the operator names that exact path on --allow-unfetched, in which case the run exits 0 and
    says so in the output: a conscious override that is recorded is fine, a silent pass is not.

    tools/deploy/verify_manifest_hashes.py --allow-unfetched apk,exe
"""
import argparse, hashlib, json, os, sys, urllib.request


def _mirror_default():
    """The one deploy tree, from tools/deploy/mirror.conf - never a path typed here."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mirror.conf')
    try:
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if line.startswith('MYE_MIRROR_DEFAULT='):
                return line.split('=', 1)[1].strip()
    except Exception:
        pass
    return '/tmp/msk22'


MIRROR = os.environ.get('MYE_MIRROR') or _mirror_default()
LOCAL = os.path.join(MIRROR, "version.json")
LIVE = "https://mye-med.pages.dev/version.json"
FIELDS = (("apk", "apkSha256"), ("exe", "winSha256"))


def sha_url(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "mye-publish/1.0", "Cache-Control": "no-cache"})
        h = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=120) as r:
            for chunk in iter(lambda: r.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        return "ERR:" + str(e)[:60]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-unfetched', default='',
                    help='comma-separated field names (apk, exe) or exact paths/URLs whose artifact '
                         'cannot be fetched today; each one is recorded in the output as UNVERIFIED')
    a = ap.parse_args()
    allowed = {x.strip() for x in a.allow_unfetched.split(',') if x.strip()}

    if not os.path.exists(LOCAL):
        print("HASH CHECK: no local version.json, nothing to check")
        return 0
    local_bytes = open(LOCAL, "rb").read()
    try:
        v = json.loads(local_bytes)
    except Exception as e:
        print("HASH CHECK: version.json is not valid JSON:", e)
        return 1

    is_release = True
    try:
        live = json.loads(urllib.request.urlopen(urllib.request.Request(LIVE, headers={"User-Agent": "mye-publish/1.0", "Cache-Control": "no-cache"}), timeout=30).read())
        is_release = live != v
    except Exception as e:
        print("HASH CHECK: could not read the live manifest, treating this as a release publish:", str(e)[:60])

    blocked, warned, unverified = [], [], []
    for url_key, hash_key in FIELDS:
        url = v.get(url_key)
        if not url:
            continue
        want = v.get(hash_key)
        if not want:
            blocked.append("%s missing for %s" % (hash_key, url_key))
            continue
        got = sha_url(url)
        if got.startswith("ERR:"):
            line = "%s could not be fetched for %s (%s)" % (url, url_key, got[4:])
            if url_key in allowed or url in allowed:
                unverified.append(line)
            else:
                blocked.append(line + " - pass --allow-unfetched %s to publish anyway, and it will be "
                                       "printed in the run as unverified" % url_key)
            continue
        if got != want:
            warned.append("%s mismatch for %s: file=%s… manifest=%s…" % (hash_key, url_key, got[:16], str(want)[:16]))

    for u in unverified:
        print("UNVERIFIED: %s; override recorded" % u)
    for w in warned:
        print(("RELEASE BLOCKED" if is_release else "HASH WARNING") + ": " + w)
    for b in blocked:
        print("HASH CHECK BLOCKED: " + b)
    if blocked:
        return 2
    if warned and is_release:
        return 2
    if unverified:
        print("HASH CHECK: every fetchable artifact matched; %d could not be fetched and was named on "
              "the command line" % len(unverified))
        return 0
    if warned:
        print("HASH CHECK: content publish, manifest hash warning only")
        return 0
    print("HASH CHECK: manifest hashes match the published artifacts")
    return 0


sys.exit(main())
