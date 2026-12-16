#!/usr/bin/env python3
"""Derive lesson rows from what is actually published under /dl/.

The pack indexes undercount (physiology ch1 p1 listed 10 of 18; chest ch3 p1 listed 1 of 4),
which is how published lessons ended up with no row in the app. This script reads the lesson
PDFs that exist in /dl/, reads each file's own first page for its title, and regenerates
   - the lesson rows in packs/index/<subject>.json (n, title_en, en -> /dl/...)
   - the rows in js/lesson-map.js
so the map follows the content instead of the other way round. Idempotent: run it any time.
"""
import json, os, re, subprocess, sys

MIRROR = os.environ.get('MYE_MIRROR', '/tmp/prodU')
NOADD = '--no-add' in sys.argv   # never invent a row for a file that has none
unlisted = []
DL = os.path.join(MIRROR, 'dl')
IDX = os.path.join(MIRROR, 'packs', 'index')
MAP = os.path.join(MIRROR, 'js', 'lesson-map.js')
FILE_RE = re.compile(r'^([a-z]+)-ch(\d+)-p(\d+)-L(\d+)\.pdf$')
HDR_RE = re.compile(r'MYE_N\s+(.+?)\s*·\s*PART\s*(\d+)\s*·\s*LESSON\s*(\d+)\s+(.+?)\s+\d+\s*parts', re.S | re.I)

def page1(path):
    try:
        return subprocess.run(['pdftotext', '-f', '1', '-l', '1', path, '-'],
                              capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ''

def pages_of(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=20).stdout
        for ln in out.splitlines():
            if ln.lower().startswith('pages:'):
                return int(ln.split(':')[1].strip())
    except Exception:
        pass
    return 0

def title_of(path):
    t = ' '.join(page1(path).split())
    m = HDR_RE.search(t)
    if m:
        return m.group(4).strip(' ·-')
    return None

def main():
    files = {}
    for f in sorted(os.listdir(DL)):
        m = FILE_RE.match(f)
        if m:
            subj, ch, part, n = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
            files.setdefault((subj, ch, part), {})[n] = f

    idx_cache, added, retitled, missing_title = {}, [], [], []
    for (subj, ch, part), lessons in sorted(files.items()):
        ipath = os.path.join(IDX, subj + '.json')
        if ipath not in idx_cache:
            if not os.path.exists(ipath):
                print('SKIP %s: no index file' % subj)
                idx_cache[ipath] = None
                continue
            idx_cache[ipath] = json.load(open(ipath, encoding='utf-8'))
        d = idx_cache[ipath]
        if d is None:
            continue
        node = ((d.get('chapters') or {}).get(str(ch)) or {}).get('parts', {}).get(str(part))
        if node is None:
            print('MISS %s-ch%d-p%d: the chapter has no part %d in the index' % (subj, ch, part, part))
            continue
        rows = node.setdefault('lessons', [])
        have = {L.get('n'): L for L in rows}
        for n, fname in sorted(lessons.items()):
            en = '/dl/' + fname
            if n in have:
                if have[n].get('en') != en:
                    have[n]['en'] = en
                # A row's title must be the title the file prints on page 1, always - not only
                # when the row happens to have no title yet. Filling blanks left six rows in
                # phys ch3 p3 describing a different lesson than the PDF behind them.
                t = title_of(os.path.join(DL, fname))
                if t:
                    if have[n].get('title_en') != t:
                        retitled.append((subj, ch, part, n, have[n].get('title_en'), t))
                        have[n]['title_en'] = t
                else:
                    missing_title.append('%s-ch%d-p%d-L%d' % (subj, ch, part, n))
                continue
            if NOADD:
                unlisted.append('%s-ch%d-p%d-L%d' % (subj, ch, part, n))
                continue
            t = title_of(os.path.join(DL, fname))
            if not t:
                missing_title.append('%s-ch%d-p%d-L%d' % (subj, ch, part, n))
                t = 'Lesson %d' % n
            rows.append({'n': n, 'title_en': t, 'en': en})
            added.append('%s-ch%d-p%d-L%d' % (subj, ch, part, n))
        rows.sort(key=lambda x: x.get('n') or 0)

    for ipath, d in idx_cache.items():
        if d is not None:
            json.dump(d, open(ipath, 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)

    # lesson-map.js: rebuild the rows of every part that has published files
    src = open(MAP, encoding='utf-8').read()
    i = src.index('window.__LMAP={') + len('window.__LMAP=')
    m = re.search(r'\n\};\s*\nwindow\.__LMAPF', src)
    head = src[:src.index('window.__LMAP={')]
    tail = src[m.end() - len('window.__LMAPF'):]
    lmap = json.loads(src[i:m.start() + 2])
    for (subj, ch, part), lessons in sorted(files.items()):
        key = '%s-ch%d-p%d' % (subj, ch, part)
        want = {}
        ipath = os.path.join(IDX, subj + '.json')
        d = idx_cache.get(ipath)
        node = (((d or {}).get('chapters') or {}).get(str(ch)) or {}).get('parts', {}).get(str(part)) or {}
        for L in node.get('lessons') or []:
            if L.get('en', '').startswith('/dl/'):
                want[L['n']] = {'n': L['n'], 'u': L['en'], 't': L.get('title_en') or 'Lesson %d' % L['n']}
        for n, fname in lessons.items():
            if NOADD and n not in want:
                continue
            want.setdefault(n, {'n': n, 'u': '/dl/' + fname, 't': 'Lesson %d' % n})
        lmap[key] = [want[k] for k in sorted(want)]
    keys = sorted(lmap.keys())
    out = [head + 'window.__LMAP={\n']
    for ki, k in enumerate(keys):
        out.append(' "%s":[\n' % k)
        arr = lmap[k]
        for ei, e in enumerate(arr):
            out.append('  {"n": %d, "u": "%s", "t": %s}%s\n' % (
                e['n'], e['u'], json.dumps(e['t'], ensure_ascii=False), (',' if ei < len(arr) - 1 else '')))
        out.append(' ]%s\n' % ('' if ki == len(keys) - 1 else ','))
    out.append('};\n')
    open(MAP, 'w', encoding='utf-8').write(''.join(out) + tail)

    # published-lesson inventory, written on every deploy so it can never drift from /dl
    inv = []
    for (subj, ch, part), lessons in sorted(files.items()):
        ipath = os.path.join(IDX, subj + '.json')
        d = idx_cache.get(ipath) or {}
        node = ((d.get('chapters') or {}).get(str(ch)) or {}).get('parts', {}).get(str(part)) or {}
        titles = {L.get('n'): L.get('title_en') for L in node.get('lessons') or []}
        for n, fname in sorted(lessons.items()):
            if NOADD and n not in titles:
                continue
            fp = os.path.join(DL, fname)
            inv.append({'id': '%s-ch%d-p%d-L%d' % (subj, ch, part, n), 'subject': subj,
                        'chapter': ch, 'part': part, 'lesson': n,
                        'title': titles.get(n) or '', 'file': '/dl/' + fname,
                        'bytes': os.path.getsize(fp), 'pages': pages_of(fp)})
    inv_path = os.path.join(MIRROR, 'lessons.json')
    # 16 Dec 2026: the live file said count 177 over 180 rows. Whatever wrote the extra rows, a
    # catalogue that reports a number other than the one it is carrying is the same defect as a
    # manifest that records what was found instead of what was placed. So the count is taken from
    # the array in the same object that is written, and read back after the write to prove it.
    payload = {'generated_by': 'tools/sync_lesson_rows.py', 'lessons': inv}
    payload['count'] = len(payload['lessons'])
    with open(inv_path, 'w', encoding='utf-8') as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    _back = json.load(open(inv_path, encoding='utf-8'))
    if _back.get('count') != len(_back.get('lessons') or []):
        raise SystemExit('lessons.json count %r disagrees with %d rows; refusing to continue'
                         % (_back.get('count'), len(_back.get('lessons') or [])))
    print('inventory written: %s (%d lessons)' % (inv_path, len(inv)))

    total_files = sum(len(v) for v in files.values())
    total_rows = sum(len(v) for v in lmap.values())
    print('published lesson PDFs: %d' % total_files)
    print('rows in lesson-map.js: %d across %d parts' % (total_rows, len(lmap)))
    print('rows added this run: %d %s' % (len(added), added[:12]))
    if retitled:
        print('titles corrected from the PDFs: %d' % len(retitled))
        for r in retitled:
            print('  %s-ch%d-p%d-L%d  %r -> %r' % r)
    if missing_title:
        print('no title found in the file (kept "Lesson N"): %s' % missing_title)
    if unlisted:
        print('FILES WITH NO ROW (not added; a row is a promise, so it is not invented): %d %s'
              % (len(unlisted), unlisted))
    if missing_title:
        print('ROWS WHOSE FILE HAS NO READABLE PAGE-1 TITLE: %d' % len(missing_title))
    if missing_title:
        return 2
    return 0 if total_files == total_rows else 1

if __name__ == '__main__':
    sys.exit(main())
