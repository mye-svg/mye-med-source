#!/usr/bin/env python3
"""Find members whose section headings print a word where the section number belongs.

21 Dec 2026, main's report: pgcard ch2 p2 shipped members with the heading helper's arguments in
the wrong slots, so a heading reads

    4.What is happening inside the stent in the first days A newly deployed
    stent is a metal surface in contact with flowing blood, ...

The number slot carries the title, the title slot carries the first paragraph, and the two run
together with no separator. No gate saw it and the pack shipped.

Two shapes are looked for, both cheap text signatures:
  A. a line that starts with one or two digits, a dot, and then a capital letter with NO space -
     `^\\s*\\d{1,2}\\.[A-Z]` - which is the damaged heading above;
  B. a line that starts with a number, a dot and a space, and then runs on past 120 characters,
     which is a heading whose title slot swallowed the paragraph.

A healthy heading is short: `4. What is happening` and then the paragraph on the next line.

  scan_section_headings.py --tree T [--jobs N] [--cache F] [--report F]
"""
import argparse, glob, json, multiprocessing as mp, os, re, shutil, subprocess, tempfile, zipfile

HIT_A = re.compile(r'^\s*\d{1,2}\.[A-Z]')
HIT_B = re.compile(r'^\s*\d{1,2}\.\s+[A-Z].{118,}')


def members_of(src):
    if src.endswith('.zip'):
        with zipfile.ZipFile(src) as z:
            return [n for n in z.namelist()
                    if n.lower().endswith('.pdf') and not os.path.basename(n).lower().startswith('merged')]
    out = []
    for root, _, files in os.walk(src):
        for fn in files:
            if fn.lower().endswith('.pdf') and not fn.lower().startswith('merged'):
                out.append(os.path.relpath(os.path.join(root, fn), src).replace(os.sep, '/'))
    return out


def pack_path(tree, sid, c, p):
    for base in ('paid-packs', 'packs'):
        f = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (sid, c, p))
        if os.path.isfile(f):
            return f
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    return d if os.path.isdir(d) else None


def scan_part(job):
    tree, sid, c, p = job
    src = pack_path(tree, sid, c, p)
    key = '%s/%s/%s' % (sid, c, p)
    if not src:
        return key, {'members': 0, 'hits': []}
    tmp = tempfile.mkdtemp(prefix='sh')
    hits = []
    n = 0
    try:
        names = members_of(src)
        for i, rel in enumerate(names):
            dest = os.path.join(tmp, 'm%d.pdf' % i)
            try:
                if src.endswith('.zip'):
                    with zipfile.ZipFile(src) as z, z.open(rel) as f, open(dest, 'wb') as o:
                        shutil.copyfileobj(f, o)
                else:
                    shutil.copyfile(os.path.join(src, rel), dest)
                txt = subprocess.run(['pdftotext', dest, '-'], capture_output=True, text=True,
                                     timeout=180).stdout
            except Exception:
                continue
            finally:
                if os.path.exists(dest):
                    os.unlink(dest)
            n += 1
            a = [l for l in txt.splitlines() if HIT_A.match(l)]
            b = [l for l in txt.splitlines() if HIT_B.match(l)]
            if a or b:
                hits.append({'member': rel, 'a': len(a), 'b': len(b),
                             'sample': (a or b)[0][:160]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return key, {'members': n, 'hits': hits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--jobs', type=int, default=16)
    ap.add_argument('--cache', default='/tmp/section-scan.json')
    ap.add_argument('--report', default='')
    a = ap.parse_args()
    jobs = []
    for path in sorted(glob.glob(os.path.join(a.tree, 'packs', 'index', '*.json'))):
        sid = os.path.basename(path)[:-5]
        if sid in ('flags', 'partpdfs', '.counts'):
            continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        for c, cv in (d.get('chapters') or {}).items():
            for p in ((cv or {}).get('parts') or {}):
                jobs.append((a.tree, sid, str(c), str(p)))
    cache = {}
    if os.path.isfile(a.cache):
        try:
            cache = json.load(open(a.cache))
        except Exception:
            cache = {}
    todo = [j for j in jobs if '%s/%s/%s' % (j[1], j[2], j[3]) not in cache]
    print('parts to scan: %d (cached %d)' % (len(todo), len(cache)), flush=True)
    if todo:
        done = 0
        with mp.Pool(a.jobs) as pool:
            for key, res in pool.imap_unordered(scan_part, todo, chunksize=4):
                cache[key] = res
                done += 1
                if done % 200 == 0:
                    json.dump(cache, open(a.cache, 'w'))
                    print('  %d/%d' % (done, len(todo)), flush=True)
        json.dump(cache, open(a.cache, 'w'))
    parts = {k: v for k, v in cache.items() if v.get('hits')}
    members = sum(len(v['hits']) for v in parts.values())
    rows = sum(h['a'] + h['b'] for v in parts.values() for h in v['hits'])
    rep = {'parts_scanned': len(cache), 'parts_with_hits': len(parts),
           'members_with_hits': members, 'heading_hits': rows,
           'detail': {k: v['hits'] for k, v in list(parts.items())}}
    print(json.dumps({k: v for k, v in rep.items() if k != 'detail'}, indent=1))
    if a.report:
        json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
