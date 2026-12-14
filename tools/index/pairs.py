import json, os, re, zipfile, subprocess, tempfile
root = '/tmp/prodF'
DL = re.compile(r'-L(\d+)\.pdf$', re.I)
EN = re.compile(r'L(\d+)[^/]*_EN\.pdf$', re.I)


def pages(path):
    out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
    m = re.search(r'^Pages:\s+(\d+)', out, re.M)
    return int(m.group(1)) if m else None


def show(subj, ch, pn, num):
    d = json.load(open('%s/packs/index/%s.json' % (root, subj)))
    rows = d['chapters'][ch]['parts'][pn]['lessons']
    z = zipfile.ZipFile('%s/packs/%s-ch%s-p%s.zip' % (root, subj, ch, pn))
    members = set(z.namelist())
    for r in rows:
        p = r.get('en') or ''
        m = DL.search(p) or EN.search(p)
        if not m or int(m.group(1)) != num:
            continue
        local = os.path.join(root, p.lstrip('/'))
        if os.path.isfile(local):
            print('   %-44s served  %9d bytes %3s pages  row n=%s pages=%s words=%s'
                  % (p[:44], os.path.getsize(local), pages(local), r.get('n'), r.get('pages'), r.get('words_en')))
        elif p.lstrip('/') in members:
            fd, tmp = tempfile.mkstemp(suffix='.pdf')
            with os.fdopen(fd, 'wb') as f:
                f.write(z.read(p.lstrip('/')))
            print('   %-44s in-pack %9d bytes %3s pages  row n=%s pages=%s words=%s'
                  % (p[:44], os.path.getsize(tmp), pages(tmp), r.get('n'), r.get('pages'), r.get('words_en')))
            os.unlink(tmp)


for subj, ch, pn, num in (('cvs', '1', '1', 1), ('pall', '2', '3', 1), ('phys', '2', '3', 1), ('phys', '1', '1', 1)):
    print('==', subj, ch, pn, 'lesson', num)
    show(subj, ch, pn, num)
