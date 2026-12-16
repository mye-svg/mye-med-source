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


def pull_previous_assets():
    """Carry the bundled content tree over from the previous published APK."""
    url = os.environ.get('MYE_PREV_APK_URL', '')
    if not url:
        print('MYE_PREV_APK_URL not set - only the page will be bundled')
        return
    import tempfile, zipfile
    tmp = os.path.join(tempfile.gettempdir(), 'prev.apk')
    print('downloading previous APK: ' + url)
    urllib.request.urlretrieve(url, tmp)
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
    shim = ('<script>window.__OFF={"/practical/data.json":' + data + ',"/practical/catalog.json":' + cat + '};'
            '(function(){if(!/^file:/.test(location.protocol))return;var of=window.fetch;'
            'window.fetch=function(u,o){try{var s=String((u&&u.url)||u).replace(/^https?:\\/\\/[^\\/]+/,"");'
            'var k="/"+s.replace(/^\\.?\\//,"");var q=k.split("?")[0];'
            'if(Object.prototype.hasOwnProperty.call(window.__OFF,q))return Promise.resolve(new Response(JSON.stringify(window.__OFF[q]),{status:200,headers:{"Content-Type":"application/json"}}))}catch(e){}'
            'return of.apply(this,arguments)};})();</script>')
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
    return 0


if __name__ == '__main__':
    sys.exit(main())
