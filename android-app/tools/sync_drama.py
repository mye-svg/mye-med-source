#!/usr/bin/env python3
"""Refresh the app's bundled drama player from the live site before an Android build.

The app's player IS the site's player. android-app/app/src/main/assets/www/drama/drama.js
is a build artifact copied from https://mye-med.pages.dev/drama/drama.js, and it must never
be edited in place: an edit there is lost on the next sync, and a site fix that is not synced
ships an app with the old player.

This step:
  * fetches the live drama.js (cache-busted, 3 tries),
  * compares sha256 with the bundled copy,
  * overwrites the bundled copy when they differ, then re-reads it from disk and fails the
    build if those bytes still do not match what the site served,
  * warns loudly and exits 0 when the site cannot be reached, so an offline build still
    works but never claims the bundled player is current.

Exit codes: 0 = in sync (or site unreachable, warned), 1 = bundled copy does not match live.
"""
import hashlib
import os
import sys
import time
import urllib.error
import urllib.request

URL = "https://mye-med.pages.dev/drama/drama.js"
UA = {"User-Agent": "MYE_MED-drama-sync"}
HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLED = os.path.join(HERE, os.pardir, "app", "src", "main", "assets", "www", "drama", "drama.js")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch():
    last = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request("%s?cb=%d" % (URL, int(time.time() * 1000)), headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()
            if not body:
                raise ValueError("empty response")
            head = body[:200].lstrip().lower()
            if head.startswith(b"<!doctype") or head.startswith(b"<html"):
                raise ValueError("got an HTML page, not the player script")
            if b"MYEDrama" not in body:
                raise ValueError("response does not look like drama.js")
            return body
        except Exception as exc:  # noqa: BLE001 - any failure means "not fetched"
            last = exc
            print("sync_drama: attempt %d failed: %s" % (attempt, exc), file=sys.stderr)
            time.sleep(2)
    print("sync_drama: WARN could not reach %s (%s)" % (URL, last), file=sys.stderr)
    return None


def main():
    live = fetch()
    try:
        with open(BUNDLED, "rb") as f:
            bundled = f.read()
    except OSError:
        bundled = b""

    if live is None:
        print(
            "sync_drama: WARN bundled drama.js NOT verified against the site "
            "(bundled sha256 %s). The APK will carry whatever is on disk."
            % (sha(bundled) if bundled else "missing"),
            file=sys.stderr,
        )
        return 0

    live_hash = sha(live)
    if bundled == live:
        print("sync_drama: OK bundled drama.js matches the live site (sha256 %s)" % live_hash)
        return 0

    old_hash = sha(bundled) if bundled else "missing"
    print("sync_drama: refreshing drama.js %s -> %s" % (old_hash[:12], live_hash[:12]))
    os.makedirs(os.path.dirname(BUNDLED), exist_ok=True)
    with open(BUNDLED, "wb") as f:
        f.write(live)

    with open(BUNDLED, "rb") as f:
        written = f.read()
    written_hash = sha(written)
    if written != live:
        print(
            "BUILD BLOCKED: bundled drama.js does not match the live file after sync "
            "(on disk %s, live %s)" % (written_hash, live_hash),
            file=sys.stderr,
        )
        return 1
    print("sync_drama: OK drama.js on disk now matches the live site (sha256 %s)" % written_hash)
    return 0


if __name__ == "__main__":
    sys.exit(main())
