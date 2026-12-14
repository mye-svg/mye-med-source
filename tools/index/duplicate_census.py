import json, zipfile, re, os
root = '/tmp/prodF'
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)
DL = re.compile(r'-L(\d+)\.pdf$', re.I)


def row_lesson(r):
    for rx in (DL, EN):
        m = rx.search(r.get('en') or '')
        if m:
            return int(m.group(1))
    return None


out = []
for name in sorted(os.listdir(root + '/packs/index')):
    if not name.endswith('.json') or name.endswith('-planned.json'):
        continue
    subj = name[:-5]
    d = json.load(open(root + '/packs/index/' + name))
    for ch, cv in (d.get('chapters') or {}).items():
        for pn, pv in (cv.get('parts') or {}).items():
            rows = pv.get('lessons') or []
            if not rows:
                continue
            by = {}
            for r in rows:
                by.setdefault(row_lesson(r), []).append(r)
            extra = sum(len(v) - 1 for v in by.values() if len(v) > 1)
            if extra:
                out.append((subj, ch, pn, extra, len(rows), [k for k, v in by.items() if len(v) > 1]))
print('parts:', len(out), 'extras:', sum(o[3] for o in out))
for o in out:
    print('  %-8s ch%s p%s extra %2d rows %2d numbers %s' % o)
print()
d = json.load(open(root + '/packs/index/chest.json'))
for pn in ('2', '3'):
    rows = d['chapters']['5']['parts'][pn]['lessons']
    print('chest ch5 p%s paths:' % pn, [(r.get('n'), r.get('en')) for r in rows][:6])
