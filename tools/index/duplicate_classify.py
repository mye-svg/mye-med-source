import json, os, re, zipfile
root = '/tmp/prodF'
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)
DL = re.compile(r'-L(\d+)\.pdf$', re.I)
BARE = re.compile(r'-(\d+)\.pdf$')


def row_lesson(r):
    p = r.get('en') or ''
    for rx in (DL, EN):
        m = rx.search(p)
        if m:
            return int(m.group(1))
    m = BARE.search(p)
    return int(m.group(1)) if m else None


def pack_files(subj, ch, pn):
    zp = '%s/packs/%s-ch%s-p%s.zip' % (root, subj, ch, pn)
    if not os.path.exists(zp):
        return {}
    z = zipfile.ZipFile(zp)
    by = {}
    for n in z.namelist():
        m = EN.search(n)
        if m:
            by.setdefault(int(m.group(1)), []).append(n)
    return by


rows_report = []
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
            dup = {k: v for k, v in by.items() if len(v) > 1}
            if not dup:
                continue
            files = pack_files(subj, ch, pn)
            pack_dup = {k: v for k, v in files.items() if len(v) > 1}
            kind = 'pack has two files per lesson' if pack_dup else 'index has two rows per lesson'
            rows_report.append({
                'part': '%s ch%s p%s' % (subj, ch, pn), 'rows': len(rows),
                'extra_rows': sum(len(v) - 1 for v in dup.values()),
                'kind': kind,
                'numbers': {k: [x.get('n') for x in v] for k, v in dup.items()},
                'pack_files_for_those_numbers': {k: files.get(k, []) for k in dup},
            })
a = [r for r in rows_report if r['kind'].startswith('pack')]
b = [r for r in rows_report if r['kind'].startswith('index')]
print('parts with duplicate rows:', len(rows_report), '| extra rows:', sum(r['extra_rows'] for r in rows_report))
print('  pack itself holds two files for the same lesson:', len(a), 'parts,', sum(r['extra_rows'] for r in a), 'extra rows')
print('  index holds two rows for one pack file:', len(b), 'parts,', sum(r['extra_rows'] for r in b), 'extra rows')
for r in a:
    print('   PACK  %-16s extra %2d  numbers %s' % (r['part'], r['extra_rows'], list(r['numbers'])[:4]))
for r in b:
    print('   INDEX %-16s extra %2d  numbers %s' % (r['part'], r['extra_rows'], list(r['numbers'])[:4]))
json.dump(rows_report, open('tools/index/duplicate-rows.json', 'w'), indent=1)
open('tools/index/duplicate-rows.json', 'a').write('\n')
print('saved tools/index/duplicate-rows.json')
