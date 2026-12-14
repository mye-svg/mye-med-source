"""Collapse duplicate lesson rows using the evidence the files themselves carry.

Two rows for one lesson number are one lesson only when the files agree. Three cases, decided on
2026-12-14 by the shape of the content rather than by size or name:

  1. Same bytes: one file, two paths. Collapse, keeping the pack's own path.
  2. One file's text contains the other's: the shorter is a stub, an extract or a partial build. Keep
     the longer, drop the shorter, record both character counts.
  3. Neither contains the other: two editions of the lesson. Keep the row that names the pack member
     (`Lessons/L0x_...`), because that is the path every future build overwrites, and flag the other
     as an orphan with both files, sizes, page counts and first paragraphs so a human can tell them
     apart. Nothing is deleted from disk in any case: this is an index decision.

Rows whose path carries no lesson number are not grouped at all. Grouping them invented duplicates in
chest ch5 p2 and p3, where /dl/chest-ch5-p2-01.pdf and up are six distinct lessons.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_index import Resolver  # noqa: E402

ROOT = os.environ.get("MYE_MIRROR", "/tmp/prodF")
DL = re.compile(r'-L(\d+)\.pdf$', re.I)
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)


def row_lesson(r):
    for rx in (DL, EN):
        m = rx.search(r.get('en') or '')
        if m:
            return int(m.group(1))
    return None


def pages_of(path):
    out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
    m = re.search(r'^Pages:\s+(\d+)', out, re.M)
    return int(m.group(1)) if m else None


def text_of(path):
    import pymupdf
    doc = pymupdf.open(path)
    try:
        return re.sub(r'\s+', ' ', "\n".join(p.get_text() for p in doc)).strip()
    finally:
        doc.close()


def inspect_row(subject, ch, pn, row):
    r = Resolver(ROOT, subject)
    try:
        path, tmp = r.find(row.get('en'), ch, pn)
        if not path:
            return {'row': row, 'sha': None}
        with open(path, 'rb') as f:
            data = f.read()
        info = {'row': row, 'sha': hashlib.sha256(data).hexdigest(), 'size': len(data),
                'pages': pages_of(path), 'text': text_of(path), 'path': row.get('en')}
        if tmp:
            os.unlink(path)
        return info
    finally:
        r.close()


def main(write):
    report = {'same_bytes': [], 'containment': [], 'text_identical': [], 'orphans': []}
    before = after = 0
    for name in sorted(os.listdir(os.path.join(ROOT, 'packs', 'index'))):
        if not name.endswith('.json') or name.endswith('-planned.json'):
            continue
        subject = name[:-5]
        path = os.path.join(ROOT, 'packs', 'index', name)
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        changed = False
        for ch, cv in (data.get('chapters') or {}).items():
            for pn, pv in (cv.get('parts') or {}).items():
                rows = pv.get('lessons') or []
                if not rows:
                    continue
                groups = {}
                for r in rows:
                    n = row_lesson(r)
                    if n is None:
                        continue
                    groups.setdefault(n, []).append(r)
                if not any(len(v) > 1 for v in groups.values()):
                    continue
                drop = set()
                for num, group in groups.items():
                    if len(group) < 2:
                        continue
                    infos = [inspect_row(subject, ch, pn, r) for r in group]
                    part = '%s ch%s p%s' % (subject, ch, pn)
                    if all(i['sha'] and i['sha'] == infos[0]['sha'] for i in infos):
                        keep = next((i for i in infos if not (i['path'] or '').startswith('/')), infos[0])
                        # The surviving row carries the lesson number its file is for, not the row
                        # number it happened to hold: phys ch1 p1 lesson 1 stays lesson 1 even though
                        # the row pointing at the pack member was numbered 19.
                        keep['row']['n'] = num
                        for i in infos:
                            if i is not keep:
                                drop.add(id(i['row']))
                        report['same_bytes'].append({'part': part, 'lesson': num, 'kept': keep['path'],
                                                     'dropped': [i['path'] for i in infos if i is not keep],
                                                     'bytes': keep['size']})
                        continue
                    # containment: the longest text that contains every other text wins
                    longest = max(infos, key=lambda i: len(i.get('text') or ''))
                    contained = [i for i in infos if i is not longest and (i.get('text') or '') in (longest.get('text') or '')]
                    if len(contained) == len(infos) - 1:
                        for i in contained:
                            drop.add(id(i['row']))
                        report['containment'].append({'part': part, 'lesson': num, 'kept': longest['path'],
                                                      'kept_chars': len(longest['text']),
                                                      'dropped': [{'path': i['path'], 'chars': len(i.get('text') or ''),
                                                                   'bytes': i['size'], 'pages': i['pages']} for i in contained]})
                        continue
                    identical = [i for i in infos if (i.get('text') or '') == (infos[0].get('text') or '')]
                    if len(identical) == len(infos):
                        keep = next((i for i in infos if not (i['path'] or '').startswith('/')), infos[0])
                        for i in infos:
                            if i is not keep:
                                drop.add(id(i['row']))
                        report['text_identical'].append({'part': part, 'lesson': num, 'kept': keep['path'],
                                                         'dropped': [i['path'] for i in infos if i is not keep]})
                        continue
                    keep = next((i for i in infos if not (i['path'] or '').startswith('/')), longest)
                    for i in infos:
                        if i is not keep:
                            report['orphans'].append({
                                'part': part, 'lesson': num, 'kept': keep['path'],
                                'orphan': i['path'], 'kept_bytes': keep['size'], 'orphan_bytes': i['size'],
                                'kept_pages': keep['pages'], 'orphan_pages': i['pages'],
                                'kept_chars': len(keep.get('text') or ''), 'orphan_chars': len(i.get('text') or ''),
                                'kept_first_paragraph': (keep.get('text') or '')[:220],
                                'orphan_first_paragraph': (i.get('text') or '')[:220]})
                if drop:
                    before += len(rows)
                    kept = [r for r in rows if id(r) not in drop]
                    pv['lessons'] = kept
                    after += len(kept)
                    changed = True
        if write and changed:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
                f.write('\n')
    print('affected rows before %d, after %d' % (before, after))
    print('collapsed because the bytes are identical:', len(report['same_bytes']))
    print('collapsed because one text contains the other:', len(report['containment']))
    print('collapsed because the texts are identical but the bytes differ:', len(report['text_identical']))
    print('kept on the pack path with the other flagged as an orphan:', len(report['orphans']))
    for o in report['orphans'][:6]:
        print('   %-16s lesson %-3s keep %-40s %s B / %s p  orphan %-40s %s B / %s p'
              % (o['part'], o['lesson'], o['kept'][:40], o['kept_bytes'], o['kept_pages'],
                 o['orphan'][:40], o['orphan_bytes'], o['orphan_pages']))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'duplicate-rows-result.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('report ->', out)


if __name__ == '__main__':
    main('--write' in sys.argv)
