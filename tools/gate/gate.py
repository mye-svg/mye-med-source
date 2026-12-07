#!/usr/bin/env python3
"""Pre-publish gate for MYE_N. Exit 0 = safe to publish, 1 = do not publish.

Checks:
 1. every route/page returns 200 with non-empty content
 2. footer/menu links are not 404
 3. content-type matches the extension (media paths)
 4. media samples (image/audio) return 200/206 with the right type
 5. WebView-embedded pages: no X-Frame-Options and a frame-ancestors that allows the app
 7. version.json matches the published APK manifest (versionName/versionCode read from inside the file)
Browser checks (console errors, broken images, mobile overlap) live in gate_browser.mjs; run gate.sh.

Usage: python3 gate.py [base_url]
"""
import sys, json, re, urllib.request, urllib.error, os, tempfile

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://mye-med.pages.dev").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (MYE_N gate)"}
fails, warns, oks = [], [], []


def get(url, rng=None, read=True, timeout=30):
    h = dict(UA)
    if rng:
        h["Range"] = rng
    req = urllib.request.Request(url, headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, {k.lower(): v for k, v in r.headers.items()}, (r.read() if read else b"")
    except urllib.error.HTTPError as e:
        # follow 308/307/301/302 manually (urllib does not follow 308)
        loc = (e.headers or {}).get("Location") if e.headers else None
        if e.code in (301, 302, 307, 308) and loc and url != loc:
            nxt = loc if loc.startswith("http") else BASE + loc
            return get(nxt, rng=rng, read=read, timeout=timeout)
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, b""
    except Exception as e:
        return 0, {}, str(e).encode()


def ok(m):
    oks.append(m)


def fail(m):
    fails.append(m)


def check(label, cond, detail=""):
    (ok if cond else fail)("%s %s" % (label, detail))


# ---------- 1) routes ----------
routes = set()
st, hd, body = get(BASE + "/sitemap.xml")
if st == 200:
    for loc in re.findall(r"<loc>([^<]+)</loc>", body.decode("utf-8", "replace")):
        loc = re.sub(r"^https?://[^/]+", "", loc)
        routes.add(loc or "/")
else:
    warns.append("sitemap.xml status %s" % st)
for r in ["/", "/atlas", "/atlas3d", "/studio", "/go/wa", "/privacy", "/terms", "/cookies",
          "/refund", "/drugs.html", "/tools.html", "/stickers.html", "/content-removal.html", "/hop.html"]:
    routes.add(r)
MIN_BYTES = 400
for r in sorted(routes):
    st, hd, body = get(BASE + r)
    txt = body.decode("utf-8", "replace").lower()
    is_redirect_stub = ("http-equiv=\"refresh\"" in txt or "location.replace(" in txt
                        or "location.href=" in txt)
    good = st == 200 and (len(body) >= MIN_BYTES or is_redirect_stub)
    check("[route] %-28s" % r, good,
          "status=%s bytes=%d%s" % (st, len(body), " (redirect stub)" if is_redirect_stub else ""))

# ---------- 2) footer / menu links ----------
st, hd, html = get(BASE + "/")
links = set(m.group(1) for m in re.finditer(r'href="(/[^"#?]*)"', html.decode("utf-8", "replace")))
skip = ("/practical/img/", "/packs/", "/data/", "/js/", "/css/", "/icons/", "/fonts/", "/atlas3d/", "/atlas/")
cand = sorted(l for l in links
              if not l.startswith(skip)
              and not re.search(r"\.(png|jpg|jpeg|webp|svg|ico|js|css|woff2?)$", l))
if len(cand) > 80:
    cand = cand[:80]
for l in cand:
    st, hd, body = get(BASE + l, read=False)
    check("[link] %-30s" % l[:30], st < 400, "status=%s" % st)

# ---------- 3+4) content types + media samples ----------
CT = {".mp4": "video/", ".mp3": "audio/", ".png": "image/", ".jpg": "image/", ".jpeg": "image/",
      ".webp": "image/", ".pdf": "application/pdf", ".json": "application/json", ".js": "javascript"}
samples = []
st, hd, body = get(BASE + "/practical/data.json")
if st == 200:
    try:
        d = json.loads(body.decode("utf-8", "replace"))
        for im in [i["img"] for v in d.values() for i in v["items"] if i.get("img")][:3]:
            samples.append((BASE + im, ".png"))
    except Exception as e:
        warns.append("data.json parse failed: %s" % e)
else:
    fail("[data] practical/data.json status=%s" % st)
st, hd, body = get(BASE + "/data/lang-tts.json")
if st == 200:
    try:
        m = json.loads(body.decode("utf-8", "replace"))
        samples.append((BASE + "/packs/lang-tts/" + list(m.values())[0], ".mp3"))
    except Exception as e:
        warns.append("lang-tts parse failed: %s" % e)
samples.append((BASE + "/version.json", ".json"))
for url, ext in samples:
    st, hd, body = get(url, rng="bytes=0-2000")
    ct = hd.get("content-type", "").lower()
    check("[media] %-46s" % url.replace(BASE, "")[:46],
          st in (200, 206) and ct.startswith(CT.get(ext, "")),
          "status=%s ct=%s" % (st, ct.split(";")[0]))

# ---------- 5) WebView framing ----------
for r in ["/atlas", "/atlas3d", "/privacy", "/terms", "/cookies", "/refund", "/studio", "/go/wa"]:
    st, hd, body = get(BASE + r, read=False)
    xfo = hd.get("x-frame-options")
    csp = hd.get("content-security-policy", "")
    m = re.search(r"frame-ancestors([^;]*)", csp)
    fa = (m.group(1) if m else "").strip()
    good = (not xfo or xfo.upper() not in ("DENY", "SAMEORIGIN")) and ("'self'" in fa or "*" in fa) \
        and ("file:" in fa or "*" in fa)
    check("[frame] %-10s" % r, good, "xfo=%s fa=%s" % (xfo, fa[:60]))

# ---------- 7) version.json vs published APK ----------
try:
    st, hd, body = get(BASE + "/version.json")
    vj = json.loads(body.decode("utf-8", "replace"))
    apk_url = vj.get("apk", "")
    check("[ver] apk url", apk_url.startswith("https://"), apk_url)
    st, hd, body = get(apk_url, read=False)
    size = int(hd.get("content-length") or 0)
    check("[ver] apk reachable", st == 200, "status=%s bytes=%s" % (st, size))
    if size and vj.get("size"):
        check("[ver] apk size == version.json", int(vj["size"]) == size, "%s vs %s" % (vj["size"], size))
    try:
        from pyaxmlparser import APK
        st, hd, body = get(apk_url)
        if st == 200 and body:
            p = os.path.join(tempfile.gettempdir(), "gate-check.apk")
            open(p, "wb").write(body)
            a = APK(p)
            want_name = str(vj.get("versionName") or vj.get("androidver"))
            check("[ver] APK versionName", str(a.version_name) == want_name,
                  "apk=%s version.json=%s" % (a.version_name, want_name))
            check("[ver] APK versionCode", int(a.version_code) == int(vj.get("versionCode") or -1),
                  "apk=%s version.json=%s" % (a.version_code, vj.get("versionCode")))
    except ImportError:
        warns.append("pyaxmlparser missing: APK manifest check skipped")
except Exception as e:
    fail("[ver] version check crashed: %s" % e)

# ---------- report ----------
print("=" * 64)
print("GATE REPORT  base=%s" % BASE)
print("=" * 64)
for m in oks:
    print("  PASS  " + m)
for m in warns:
    print("  WARN  " + m)
for m in fails:
    print("  FAIL  " + m)
print("-" * 64)
print("PASS %d | FAIL %d | WARN %d" % (len(oks), len(fails), len(warns)))
print("RESULT: " + ("BLOCKED - do not publish" if fails else "OK - safe to publish"))
sys.exit(1 if fails else 0)
