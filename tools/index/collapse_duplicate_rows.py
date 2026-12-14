"""Collapse duplicate lesson rows that resolve to the same bytes, and leave the rest alone.

Two rows for one lesson number are only one lesson if they are the same file. Measured on 2026-12-14:
phys ch1 p1 rows 1 and 19 are both 2,807,003 bytes, one lesson twice. phys ch2 p3 rows 1 and 19 are
1,983,133 and 220,208 bytes: the served lesson and a pack stub, two different things wearing one
lesson number. Collapsing the second would delete a row that points at the real file.
"""
import hashlib
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_index import Resolver  # noqa: E402
from measure import measure  # noqa: E402

ROOT = '/tmp/prodF'
DL = re.compile(r'-L(\d+)\.pdf$', re.I)
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)


def row_lesson(r):
    for rx in (DL, EN):
        m = rx.search(r.get('en') or '')
        if m:
            return int(m.group(1))
    return None


def content(subject, ch, pn, row):
    """(sha256, bytes) of the file a row names, from the tree or the part's zip."""
    r = Resolver(ROOT, subject)
    try:
        path, tmp = r.find(row.get('en'), ch, pn)
        if not path:
            return None
        with open(path, 'rb') as f:
            data = f.read()
        if tmp:
            os.unlink(path)
        return hashlib.sha256(data).hexdigest(), len(data)
    finally:
        r.close()


def main(write):
    report = {'collapsed': [], 'different_bytes': []}
    rows_before = rows_after = 0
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
                by = {}
                for r in rows:
                    by.setdefault(row_lesson(r), []).append(r)
                if not any(len(v) > 1 for v in by.values()):
                    continue
                keep = []
                drop = set()
                for num, group in by.items():
                    if len(group) == 1:
                        keep.extend(group)
                        continue
                    hashes = {}
                    for r in group:
                        c = content(subject, ch, pn, r)
                        hashes[id(r)] = c
                    same = {}
                    for r in group:
                        c = hashes[id(r)]
                        same.setdefault(c[0] if c else None, []).append(r)
                    for h, grp in same.items():
                        if len(grp) == 1:
                            keep.append(grp[0])
                            continue
                        if h is None:
                            report['different_bytes'].append({
                                'part': '%s ch%s p%s' % (subject, ch, pn), 'lesson': num,
                                'rows': [g.get('n') for g in grp], 'reason': 'no file resolves'})
                            keep.extend(grp)
                            continue
                        # same bytes: keep the row whose path is the pack's own member
                        member = [g for g in grp if not (g.get('en') or '').startswith('/')]
                        survivor = member[0] if member else grp[0]
                        keep.append(survivor)
                        for g in grp:
                            if g is not survivor:
                                drop.add(id(g))
                        report['collapsed'].append({
                            'part': '%s ch%s p%s' % (subject, ch, pn), 'lesson': num,
                            'kept': survivor.get('en'), 'dropped': [g.get('en') for g in grp if g is not survivor],
                            'bytes': hashes[id(survivor)][1]})
                    if len(same) > 1:
                        report['different_bytes'].append({
                            'part': '%s ch%s p%s' % (subject, ch, pn), 'lesson': num,
                            'rows': [g.get('n') for g in group],
                            'sizes': [hashes[id(g)][1] if hashes[id(g)] else None for g in group],
                            'paths': [g.get('en') for g in group]})
                if drop:
                    rows_before += len(rows)
                    kept = [r for r in rows if id(r) not in drop]
                    pv['lessons'] = kept
                    rows_after += len(kept)
                    changed = True
        if write and changed:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
                f.write('\n')
    print('rows in affected parts before %d, after %d, collapsed %d'
          % (rows_before, rows_after, sum(1 for _ in report['collapsed'])))
    print('groups left alone because the bytes differ: %d' % len(report['different_bytes']))
    for d in report['different_bytes'][:10]:
        print('   %-16s lesson %-3s rows %s sizes %s' % (d['part'], d['lesson'], d['rows'], d.get('sizes')))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'duplicate-rows-result.json'), 'w') as f:
        json.dump(report, f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main('--write' in sys.argv)
