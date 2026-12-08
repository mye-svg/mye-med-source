#!/usr/bin/env python3
"""Verify a built MYE_N Windows package (NSIS exe or MSIX) before anything is uploaded.

The desktop shell carries no site copy: it opens https://mye-med.pages.dev live. So the checks
are (a) every local file the shell references is really inside the package, (b) the shell points
at the live site and carries no stale bundled copy, (c) the update path matches the package type
(NSIS self-updates from the release feed, MSIX is updated by the Store), and (d) the site it will
open answers.

    usage: check_win.py --dir <extracted app dir> [--kind exe|msix]
           check_win.py --file <installer.exe|package.msix> [--kind exe|msix]

Exit 1 on any failed check.
"""
import json
import os
import re
import struct
import sys
import tempfile
import urllib.request

UA = {"User-Agent": "MYE_MED-win-check"}
SITE = "https://mye-med.pages.dev"


def fail(msg):
    print("  FAIL  " + msg)
    return 1


def ok(msg):
    print("  ok    " + msg)
    return 0


def asar_entries(path):
    """Return {relative name: bytes} for an app.asar."""
    f = open(path, "rb")
    head = f.read(8)
    size = struct.unpack("<I", head[4:8])[0]
    buf = f.read(size)
    jlen = struct.unpack("<I", buf[4:8])[0]
    h = json.loads(buf[8:8 + jlen].decode("utf-8"))
    base = 8 + size
    out = {}
    def walk(node, prefix):
        for name, info in node.get("files", {}).items():
            cur = prefix + "/" + name if prefix else name
            if "files" in info:
                walk(info, cur)
            elif "offset" in info:
                f.seek(base + int(info["offset"]))
                out[cur] = f.read(info.get("size", 0))
    walk(h, "")
    return out


def unpacked_files(root):
    d = os.path.join(root, "resources", "app.asar.unpacked")
    out = set()
    for base, _dirs, files in os.walk(d):
        for fn in files:
            out.add(os.path.relpath(os.path.join(base, fn), d).replace(os.sep, "/"))
    return out


def main():
    args = sys.argv[1:]
    kind = "exe"
    if "--kind" in args:
        kind = args[args.index("--kind") + 1]
    if "--dir" in args:
        root = args[args.index("--dir") + 1]
    elif "--file" in args:
        src = args[args.index("--file") + 1]
        tmp = tempfile.mkdtemp(prefix="winpkg-")
        if src.lower().endswith(".msix"):
            import zipfile
            with zipfile.ZipFile(src) as z:
                z.extractall(tmp)
        else:
            import subprocess
            subprocess.run(["7z", "x", "-y", "-o" + tmp, src], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            inner = os.path.join(tmp, "$PLUGINSDIR", "app-64.7z")
            if os.path.isfile(inner):
                subprocess.run(["7z", "x", "-y", "-o" + tmp, inner], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        root = tmp
    else:
        print(__doc__)
        return 2

    print("package: %s (%s)" % (root, kind))
    rc = 0
    asar_path = os.path.join(root, "resources", "app.asar")
    if not os.path.isfile(asar_path):
        return fail("resources/app.asar missing")
    entries = asar_entries(asar_path)
    unpacked = unpacked_files(root)

    def present(name):
        return name in entries or name in unpacked

    for required in ("main.js", "preload.js", "package.json"):
        rc += ok("%s present" % required) if present(required) else fail("%s missing" % required)

    try:
        pkg = json.loads(entries.get("package.json", b"{}").decode("utf-8"))
    except Exception:
        pkg = {}
    ok("package.json version %s, main %s" % (pkg.get("version"), pkg.get("main")))

    main_js = entries.get("main.js", b"").decode("utf-8", "ignore")
    if "mye-med.pages.dev" in main_js:
        rc += ok("shell loads the live site (mye-med.pages.dev)")
    else:
        rc += fail("shell does not reference the live site host")
    if re.search(r"index\.html|www/|site-copy", main_js) and "offline.html" not in main_js:
        rc += fail("shell may reference a bundled site copy")
    else:
        rc += ok("no bundled site copy referenced")

    # every local asset the shell points at must exist in the package
    # literal file names only: skip names built at runtime such as 'app-' + id + '.png'
    refs = set(re.findall(r"path\.join\(ASSETS_DIR, '([^']+\.[A-Za-z0-9]{2,5})'\)", main_js))
    refs |= set(re.findall(r"'assets', '([^']+\.[A-Za-z0-9]{2,5})'", main_js))
    for r in sorted(refs):
        name = "assets/" + r.lstrip("/")
        rc += ok("%s present" % name) if present(name) else fail("%s referenced but missing" % name)

    # update path must match the package type
    early_store = re.search(r"MSIX|Microsoft Store", main_js) is not None
    if kind == "msix":
        rc += ok("Store build: shell update disabled (Store handles it)") if early_store \
            else fail("MSIX package still self-updates from the release feed")
    else:
        rc += fail("NSIS package has Store-only update guard") if early_store \
            else ok("NSIS package self-updates from the release feed")
    feed = os.path.join(root, "resources", "app-update.yml")
    if os.path.isfile(feed):
        text = open(feed, encoding="utf-8").read()
        url = re.search(r"url:\s*(\S+)", text)
        print("  info  update feed: %s" % (url.group(1) if url else "?"))
    if kind == "msix":
        man = os.path.join(root, "AppxManifest.xml")
        if os.path.isfile(man):
            m = open(man, encoding="utf-8", errors="ignore").read()
            ident = re.search(r'Identity Name="([^"]+)"[^>]*Version="([^"]+)"', m)
            caps = re.findall(r'Capability Name="([^"]+)"', m)
            if ident:
                ok("msix identity %s version %s" % (ident.group(1), ident.group(2)))
            ok("msix capabilities %s" % ", ".join(caps))
            signed = any(f.lower().endswith(".p7x") for f in os.listdir(root))
            print("  info  msix signature: %s" % ("present" if signed else "none (normal for a Store upload)"))

    # the site the shell will open has to answer
    try:
        req = urllib.request.Request(SITE + "/version.json", headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            v = json.loads(r.read().decode("utf-8"))
        ok("live version.json: app %s / win %s" % (v.get("version"), v.get("winver")))
        try:
            from packaging.version import Version  # noqa: F401
            newer = Version(str(v.get("winver"))) > Version(str(pkg.get("version")))
        except Exception:
            def parts(x):
                return [int(n) for n in re.findall(r"\d+", str(x))]
            newer = parts(v.get("winver")) > parts(pkg.get("version"))
        if newer:
            print("  info  the site advertises a newer Windows build (%s) than this package (%s)"
                  % (v.get("winver"), pkg.get("version")))
        else:
            ok("no newer Windows build advertised than this package")
        exe = str(v.get("exe") or "")
        if exe:
            try:
                rq = urllib.request.Request(exe, method="HEAD", headers=UA)
                with urllib.request.urlopen(rq, timeout=60) as r:
                    ok("version.json exe link answers %s (%s bytes)"
                       % (r.status, r.headers.get("content-length")))
            except Exception as e:
                rc += fail("version.json exe link does not answer: %s" % e)
    except Exception as e:
        rc += fail("live site check failed: %s" % e)

    print("RESULT: %s" % ("PASS" if rc == 0 else "FAIL (%d problem(s))" % rc))
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
