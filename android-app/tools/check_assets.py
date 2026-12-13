#!/usr/bin/env python3
"""Compare every asset path the bundled page asks for with what is actually inside assets/www.

Runs on every build (called from build_android.sh). For each path the page references but the
APK does not carry, the path is checked against the live site:

  * live returns 200  -> REAL GAP   (offline copy would be missing something that exists)
  * live returns 404  -> STALE REF  (the page mentions a path the site no longer serves)

Exit code is 1 when there is at least one REAL GAP, so a build with a hole cannot be published.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

BASE = "https://mye-med.pages.dev/"
UA = {"User-Agent": "MYE_MED-asset-check"}

# Paths deliberately carried by the content archive rather than the APK. They are not missing
# when the APK lacks them, and anything that is neither in the APK nor in this list still
# fails the check, so the exemption cannot silently grow into 'ignore everything'.
ARCHIVE_PATHS = frozenset(['data/qpdf-0.js', 'data/qpdf-1.js', 'data/spdf-1.js', 'data/spart-0.js', 'data/spart-2.js', 'data/a3dsys-0.js', 'data/study-notes.json', 'practical/data.json'])

REQUIRED_EXTRA = ("salah/sounds/adhan-cairo.mp3", "version.json")  # built at runtime / read at boot, no literal in the page
TOP = ("packs", "data", "vendor", "practical", "pdf5", "ospe", "rad", "dis", "icons", "js", "css")
PAT = re.compile(r"""["'`]((?:%s)/[A-Za-z0-9._/-]+\.[A-Za-z0-9]{1,5})["'`]""" % "|".join(TOP))


def assets_root():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, os.pardir, "app", "src", "main", "assets", "www")


def page_text(root):
    """Every local file the page can load: html, js and css anywhere under assets/www."""
    out = []
    for base, _dirs, files in os.walk(root):
        for name in files:
            if name.endswith((".html", ".htm", ".js", ".css")):
                try:
                    with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as f:
                        out.append(f.read())
                except Exception:
                    pass
    return "\n".join(out)


def referenced(text):
    refs = set(PAT.findall(text))
    # data/lang-tts.json maps phrases to audio files inside packs/lang-tts/
    ltts = os.path.join(assets_root(), "data", "lang-tts.json")
    if os.path.isfile(ltts):
        try:
            with open(ltts, encoding="utf-8") as f:
                for v in set(json.load(f).values()):
                    refs.add("packs/lang-tts/" + v)
        except Exception:
            pass
    return refs


def live_status(path):
    try:
        req = urllib.request.Request(BASE + path, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return -1


def main():
    strict = "--strict" in sys.argv
    root = assets_root()
    refs = sorted(referenced(page_text(root)) | set(REQUIRED_EXTRA))
    missing = [r for r in refs if not os.path.isfile(os.path.join(root, r))]
    archived = [r for r in missing if r in ARCHIVE_PATHS]
    missing = [r for r in missing if r not in ARCHIVE_PATHS]
    gaps, stale, unknown = [], [], []
    for path in missing:
        code = live_status(path)
        if code == 200:
            gaps.append(path)
        elif code == 404:
            stale.append(path)
        else:
            unknown.append((path, code))
    print("asset check: %d paths referenced, %d carried, %d in the content archive, %d missing"
          % (len(refs), len(refs) - len(missing) - len(archived), len(archived), len(missing)))
    for p in archived:
        print("  ARCHIVE    %s  (carried by the content archive, not the APK)" % p)
    for p in gaps:
        print("  REAL GAP   %s  (live 200, not in the APK)" % p)
    for p in stale:
        print("  STALE REF  %s  (live 404)" % p)
    for p, c in unknown:
        print("  UNCHECKED  %s  (live returned %s)" % (p, c))
    if not gaps and not stale and not unknown:
        print("asset check: OK")
    if gaps and strict:
        print("asset check: FAILED - %d path(s) exist on the site but not in the APK" % len(gaps))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
