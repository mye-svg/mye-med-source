#!/usr/bin/env python3
"""Refuse a release publish when version.json's hash fields do not match the
exact artifacts it points at. A release is detected by version.json differing
from the live copy; ordinary content publishes only warn."""
import hashlib, json, os, sys, urllib.request

def _mirror_default():
    """The one deploy tree, from tools/deploy/mirror.conf - never a path typed here."""
    import os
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

    problems = []
    for url_key, hash_key in FIELDS:
        url = v.get(url_key)
        if not url:
            continue
        want = v.get(hash_key)
        if not want:
            problems.append(f"{hash_key} missing for {url_key}")
            continue
        got = sha_url(url)
        if got != want:
            problems.append(f"{hash_key} mismatch for {url_key}: file={got[:16]}… manifest={str(want)[:16]}…")

    if not problems:
        print("HASH CHECK: manifest hashes match the published artifacts")
        return 0
    label = "RELEASE BLOCKED" if is_release else "HASH WARNING"
    for p in problems:
        print(f"{label}: {p}")
    return 2 if is_release else 0


sys.exit(main())
