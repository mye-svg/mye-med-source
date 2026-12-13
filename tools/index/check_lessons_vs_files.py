#!/usr/bin/env python3
"""Fail loudly when a pack's lessons.json does not describe the pack's lessons.

A manifest that undercounts is worse than a missing one: it reads as truth and
every number derived from it is wrong. This compares the row count in
lessons.json with the number of distinct lesson PDFs actually in the pack.

usage: check_lessons_vs_files.py [--base URL] [--tree DIR] part [part ...]
       part = <subject>/<chapter>/<part>   e.g. phys/1/1
exit 1 if any part fails, 0 if all pass.
"""
import argparse, json, os, re, sys, tempfile, urllib.request, zipfile

EN = re.compile(r'(?:^|/)L(\d+)[^/]*_EN\.pdf$', re.I)
AR = re.compile(r'(?:^|/)L(\d+)[^/]*_AR\.pdf$', re.I)


def open_pack(base, tree, subj, ch, part):
    name = f'{subj}-ch{ch}-p{part}.zip'
    if tree:
        p = os.path.join(tree, 'packs', name)
        return zipfile.ZipFile(p) if os.path.exists(p) else None
    url = f'{base.rstrip("/")}/packs/{name}'
    tmp = tempfile.NamedTemporaryFile(suffix='.zip', delete=False)
    try:
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp.name, 'wb') as f:
            f.write(r.read())
        return zipfile.ZipFile(tmp.name)
    except Exception:
        return None
    finally:
        tmp.close()


def check(z, subj, ch, part):
    names = z.namelist()
    en = {m.group(1) for n in names if (m := EN.search(n))}
    ar = {m.group(1) for n in names if (m := AR.search(n))}
    lj = [n for n in names if n.lower().endswith('lessons.json')]
    if not lj:
        return 'no-manifest', f'{len(en)} EN / {len(ar)} AR lesson files, no lessons.json'
    d = json.loads(z.read(lj[0]).decode('utf-8'))
    rows = d.get('lessons') if isinstance(d, dict) else d
    n_rows = len(rows or [])
    if n_rows != len(en):
        return 'fail', f'lessons.json has {n_rows} rows, pack has {len(en)} EN lesson files (AR {len(ar)})'
    return 'ok', f'{n_rows} rows = {len(en)} EN lesson files (AR {len(ar)})'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--tree', default=None)
    ap.add_argument('parts', nargs='+')
    a = ap.parse_args()
    bad = 0
    for p in a.parts:
        try:
            subj, ch, part = p.split('/')
        except ValueError:
            print(f'BAD PART {p}: expected subject/chapter/part'); bad += 1; continue
        z = open_pack(a.base, a.tree, subj, ch, part)
        if z is None:
            print(f'MISSING {p}: no pack archive'); bad += 1; continue
        try:
            status, detail = check(z, subj, ch, part)
        finally:
            z.close()
        print(f'{status.upper():12} {p}: {detail}')
        if status == 'fail':
            bad += 1
    print(f'RESULT: {bad} failing part(s)')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
