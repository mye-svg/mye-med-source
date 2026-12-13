#!/usr/bin/env python3
"""Refuse an Android build that trusts the content manifest without verifying it.

version.json is fetched over HTTPS and its contentSha256 is compared to the downloaded
zip. If nothing verifies a signature over version.json first, then whoever can change
the site sets the zip and its hash together, and the app unpacks that content and loads
it from file://. The desktop build already refuses an unsigned manifest
(main.js verifyManifestSig, embedded Ed25519 key); the Android build must do the same
before it ships.

This reads the bytes that will actually be installed, not the source: an APK that does
not mention the signature file cannot be verifying it.

    tools/deploy/check_apk_manifest_sig.py --apk /downloads/mye-med-android-9.0.86.apk
    tools/deploy/check_apk_manifest_sig.py --url https://mye-med.pages.dev/apk/mye-med-android-9.0.86.apk

exit 0 = the check is present, exit 1 = it is missing (do not publish).
"""
import argparse
import io
import sys
import urllib.request
import zipfile

# Chosen from the source, not from the URL: ApkUpdater fetches Net.VERSION_URL + ".sig",
# so the literal "version.json.sig" never appears in the dex even when the check is there.
# ".rsa.sig" is what a corrected build must carry, and SHA256withRSA is the call that does
# the verification. A build with neither is not verifying anything.
MARKERS = [b".rsa.sig", b"SHA256withRSA"]


def dex_blobs(zf):
    for name in zf.namelist():
        if name.startswith("classes") and name.endswith(".dex"):
            yield name, zf.read(name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk")
    ap.add_argument("--url")
    ap.add_argument("--require", default=",".join(m.decode() for m in MARKERS),
                    help="comma-separated strings that must all appear in the dex (default: %(default)s)")
    ap.add_argument("--forbid", default="",
                    help="comma-separated strings that must NOT appear (e.g. a debug hook that must not reach a release)")
    ap.add_argument("--min-count", type=int, default=1,
                    help="how many times each marker must appear (default 1); raise it or compare runs to catch code being removed")
    a = ap.parse_args()
    if not a.apk and not a.url:
        ap.error("one of --apk or --url is required")

    if a.url:
        print("fetching " + a.url)
        with urllib.request.urlopen(urllib.request.Request(a.url, headers={"user-agent": "mye-apk-gate"}), timeout=300) as r:
            blob = r.read()
    else:
        with open(a.apk, "rb") as f:
            blob = f.read()
    print("apk bytes: %d" % len(blob))

    need = [s.strip().encode() for s in a.require.split(",") if s.strip()]
    found = {s: 0 for s in need}
    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except Exception as e:
        print("APK GATE FAILED: not a readable apk (%s)" % e)
        return 1
    dexes = list(dex_blobs(zf))
    if not dexes:
        print("APK GATE FAILED: no classes*.dex in the apk")
        return 1
    for name, data in dexes:
        for s in need:
            found[s] += data.count(s)

    for s in need:
        print(("found  " if found[s] >= a.min_count else "MISSING") + "  " + s.decode() + "  x" + str(found[s]))
    banned = [x.strip().encode() for x in a.forbid.split(",") if x.strip()]
    bad = []
    for s in banned:
        hits = sum(data.count(s) for _, data in dexes)
        print(("FORBIDDEN PRESENT x%d  " % hits if hits else "forbidden absent  ") + s.decode())
        if hits:
            bad.append("%s x%d" % (s.decode(), hits))
    print("counts: " + ", ".join("%s=%d" % (s.decode(), found[s]) for s in need))
    if bad:
        print("APK GATE FAILED: a release build carries strings it must not have: " + ", ".join(bad))
        return 1
    missing = [s.decode() for s in need if found[s] < a.min_count]
    if missing:
        print("APK GATE FAILED: the signature check is not in this build - below the required count: "
              + ", ".join("%s (%d of %d)" % (m, found[m.encode()], a.min_count) for m in missing))
        print("Do not publish this build: it trusts contentSha256 from an unsigned manifest.")
        return 1
    print("APK GATE OK: the signature-check code is present in the shipped dex")
    print("NOTE: presence is an early warning, not proof. A string can sit on a path that never")
    print("runs, or run and have its result ignored. Only two runtime tests settle it: a valid")
    print("manifest must be accepted, and a manifest changed by one byte with its old signature")
    print("must be refused. Ask for both results, not for \"done\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
