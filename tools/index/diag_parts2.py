import json, zipfile, re, os, subprocess, tempfile, glob
root = '/tmp/prodF'
EN = re.compile(r'(?:^|/)L(\d+)[^/]*_EN\.pdf$', re.I)
DL = re.compile(r'-L(\d+)\.pdf$', re.I)


def pages_of(path):
    out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
    m = re.search(r'^Pages:\s+(\d+)', out, re.M)
    return int(m.group(1)) if m else None


def pack_lessons(subj, ch, pn):
    """(lesson numbers with a file, number -> member, lessons.json titles in order)"""
    zp = '%s/packs/%s-ch%s-p%s.zip' % (root, subj, ch, pn)
    if not os.path.exists(zp):
        return None
    z = zipfile.ZipFile(zp)
    names = z.namelist()
    files = {}
    for n in names:
        m = EN.search(n)
        if m:
            files[int(m.group(1))] = n
    titles = []
    lj = [n for n in names if n.lower().endswith('lessons.json')]
    if lj:
        d = json.loads(z.read(lj[0]).decode())
        rows = d.get('lessons') if isinstance(d, dict) else d
        titles = [r.get('title_en') or r.get('title') for r in rows]
    return files, titles, z


def row_lesson(r):
    m = DL.search(r.get('en') or '')
    if m:
        return int(m.group(1))
    m = EN.search(r.get('en') or '')
    if m:
        return int(m.group(1))
    return None


for subj, ch, pn in [('phys', '1', '1'), ('phys', '1', '2'), ('phys', '2', '1'),
                     ('phys', '3', '3'), ('phys', '4', '3'), ('surg', '1', '1')]:
    idx = json.load(open('%s/packs/index/%s.json' % (root, subj)))
    rows = idx['chapters'].get(ch, {}).get('parts', {}).get(pn, {}).get('lessons') or []
    files, titles, z = pack_lessons(subj, ch, pn)
    nums = sorted(files)
    by_num = {}
    for r in rows:
        by_num.setdefault(row_lesson(r), []).append(r)
    dup = {k: v for k, v in by_num.items() if len(v) > 1}
    orphan_rows = [r for r in rows if row_lesson(r) not in files]
    missing_rows = [n for n in nums if n not in by_num]
    print('== %s ch%s p%s: pack lesson files %d (L%s..L%s), pack lessons.json titles %d, index rows %d'
          % (subj, ch, pn, len(nums), nums[0] if nums else '-', nums[-1] if nums else '-', len(titles), len(rows)))
    print('   duplicate lesson numbers across rows:', {k: [x.get('n') for x in v] for k, v in dup.items()})
    print('   rows whose lesson number has no file in the pack:', [(r.get('n'), r.get('en')) for r in orphan_rows])
    print('   pack lessons with no index row:', missing_rows)
    # served pages, measured from the pack's own files
    served = 0
    per_file = {}
    for n in nums:
        fd, tmp = tempfile.mkstemp(suffix='.pdf')
        with os.fdopen(fd, 'wb') as f:
            f.write(z.read(files[n]))
        per_file[n] = pages_of(tmp)
        os.unlink(tmp)
        served += per_file[n] or 0
    print('   served pages measured from the pack files:', served, '| index page sum:', sum((r.get('pages') or 0) for r in rows))
    # per-row title comparison against the pack manifest title at the same lesson number
    diffs = []
    for n in nums:
        for r in by_num.get(n, []):
            t = titles[n - 1] if len(titles) >= n else None
            if t and (r.get('title_en') or '').strip().lower() != t.strip().lower():
                diffs.append((r.get('n'), r.get('title_en'), t, files[n]))
    print('   rows whose title differs from the pack manifest title for the same lesson: %d' % len(diffs))
    for d in diffs[:6]:
        print('     row n=%s index=%r pack=%r file=%s' % d)
    print()
