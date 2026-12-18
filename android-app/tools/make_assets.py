#!/usr/bin/env python3
"""Assemble app/src/main/assets/www from the live site.

The app opens its content from file:///android_asset/www/index.html, so the page must be
self-contained: the app bundle and CSS are inlined, and the two JSON payloads are inlined behind
a fetch() shim (WebView blocks XHR/fetch from file:// because allowFileAccessFromFileURLs is off).
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

SITE = os.environ.get('MYE_SITE', 'https://mye-med.pages.dev').rstrip('/')
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'app', 'src', 'main', 'assets', 'www')


def get(url, depth=0):
    req = urllib.request.Request(url, headers={'User-Agent': 'MYE_MED-build'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read().decode('utf-8')
    except urllib.error.HTTPError as e:
        loc = e.headers.get('Location') if e.headers else None
        if e.code in (301, 302, 303, 307, 308) and loc and depth < 5:
            if not loc.startswith('http'):
                loc = SITE + loc
            return get(loc, depth + 1)
        raise


# Declared content the bundle must carry. Until now the bundle could only contain what an earlier
# bundle contained, so a new section shipped its code and none of its data and died on the phone -
# that is how notes/, drama/manifest.json and every pack zip went missing. Anything a section needs
# at runtime is declared here, and the build FAILS if a declared item cannot be packed, rather than
# shipping a section that looks installed and opens to nothing.
CONTENT = [
    ('notes/books.json', 'file'),
    # the notes landing page itself: without notes.html the local server answers /notes with a
    # 302 to the live site, so the section needs signal even though its data is bundled.
    ('notes.html', 'file'),
    ('notes/subject.html', 'file'),
    ('notes/lectures.html', 'file'),
    # the chapter PDFs themselves: a notes section that only works online fails exactly when the
    # student has no signal, which is the reason the bundle exists. Each one must strict-parse
    # before it is packed.
    # the twelve repaired pathology chapters only: the whole notes shelf is 185 MB and would take
    # the APK to ~442 MB; these twelve are ~30 MB and are the chapters most likely opened cold.
    ('notes/MYE-pat-ch1-Cell-Injury.pdf', 'pdf'),
    ('notes/PAT-ch2-Inflammation-and-Repair.pdf', 'pdf'),
    ('notes/MYE-pat-ch3-Neoplasia.pdf', 'pdf'),
    ('notes/MYE-pat-ch4-Haemodynamic-Disorders.pdf', 'pdf'),
    ('notes/PAT-ch5-Immunopathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch6-Medical-Genetics.pdf', 'pdf'),
    ('notes/MYE-pat-ch7-Pulmonary-Pathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch8-Gastrointestinal-and-Hepatobiliary-Pathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch9-Renal-and-Genitourinary-Pathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch10-Obstetric-and-Placental-Pathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch11-Breast-Pathology.pdf', 'pdf'),
    ('notes/MYE-pat-ch12-Endocrine-Pathology.pdf', 'pdf'),
    # the Quran face and its licence, 45 KB: without it the verses fall back to a system serif
    ('fonts/amiri-quran-ar.woff2', 'file'),
    ('fonts/OFL-AmiriQuran.txt', 'file'),
    ('drama/manifest.json', 'file'),
    # 18 Dec 2026: the six footer rows. Two of the four legal pages were never declared, so the
    # bundle inherited a partial set from an older build and /refund and /cookies had nothing to
    # open under file://. Declared here so check_assets proves they are carried.
    ('privacy.html', 'file'),
    ('terms.html', 'file'),
    ('refund.html', 'file'),
    ('cookies.html', 'file'),
    # 18 Dec 2026: the packaged app had neither the paid list nor the remote config, so offline
    # it landed in "config unreadable" and the pay gate then treated every section as paid.
    # Both files are small and belong in the bundle: the app must be able to answer "is this
    # paid?" and "what are the prices?" without a network.
    ('data/paid-parts.json', 'file'),
    ('remote-config.json', 'file'),
    ('atlas/data-lite/', 'dir'),
    ('packs/index/', 'dir'),
]
SRC = os.environ.get('MYE_SRC', '/tmp/d_drama')   # the deploy tree, for directories


def sync_content():
    """Pack the declared content, then verify it is really there. Returns the log table."""
    rows = []
    # the previous APK carried `notes` as a FILE (the notes landing page), which shadows the
    # directory the chapter PDFs need. Turn it into notes/index.html: the landing page keeps
    # working and the directory exists for the chapters.
    _stray = os.path.join(OUT, 'notes')
    if os.path.isfile(_stray):
        with open(_stray, 'rb') as fh:
            _page = fh.read()
        os.remove(_stray)
        os.makedirs(_stray, exist_ok=True)
        with open(os.path.join(_stray, 'index.html'), 'wb') as fh:
            fh.write(_page)
        print('notes landing page moved to notes/index.html')
    for rel, kind in CONTENT:
        if kind == 'pdf':
            dest = os.path.join(OUT, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            try:
                d = urllib.request.urlopen(urllib.request.Request(SITE + '/' + rel, headers={'User-Agent': 'MYE_MED-build'}), timeout=120).read()
            except Exception as e:
                raise SystemExit('BUILD BLOCKED: declared pdf %s could not be fetched: %s' % (rel, e))
            with open(dest, 'wb') as f:
                f.write(d)
            try:
                import pypdf
                with open(dest, 'rb') as fh:
                    pypdf.PdfReader(fh, strict=True).pages
            except Exception as e:
                raise SystemExit('BUILD BLOCKED: %s does not strict-parse: %s' % (rel, e))
            rows.append((rel, 'pdf', len(d)))
            continue
        if kind == 'file':
            # bytes, not text: a declared font or licence is not necessarily utf-8, and decoding it
            # as text blocked the build on fonts/amiri-quran-ar.woff2 (byte 0xb2 at offset 10).
            try:
                url = SITE + '/' + rel
                for _hop in range(5):
                    try:
                        raw = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'MYE_MED-build'}), timeout=120).read()
                        break
                    except urllib.error.HTTPError as e:
                        loc = e.headers.get('Location') if e.headers else None
                        if e.code in (301, 302, 303, 307, 308) and loc:
                            url = loc if loc.startswith('http') else SITE + loc
                            continue
                        raise
                else:
                    raise RuntimeError('too many redirects')
            except Exception as e:
                raise SystemExit('BUILD BLOCKED: declared content %s could not be fetched: %s' % (rel, e))
            dest = os.path.join(OUT, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, 'wb') as f:
                f.write(raw)
            rows.append((rel, 'file', len(raw)))
        else:
            src_dir = os.path.join(SRC, rel.rstrip('/'))
            if not os.path.isdir(src_dir):
                raise SystemExit('BUILD BLOCKED: declared content %s is not in %s' % (rel, SRC))
            n = 0
            tot = 0
            for root, _dirs, files in os.walk(src_dir):
                for fn in files:
                    sp = os.path.join(root, fn)
                    rp = os.path.relpath(sp, src_dir)
                    dp = os.path.join(OUT, rel.rstrip('/'), rp)
                    os.makedirs(os.path.dirname(dp), exist_ok=True)
                    with open(sp, 'rb') as a, open(dp, 'wb') as b:
                        d = a.read()
                        b.write(d)
                        tot += len(d)
                        n += 1
            rows.append((rel, 'dir %d files' % n, tot))
        if kind == 'pdfdir':
            src_dir = os.path.join(SRC, rel.rstrip('/'))
            if not os.path.isdir(src_dir):
                raise SystemExit('BUILD BLOCKED: declared content %s is not in %s' % (rel, SRC))
            n = 0
            tot = 0
            for fn in sorted(os.listdir(src_dir)):
                if not fn.lower().endswith('.pdf'):
                    continue
                sp = os.path.join(src_dir, fn)
                try:
                    import pypdf
                    with open(sp, 'rb') as fh:
                        pypdf.PdfReader(fh, strict=True).pages
                except Exception as e:
                    raise SystemExit('BUILD BLOCKED: %s does not strict-parse: %s' % (fn, e))
                dp = os.path.join(OUT, rel.rstrip('/'), fn)
                os.makedirs(os.path.dirname(dp), exist_ok=True)
                with open(sp, 'rb') as a, open(dp, 'wb') as b:
                    d = a.read()
                    b.write(d)
                    tot += len(d)
                    n += 1
            rows.append((rel + ' (pdf)', 'dir %d files' % n, tot))
    # verify after packing: a declared item that is not on disk is a build failure, not a warning
    for rel, kind in CONTENT:
        probe = os.path.join(OUT, rel.rstrip('/'))
        if kind in ('file','pdf') and not (os.path.isfile(probe) and os.path.getsize(probe) > 0):
            raise SystemExit('BUILD BLOCKED: %s declared but not packed' % rel)
        if kind == 'dir' and not (os.path.isdir(probe) and os.listdir(probe)):
            raise SystemExit('BUILD BLOCKED: %s declared but empty in the bundle' % rel)
    print('bundled content (declared):')
    for rel, what, size in rows:
        print('  %-24s %-14s %d bytes' % (rel, what, size))
    return rows


def pull_previous_assets():
    """Carry the bundled content tree over from the previous published APK."""
    url = os.environ.get('MYE_PREV_APK_URL', '')
    if not url:
        print('MYE_PREV_APK_URL not set - only the page will be bundled')
        return
    import tempfile, zipfile
    tmp = os.path.join(tempfile.gettempdir(), 'prev.apk')
    print('downloading previous APK: ' + url)
    # /gha answers 403 to a client with no User-Agent, so fetch it like a browser
    req = urllib.request.Request(url, headers={'User-Agent': 'MYE_MED-build'})
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    n = 0
    with zipfile.ZipFile(tmp) as z:
        for it in z.infolist():
            name = it.filename
            if not name.startswith('assets/www/') or it.is_dir():
                continue
            rel = name[len('assets/www/'):]
            if rel == 'index.html':
                continue
            dest = os.path.join(OUT, rel)
            d = os.path.dirname(dest)
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            # 18 Dec 2026: an earlier bundle carried `notes` as a FILE (the landing page) while
            # this tree needs `notes` as a DIRECTORY for the chapter PDFs. Writing the file over
            # the directory raised IsADirectoryError and the whole asset build died. The landing
            # page belongs at notes/index.html, which is what the comment above always meant.
            if os.path.isdir(dest):
                dest = os.path.join(dest, 'index.html')
            with z.open(it) as src, open(dest, 'wb') as dst:
                dst.write(src.read())
            n += 1
    print('carried over %d asset files' % n)


def sync_drama():
    """Pull the drama player from the live site.

    assets/www/drama/drama.js is carried over from the previous APK by pull_previous_assets(),
    so without this it keeps whatever player that APK shipped - which is how the app ended up
    with an old player after the site was fixed. The site is the only source of truth here.
    """
    url = SITE + '/drama/drama.js?cb=%d' % int(__import__('time').time() * 1000)
    body = get(url)
    if not body or 'MYEDrama' not in body or body.lstrip().lower().startswith(('<!doctype', '<html')):
        raise SystemExit('BUILD BLOCKED: %s did not return the drama player' % url)
    dest = os.path.join(OUT, 'drama', 'drama.js')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        f.write(body)
    with open(dest, encoding='utf-8') as f:
        on_disk = f.read()
    if on_disk != body:
        raise SystemExit('BUILD BLOCKED: bundled drama.js does not match the live file')
    print('drama.js synced from the site (%d bytes, sha256 %s)'
          % (len(body.encode()), __import__('hashlib').sha256(on_disk.encode()).hexdigest()))


def main():
    os.makedirs(OUT, exist_ok=True)
    html = get(SITE + '/')
    app = get(SITE + '/js/app.js')

    m = re.search(r'<script src="/js/app\.js\?v=[0-9a-f]+"[^>]*>', html)
    if not m:
        print('app.js tag not found in index.html', file=sys.stderr)
        return 1
    html = html[:m.start()] + '<script>' + app + '</script>' + html[m.end():]

    def css_inline(mo):
        try:
            return '<style>' + get(SITE + '/' + mo.group(1).lstrip('/')) + '</style>'
        except Exception as e:
            print('css skip %s: %s' % (mo.group(1), e), file=sys.stderr)
            return mo.group(0)

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', css_inline, html)

    # service worker API is unavailable on file://
    stub = ('<script>if(/^file:/.test(location.protocol)){try{var __sw={register:function(){return new Promise(function(){})},'
            'getRegistrations:function(){return Promise.resolve([])},getRegistration:function(){return Promise.resolve(null)},'
            'ready:new Promise(function(){}),controller:null,addEventListener:function(){},removeEventListener:function(){}};'
            'Object.defineProperty(navigator,"serviceWorker",{get:function(){return __sw},configurable:true});}catch(e){}}</script>')
    i = html.find('<head>')
    html = html[:i + 6] + stub + html[i + 6:]

    # a bundled build does not carry every data chunk; a missing one must not throw
    old_chunk = 's.onerror=()=>rej(new Error("chunk load failed: "+u))'
    if old_chunk in html:
        html = html.replace(old_chunk, 's.onerror=()=>{try{res()}catch(_){}}')

    # a missing file under file:// is expected, not an error worth logging
    old_dd = 'if(e&&e.target&&e.target!==window&&(e.target.src||e.target.href)){var t=e.target;'
    if old_dd in html:
        html = html.replace(old_dd, 'if(e&&e.target&&e.target!==window&&(e.target.src||e.target.href)){if(/^file:/.test(location.protocol))return "";var t=e.target;')
    old_note = 'function note(m){try{var s=dd(m);window.__mmErr.push(s.slice(0,200));'
    if old_note in html:
        html = html.replace(old_note, 'function note(m){try{var s=dd(m);if(!s)return;window.__mmErr.push(s.slice(0,200));')

    # THE RUNTIME ERROR REPORTER MUST BE IN THE BUNDLE. Measured 16 Dec 2026 on the served
    # APK: assets/www/index.html carried no err.js tag and there was no assets/www/js/err.js
    # member at all, so Android has never reported a single error while the site, the bot and
    # Windows all have. The site's reporter is live and proven; the app needs to CARRY it, not
    # to grow its own. Inlined rather than copied, so there is no second file to go missing:
    # under file:// a separate <script src> would not resolve anyway.
    # The build REFUSES rather than warns - a reporter that silently vanishes again on the
    # next snapshot is the same fault with a longer fuse.
    err_tag = re.search(r'<script[^>]+src="/js/err\.js[^"]*"[^>]*>\s*</script>', html)
    if not err_tag:
        print('BUILD BLOCKED: index.html carries no /js/err.js tag, so the bundled app would '
              'ship with no runtime error reporter', file=sys.stderr)
        return 1
    err_js = get(SITE + '/js/err.js')
    if len(err_js) < 2000 or 'runtime error reporter' not in err_js:
        print('BUILD BLOCKED: /js/err.js came back %d bytes and does not look like the '
              'reporter (expected the site\'s own file)' % len(err_js), file=sys.stderr)
        return 1
    html = html[:err_tag.start()] + '<script>' + err_js + '</script>' + html[err_tag.end():]
    print('err.js inlined from the site (%d bytes)' % len(err_js.encode()))

    data = get(SITE + '/practical/data.json')
    cat = get(SITE + '/practical/catalog.json')
    # 18 Dec 2026: the two files the app needs before it can answer "is this free?" and "what are
    # the prices?". Under file:// fetch() is refused outright, so a packaged build without them
    # inline had no config at all - which is how the pay gate came to treat every section as paid.
    rcfg = get(SITE + '/remote-config.json')
    pparts = get(SITE + '/data/paid-parts.json')
    shim = ('<script>window.__OFF={"/practical/data.json":' + data + ',"/practical/catalog.json":' + cat
            + ',"/remote-config.json":' + rcfg + ',"/data/paid-parts.json":' + pparts + '};'
            '(function(){if(!/^file:/.test(location.protocol))return;var of=window.fetch;'
            'window.fetch=function(u,o){try{var s=String((u&&u.url)||u).replace(/^https?:\\/\\/[^\\/]+/,"");'
            'var k="/"+s.replace(/^\\.?\\//,"");var q=k.split("?")[0];'
            'if(Object.prototype.hasOwnProperty.call(window.__OFF,q))return Promise.resolve(new Response(JSON.stringify(window.__OFF[q]),{status:200,headers:{"Content-Type":"application/json"}}))}catch(e){}'
            'return of.apply(this,arguments)};'
            'document.addEventListener("click",function(e){try{var a=e.target&&e.target.closest?e.target.closest("a[href]"):null;if(!a)return;'
            'var h=a.getAttribute("href")||"";if(h.charAt(0)!=="/")return;if(h.slice(0,2)==="//")return;'
            'e.preventDefault();var t=h.slice(1);if(!t)t="index.html";else if(t.slice(-1)==="/")t+="index.html";'
            'else if(!/\.[a-z0-9]{2,5}$/i.test(t))t+=".html";'
            'location.href=t}catch(x){}},true);})();</script>')
    j = html.find('</head>')
    html = html[:j] + shim + html[j:]

    # Read the assembled page back and prove the reporter is in it. A build that writes a page
    # and never checks what it wrote is how the 13 December snapshot shipped without one.
    if 'runtime error reporter' not in html or 'src="/js/err.js' in html:
        print('BUILD BLOCKED: the assembled index.html does not carry the inlined reporter',
              file=sys.stderr)
        return 1

    path = os.path.join(OUT, 'index.html')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('wrote %s (%d bytes)' % (path, len(html.encode())))
    pull_previous_assets()
    sync_drama()
    sync_content()
    return 0


if __name__ == '__main__':
    sys.exit(main())
