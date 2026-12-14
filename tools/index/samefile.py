import json, os, re, zipfile
root = '/tmp/prodF'
DL = re.compile(r'-L(\d+)\.pdf$', re.I)
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)


def row_lesson(r):
    for rx in (DL, EN):
        m = rx.search(r.get('en') or '')
        if m:
            return int(m.group(1))
    return None


cases = [('phys', '1', '1'), ('phys', '2', '3'), ('pgchest', '2', '3'), ('pgchest', '3', '1')]
for subj, ch, pn in cases:
    d = json.load(open('%s/packs/index/%s.json' % (root, subj)))
    rows = d['chapters'][ch]['parts'][pn]['lessons']
    by = {}
    for r in rows:
        by.setdefault(row_lesson(r), []).append(r)
    z = zipfile.ZipFile('%s/packs/%s-ch%s-p%s.zip' % (root, subj, ch, pn))
    members = {n for n in z.namelist()}
    print('==', subj, ch, pn)
    for k, v in by.items():
        if len(v) < 2:
            continue
        for r in v:
            p = r.get('en') or ''
            local = os.path.join(root, p.lstrip('/'))
            size = os.path.getsize(local) if os.path.isfile(local) else None
            inzip = p.lstrip('/') in members
            zsize = len(z.read(p.lstrip('/'))) if inzip else None
            print('   lesson %-3s row n=%-3s %-46s file %-22s size=%s%s' % (
                k, r.get('n'), p[:46], 'in-pack' if inzip else 'served', size,
                (' pack=%d' % zsize) if zsize is not None else ''))
