#!/usr/bin/env python3
"""Assemble app/src/main/assets/www from the live site.

The app serves this tree from assets over http://127.0.0.1:<port> (LocalServer), so the page can
use fetch/XHR, absolute paths and storage the way it does online. The page bundle and CSS are
inlined into index.html; the JSON payloads are NOT - they are written next to it as files
(practical/data.json, practical/catalog.json) and fetched normally, because inlining them meant
putting an 19 MB object literal in one script block, which ran V8 out of memory before first paint.

The base APK defaults to the one the site is actually shipping (version.json), and its sha256 is
checked against apkSha256. A build on the wrong base is a build of last week's shell, so this
fails loudly instead of warning and carrying on.
"""
import hashlib
import posixpath
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

SITE = os.environ.get('MYE_SITE', 'https://mye-med.pages.dev').rstrip('/')
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'app', 'src', 'main', 'assets', 'www')
UA = {'User-Agent': 'MYE_MED-build'}

# a payload bigger than this in the assembled page means something is being inlined that should be
# a file; the shell will not parse it on a phone
MAX_INDEX_BYTES = 12 * 1024 * 1024


def die(msg):
    print('make_assets: ' + msg, file=sys.stderr)
    raise SystemExit(1)


def get(url, depth=0):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        loc = e.headers.get('Location') if e.headers else None
        if e.code in (301, 302, 303, 307, 308) and loc and depth < 5:
            if not loc.startswith('http'):
                loc = SITE + loc
            return get(loc, depth + 1)
        raise


def get_text(url):
    return get(url).decode('utf-8')


def shipped_apk():
    """The APK the site is actually serving right now: url and sha256 from version.json."""
    v = json.loads(get_text(SITE + '/version.json'))
    url = v.get('apk') or ''
    if not url.startswith('http'):
        die('version.json has no apk url, so the base cannot be settled')
    return url, (v.get('apkSha256') or '').strip().lower(), v.get('versionName') or '?'


def fetch_base():
    url = os.environ.get('MYE_PREV_APK_URL', '').strip()
    want_sha, want_ver = '', '?'
    if not url:
        url, want_sha, want_ver = shipped_apk()
        print('base: the shipped APK %s (%s)' % (want_ver, url))
    else:
        print('base: MYE_PREV_APK_URL override ' + url)
        try:
            want_sha, want_ver = shipped_apk()[1:]
        except Exception as e:
            print('base: version.json unreadable (%s), the override is not checked' % e)
            want_sha = ''
    tmp = os.path.join(tempfile.mkdtemp(prefix='mye-base-'), 'base.apk')
    if url.startswith('file://'):
        with open(url[7:], 'rb') as s, open(tmp, 'wb') as d:
            d.write(s.read())
    else:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(tmp, 'wb') as d:
                d.write(r.read())
        except urllib.error.HTTPError as e:
            # the workflow hands over a private release asset url, and an anonymous fetch of one
            # answers 404 - which is how a build with a correct override still failed the assets
            # step. The shipped APK is the same file and is checked against apkSha256 below, so
            # fall back to it and say so rather than failing the build on an auth artefact.
            if not want_sha:
                die('the base APK could not be fetched (%s) and version.json gives nothing to check it against' % e)
            print('base: the override did not resolve (%s) - falling back to the shipped APK' % e)
            shipped_url = shipped_apk()[0]
            with urllib.request.urlopen(urllib.request.Request(shipped_url, headers=UA), timeout=300) as r, open(tmp, 'wb') as d:
                d.write(r.read())
    got = hashlib.sha256(open(tmp, 'rb').read()).hexdigest()
    print('base: %d bytes sha256 %s' % (os.path.getsize(tmp), got))
    if want_sha and got != want_sha:
        die('the base APK is not the one the site ships: sha256 %s != apkSha256 %s' % (got, want_sha))
    return tmp, want_ver


def pull_previous_assets(apk):
    n = 0
    with zipfile.ZipFile(apk) as z:
        names = [it for it in z.infolist()
                 if it.filename.startswith('assets/www/') and not it.is_dir()]
        if not names:
            die('the base APK carries no assets/www tree - wrong APK')
        # A name can be both a file and a directory in the same zip: the shipped APKs carry a
        # 4.8 KB page at assets/www/notes AND sixteen PDFs under assets/www/notes/. Writing both
        # fails with FileExistsError, so the directory wins - the files inside it are the content,
        # and the stray page is regenerated from the site anyway.
        prefixes = set()
        for it in names:
            parts = it.filename.split('/')
            for i in range(1, len(parts)):
                prefixes.add('/'.join(parts[:i]))
        for it in names:
            rel = it.filename[len('assets/www/'):]
            if rel == 'index.html':
                continue
            if it.filename in prefixes:
                print('base: skipped %s - a directory of that name carries the real files' % it.filename)
                continue
            dest = os.path.join(OUT, rel)
            d = os.path.dirname(dest)
            if d:
                os.makedirs(d, exist_ok=True)
            with z.open(it) as src, open(dest, 'wb') as dst:
                dst.write(src.read())
            n += 1
    print('base: carried over %d asset files' % n)
    if n < 100:
        die('only %d asset files came out of the base APK - that is not a usable tree' % n)
    return n


def write_payload(path_on_site, rel_dest):
    """A JSON payload goes next to index.html as a file; the page fetches it from the local server."""
    data = get(SITE + path_on_site)
    try:
        json.loads(data.decode('utf-8'))
    except Exception as e:
        die('%s is not valid JSON (%s)' % (path_on_site, e))
    dest = os.path.join(OUT, rel_dest)
    d = os.path.dirname(dest)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(data)
    print('payload: %s -> %s (%d bytes)' % (path_on_site, rel_dest, len(data)))
    return len(data)



def pull_referenced(html, css_seen):
    """Fetch every asset the page and its CSS point at, so the tree works with no network.

    The previous APK was never self-contained: index.html referenced /js/vplay.js, the /vendor
    fonts and friends, and the site supplied them at runtime. Offline those requests 404 and a
    section that needs one of them dies. Anything that cannot be fetched is listed and the build
    fails, because a tree that is silently incomplete looks fine until a student opens that page.
    """
    wanted = {}
    for m in re.finditer(r'(?:src|href)="([^"]+)"', html):
        wanted.setdefault(m.group(1), None)
    # the page also carries <style> blocks of its own, and the fonts are named there
    style_sheets = list(css_seen) + [('', t) for t in re.findall(r'<style[^>]*>(.*?)</style>', html, re.S)]
    for href, text in style_sheets:
        base = href.rsplit('/', 1)[0] if '/' in href else ''
        for m in re.finditer(r'url\(\s*[\'"]?([^\'")]+)[\'"]?\s*\)', text):
            u = m.group(1).strip()
            if not base or u.startswith(('/', 'http', 'data:', '#')):
                wanted.setdefault(u, None)
            else:
                wanted.setdefault(base + '/' + u, None)

    skip = ('http://', 'https://', '//', 'data:', '#', 'mailto:', 'javascript:', 'blob:', 'tel:', 'about:')
    # only real paths: the same attribute pattern also matches fragments of inline JavaScript
    # ("packs/'+esc(x)+'", "${x.img.f}"), which are not files
    ok_path = re.compile(r'^[A-Za-z0-9._~%/?=&\-]+$')
    missing, dead, wrote, kept = [], [], 0, 0
    for ref in sorted(wanted):
        if not ref or ref.startswith(skip) or not ok_path.match(ref):
            continue
        if ref.endswith('/'):
            continue
        rel = posixpath.normpath(ref.split('?')[0].split('#')[0].lstrip('/'))
        if not rel or rel == '.' or rel.startswith('..'):
            continue
        dest = os.path.join(OUT, rel)
        if os.path.isdir(dest):
            continue
        if os.path.exists(dest):
            kept += 1
            continue
        try:
            data = get(SITE + '/' + rel)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # the page names it but the site does not serve it: a dead reference, not a
                # copying failure. The live site boots without it, so it cannot block the build.
                dead.append(ref)
            else:
                missing.append('%s (HTTP %d)' % (ref, e.code))
            continue
        except Exception as e:
            missing.append('%s (%s)' % (ref, e))
            continue
        d = os.path.dirname(dest)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(dest, 'wb') as f:
            f.write(data)
        wrote += 1
    print('referenced: %d fetched, %d already in the base tree' % (wrote, kept))
    if dead:
        print('referenced: %d dead reference(s) - the page names them and the site 404s them too, '
              'so they are not in the app either:' % len(dead))
        for d in dead:
            print('  ' + d)
    if missing:
        die('the tree would be incomplete - %d referenced asset(s) could not be fetched:\n  %s'
            % (len(missing), '\n  '.join(missing)))



# Files the page loads by convention at runtime - it builds the URL in JavaScript, so no src/href
# in the markup names them and the reference pass cannot see them. They were found from the local
# server's 404 log while opening /#sakina on the assembled tree: without them that route ran V8 out
# of memory, with them it loads. Missing ones are fatal, like any other referenced asset.
RUNTIME_FILES = [
    'practical/ui.js',
    'data/qwhy-1.json',
    'data/lang-tts.json',
]


def pull_runtime_files():
    missing = []
    for rel in RUNTIME_FILES:
        dest = os.path.join(OUT, rel)
        if os.path.exists(dest):
            continue
        try:
            data = get(SITE + '/' + rel)
        except Exception as e:
            missing.append('%s (%s)' % (rel, e))
            continue
        d = os.path.dirname(dest)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(dest, 'wb') as f:
            f.write(data)
        print('runtime: %s (%d bytes)' % (rel, len(data)))
    if missing:
        die('the app would ask for these at runtime and they are not in the tree:\n  ' + '\n  '.join(missing))


def pull_check_list():
    """Fetch every path the build's own asset check looks for.

    check_assets.py decides what the app must carry by scanning the bundled page and JS for quoted
    paths like "vendor/pdf.min.js", plus a small REQUIRED_EXTRA list. Walking the markup's src/href
    attributes found only part of that, so the two disagreed and the build died at the last step
    with 456 paths the site serves and the APK did not. This uses check_assets' own pattern, so the
    fetcher and the checker cannot drift apart.

    One pass is not enough: a file fetched in a pass can itself name more paths, while the checker
    always runs over the finished tree. So this repeats until a pass adds nothing - otherwise the
    build dies at the last step on paths the first pass never saw (four vendor files, 9.0.88).
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check_assets

    wrote = added = 0
    kept = set()
    dead, missing = set(), set()
    for _pass in range(5):
        refs = set(check_assets.referenced(check_assets.page_text(check_assets.assets_root())))
        refs |= set(check_assets.REQUIRED_EXTRA)
        fetched_this_pass = 0
        for rel in sorted(refs):
            dest = os.path.join(OUT, rel)
            if os.path.isfile(dest):
                kept.add(rel)
                continue
            try:
                data = get(SITE + '/' + rel)
            except urllib.error.HTTPError as e:
                (dead if e.code == 404 else missing).add('%s (HTTP %d)' % (rel, e.code))
                continue
            except Exception as e:
                missing.add('%s (%s)' % (rel, e))
                continue
            d = os.path.dirname(dest)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(dest, 'wb') as f:
                f.write(data)
            wrote += 1
            fetched_this_pass += 1
            added += len(data)
        if fetched_this_pass == 0:
            break
    print('check list: %d fetched (%.1f MB) in %d pass(es), %d already carried, %d dead on the site'
          % (wrote, added / 1048576.0, _pass + 1, len(kept), len(dead)))
    if dead:
        print('check list: %d path(s) the page names and the site 404s - not in the app either' % len(dead))
    if missing:
        die('the build\'s own asset check would fail on these:\n  ' + '\n  '.join(sorted(missing)))


# Content that changes often is carried by the content archive (the zip the app syncs into
# filesDir/content, which LocalServer serves ahead of the APK's assets), not baked into the
# package: shipping it inside the APK made every content change a huge download.
ARCHIVE_PATHS = ['data/qpdf-0.js', 'data/qpdf-1.js', 'data/spdf-1.js', 'data/spart-0.js', 'data/spart-2.js', 'data/a3dsys-0.js', 'data/study-notes.json', 'practical/data.json']


def move_archive_payload_out():
    """Delete the archive payload from the APK tree; the content archive carries it."""
    removed = 0
    freed = 0
    for rel in ARCHIVE_PATHS:
        dest = os.path.join(OUT, rel)
        if os.path.isfile(dest):
            freed += os.path.getsize(dest)
            os.remove(dest)
            removed += 1
    print('archive: %d file(s) left out of the APK, %.1f MB carried by the content archive instead'
          % (removed, freed / 1048576.0))
    return removed

def sync_parts():
    """Pull the part list from the live site.

    data/spdfn.js holds the SPARTM rows - every part the page offers, with its real title. It is
    carried over from the previous APK by pull_previous_assets(), and pull_runtime_files() only
    fetches files that are missing, so the bundled list froze at whatever that APK shipped: on
    31 Dec 2026 it was 19 parts and 774 titles behind the live site, and the APK check that compares
    the two copies failed the build. Same shape as sync_drama(): the site is the only source.
    """
    url = SITE + '/data/spdfn.js?cb=%d' % int(__import__('time').time() * 1000)
    body = get_text(url)
    if not body or 'SPARTM' not in body or body.lstrip().lower().startswith(('<!doctype', '<html')):
        raise SystemExit('BUILD BLOCKED: %s did not return the part list' % url)
    dest = os.path.join(OUT, 'data', 'spdfn.js')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        f.write(body)
    print('parts: synced from the site (%d bytes)' % len(body))


def sync_drama():
    """Pull the drama player from the live site.

    assets/www/drama/drama.js is carried over from the previous APK by pull_previous_assets(),
    so without this it keeps whatever player that APK shipped - which is how the app ended up
    with an old player after the site was fixed. The site is the only source of truth here.
    """
    url = SITE + '/drama/drama.js?cb=%d' % int(__import__('time').time() * 1000)
    body = get_text(url)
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

PILL_SVG = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
            'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5z"/>'
            '<path d="M14 3v5h5"/><circle cx="9.5" cy="13" r="1"/>'
            '<path d="M8 18l2.5-3 2 2 1.5-2 2 3"/></svg>')

PILL_OLD = '<span class="mi">\U0001F6E0</span>'
PILL_NEW = '<span class="mi">' + PILL_SVG + '</span>'


def patch_pill_icon():
    """The file-tools menu pill carried a raw emoji, and the app renders emoji as a monochrome
    webfont in the accent colour: the hammer and wrench came out as a green sunburst, which is what
    Mohammed pointed at. Every other pill in that menu is an inline SVG. The file lives in the tree
    unpacked from the base APK, so the patch has to run after that, and it fails the build rather
    than passing quietly if the markup it targets is no longer there."""
    path = os.path.join(OUT, 'vendor', 'vstudio.js')
    if not os.path.isfile(path):
        print('pill: vendor/vstudio.js is not in the tree, nothing to patch')
        return
    with open(path, encoding='utf-8', errors='replace') as f:
        src = f.read()
    if PILL_OLD not in src:
        die('pill: the file-tools pill markup was not found in vendor/vstudio.js, so the icon patch '
            'did not apply - the site changed that line and this needs updating')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(src.replace(PILL_OLD, PILL_NEW, 1))
    print('pill: file-tools icon replaced with an inline SVG')


def main():
    os.makedirs(OUT, exist_ok=True)
    apk, ver = fetch_base()
    base_files = pull_previous_assets(apk)
    patch_pill_icon()

    html = get_text(SITE + '/')
    app = get_text(SITE + '/js/app.js')

    # the cache token is whatever the site uses today: hex, alnum, or a hashed filename
    m = re.search(r'<script src="/?js/app\.js(\?[^"]*)?"[^>]*>', html)
    if not m:
        die('app.js tag not found in index.html - the site markup changed, look at the tag before building')
    print('inline: %s (%d chars)' % (m.group(0)[:80], len(app)))
    html = html[:m.start()] + '<script>' + app + '</script>' + html[m.end():]

    css_seen = []

    def css_inline(mo):
        try:
            href = mo.group(1)
            text = get_text(SITE + '/' + href.lstrip('/'))
            css_seen.append((href, text))
            return '<style>' + text + '</style>'
        except Exception as e:
            print('css skip %s: %s' % (mo.group(1), e), file=sys.stderr)
            return mo.group(0)

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', css_inline, html)

    # service worker API is unavailable on file:// (the last-resort path)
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

    # on the last-resort file:// path a relative payload has no origin to resolve against: point it
    # at the site, which the WebView client already answers from these same assets
    rel = ('<script>if(/^file:/.test(location.protocol)){(function(){var f=window.fetch;'
           'window.fetch=function(u,o){try{var s=String((u&&u.url)||u);if(s.charAt(0)==="/")s="' + SITE + '"+s;}'
           'catch(e){}return f.call(this,s,o)};})()}</script>')
    j = html.find('</head>')
    html = html[:j] + rel + html[j:]

    pull_referenced(html, css_seen)
    pull_runtime_files()
    pull_check_list()
    # The payload normally rides the content archive instead of the APK. It may only leave the APK
    # once the archive that ships actually carries it: measured on 18 Dec 2026 the live archive was
    # 12 entries / 5.8 MB and carried none of these files, so a build made with the default would
    # drop 7 files the site's own pages fetch. MYE_KEEP_ARCHIVE_PAYLOAD=1 keeps them in the APK.
    if os.environ.get('MYE_KEEP_ARCHIVE_PAYLOAD') == '1':
        print('archive: payload kept in the APK (MYE_KEEP_ARCHIVE_PAYLOAD=1); the live content archive does not carry it yet')
        moved_out = 0
    else:
        moved_out = move_archive_payload_out()

    payload = 0
    payload += write_payload('/practical/data.json', 'practical/data.json')
    payload += write_payload('/practical/catalog.json', 'practical/catalog.json')
    sync_parts()
    sync_drama()

    path = os.path.join(OUT, 'index.html')
    raw = html.encode('utf-8')
    if len(raw) > MAX_INDEX_BYTES:
        die('index.html came out %d bytes (limit %d): something is being inlined that belongs in a file'
            % (len(raw), MAX_INDEX_BYTES))
    with open(path, 'wb') as f:
        f.write(raw)

    files = sum(len(fs) for _, _, fs in os.walk(OUT))
    total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(OUT) for f in fs)
    print('==== assembled from base %s' % ver)
    print('index.html   %d bytes' % len(raw))
    print('payload      %d bytes in 2 files (fetched, not inlined)' % payload)
    print('tree         %d files, %.1f MB' % (files, total / 1048576.0))
    # The archive step deliberately leaves ARCHIVE_PATHS out of the APK and the payload is written
    # back afterwards, so the tree can legitimately hold fewer files than the base it was assembled
    # from: comparing the two counts failed a correct build on 31 Dec 2026 while the payload was
    # present (practical/data.json, 19.5 MB). Check the payload landed, then compare the count with
    # what the assembler was told to include - the base, minus what it moved out, plus the payload.
    for rel in ('practical/data.json', 'practical/catalog.json'):
        f = os.path.join(OUT, rel)
        if not os.path.isfile(f) or os.path.getsize(f) == 0:
            die('the payload did not land: %s is missing or empty in the assembled tree' % rel)
    expected = base_files - moved_out + 2
    if files < expected:
        die('the assembled tree holds %d files, fewer than the %d the assembler was told to include '
            '(base %d, %d moved to the content archive, 2 payload files) - files went missing'
            % (files, expected, base_files, moved_out))
    print('make_assets: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
