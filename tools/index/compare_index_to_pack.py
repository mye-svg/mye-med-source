"""Compare every index row's title with what the pack actually holds, part by part.

For each part: the pack's lesson files (Lessons/L<nn>_<topic>_EN.pdf), the pack's own lessons.json
titles, and the index rows. A row title is matched against the pack title for the same lesson number
and against the topic carried in the file name, after stripping "Lesson N", folding plurals and
ignoring punctuation and case. A row that matches neither is reported with the question answered: what
the pack calls that lesson, or that no such lesson exists.
"""
import json
import os
import re
import zipfile

ROOT = os.environ.get('MYE_MIRROR', '/tmp/prodF')
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)
DL = re.compile(r'-L(\d+)\.pdf$', re.I)


def norm(t):
    t = (t or '').lower()
    t = re.sub(r'^lesson\s*\d+\s*[:\-\.]?\s*', '', t)
    t = re.sub(r'[^a-z0-9 ]', ' ', t)
    t = re.sub(r'\b(\w{4,})s\b', r'\1', t)
    return re.sub(r'\s+', ' ', t).strip()


def tokens(t):
    return set(w for w in norm(t).split() if len(w) > 3)


def close(a, b):
    """Same lesson by title: one is a subset of the other, or they share most of their words."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    if ta <= tb or tb <= ta:
        return True
    return len(ta & tb) / float(min(len(ta), len(tb))) >= 0.6


def row_lesson(r):
    for rx in (DL, EN):
        m = rx.search(r.get('en') or '')
        if m:
            return int(m.group(1))
    return None


def topic_from_file(name):
    base = os.path.basename(name or '')
    base = re.sub(r'\.pdf$', '', base, flags=re.I)
    base = re.sub(r'^L\d+[_-]?', '', base)
    base = re.sub(r'_EN$', '', base)
    return base.replace('_', ' ')


report = []
for fname in sorted(os.listdir(os.path.join(ROOT, 'packs', 'index'))):
    if not fname.endswith('.json') or fname.endswith('-planned.json'):
        continue
    subject = fname[:-5]
    idx = json.load(open(os.path.join(ROOT, 'packs', 'index', fname), encoding='utf-8'))
    if 'chapters' not in idx:
        continue
    for ch, cv in (idx.get('chapters') or {}).items():
        for pn, pv in (cv.get('parts') or {}).items():
            rows = pv.get('lessons') or []
            if not rows:
                continue
            zp = os.path.join(ROOT, 'packs', '%s-ch%s-p%s.zip' % (subject, ch, pn))
            if not os.path.exists(zp):
                report.append({'part': '%s ch%s p%s' % (subject, ch, pn), 'kind': 'no pack',
                               'rows': len(rows)})
                continue
            z = zipfile.ZipFile(zp)
            files = {}
            for n in z.namelist():
                m = EN.search(n)
                if m:
                    files[int(m.group(1))] = n
            titles = []
            lj = [n for n in z.namelist() if n.lower().endswith('lessons.json')]
            if lj:
                d = json.loads(z.read(lj[0]).decode())
                titles = [r.get('title_en') or r.get('title') for r in (d.get('lessons') if isinstance(d, dict) else d)]
            bad = []
            for r in rows:
                num = row_lesson(r)
                t = r.get('title_en')
                pack_title = titles[num - 1] if num and 0 < num <= len(titles) else None
                file_title = topic_from_file(files.get(num)) if num in files else None
                ok = any(close(t, x) for x in (pack_title, file_title) if x)
                if not ok:
                    # is the row's title a lesson the pack holds under another number?
                    alt = None
                    for n2, path2 in files.items():
                        if close(t, topic_from_file(path2)):
                            alt = (n2, path2)
                            break
                    bad.append({'row_n': r.get('n'), 'title': t, 'file': r.get('en'),
                                'lesson_number': num,
                                'in_pack': num in files,
                                'pack_member': files.get(num),
                                'pack_title_for_that_number': pack_title,
                                'file_topic_for_that_number': file_title,
                                'same_title_at_another_number': alt})
            if len(rows) != len(files):
                report.append({'part': '%s ch%s p%s' % (subject, ch, pn), 'kind': 'count',
                               'rows': len(rows), 'pack_files': len(files),
                               'pack_titles': len(titles)})
            if bad:
                report.append({'part': '%s ch%s p%s' % (subject, ch, pn), 'kind': 'titles',
                               'rows': len(rows), 'pack_files': len(files), 'unmatched': bad})

titles_bad = sum(len(r['unmatched']) for r in report if r['kind'] == 'titles')
counts_bad = sum(1 for r in report if r['kind'] == 'count')
nopack = sum(1 for r in report if r['kind'] == 'no pack')
print('parts with a pack:', sum(1 for r in report if r['kind'] != 'no pack') + 0)
print('parts with a count difference:', counts_bad)
print('parts with no pack in the tree:', nopack)
print('rows whose title matches no pack lesson:', titles_bad)
print()
for r in report:
    if r['kind'] == 'titles':
        print('== %s  rows %d, pack files %d, unmatched %d' % (r['part'], r['rows'], r['pack_files'], len(r['unmatched'])))
        for u in r['unmatched']:
            print('   row n=%-3s lesson#%-3s in_pack=%-5s title=%r' % (u['row_n'], u['lesson_number'], u['in_pack'], (u['title'] or '')[:70]))
            print('        pack calls it: %r | file: %s' % ((u['pack_title_for_that_number'] or u['file_topic_for_that_number'] or '-')[:70], (u['pack_member'] or '-')[:60]))
            if u['same_title_at_another_number']:
                print('        the same title exists at lesson %s: %s' % (u['same_title_at_another_number'][0], u['same_title_at_another_number'][1]))
    elif r['kind'] in ('count', 'no pack'):
        print('== %s  %s: rows %s pack files %s titles %s' % (r['part'], r['kind'], r['rows'], r.get('pack_files'), r.get('pack_titles')))

json.dump(report, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index-vs-pack.json'), 'w'), indent=1)
