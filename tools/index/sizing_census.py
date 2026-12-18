#!/usr/bin/env python3
"""Sizing census: is the document in the pack the size the catalogue says it is?

18 Dec 2026. anat ch1 p2 was carrying abridged documents - 158 KB where the gated build is
5.6 MB - and the catalogue row claimed the real size. This samples one part per subject and
compares, for every row in that part, the pages and bytes the row claims with the pages and
bytes of the file the row actually names. A row that claims far more than its file carries is
the abridged signature.

  sizing_census.py --tree <tree> [--per-subject 1] [--out <json>] [--csv <csv>]

The gate record (data/accepted-builds.json) only covers /dl files, so for a pack-member row the
comparison is row-against-file. That is a proxy, and the report says so: it catches a file that
is much smaller or has far fewer pages than the catalogue promises, not a file that was silently
replaced at the same size.
"""
import argparse, csv, glob, json, os, re, subprocess, zipfile


def pages(path):
    try:
        o = subprocess.run(['pdfinfo', path], capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
        m = re.search(r'^Pages:\s+(\d+)', o, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def pack_of(tree, sid, c, p):
    for f in (os.path.join(tree, 'paid-packs', '%s-ch%s-p%s.zip' % (sid, c, p)),
              os.path.join(tree, 'packs', '%s-ch%s-p%s.zip' % (sid, c, p))):
        if os.path.isfile(f):
            return f
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    return d if os.path.isdir(d) else None


def member_bytes(zf, member, tmp):
    if os.path.isdir(zf):
        full = os.path.join(zf, member)
        return (os.path.getsize(full), full) if os.path.isfile(full) else (None, None)
    with zipfile.ZipFile(zf) as z:
        try:
            b = z.read(member)
        except KeyError:
            return (None, None)
    open(tmp, 'wb').write(b)
    return (len(b), tmp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--per-subject', type=int, default=1)
    ap.add_argument('--out', default='/tmp/sizing_census.json')
    ap.add_argument('--csv', default='')
    a = ap.parse_args()
    idx = json.load(open(os.path.join(a.tree, 'content-index.json'), encoding='utf-8'))
    rows = []
    for sid, sv in sorted(idx['subjects'].items()):
        parts = [(c, p, pv) for c, cv in sorted(sv['chapters'].items())
                 for p, pv in sorted((cv.get('parts') or {}).items())]
        for c, p, pv in parts[:a.per_subject]:
            zf = pack_of(a.tree, sid, str(c), str(p))
            for l in pv.get('lessons') or []:
                en = l.get('en') or ''
                rec = {'subject': sid, 'chapter': c, 'part': p, 'lesson_no': l.get('n'),
                       'row': en, 'row_pages': l.get('pages'), 'row_bytes': l.get('bytes'),
                       'kind': 'dl' if en.startswith('/dl/') else 'pack', 'file_pages': None,
                       'file_bytes': None, 'file': None, 'pack': os.path.basename(zf) if zf else None}
                if en.startswith('/dl/'):
                    f = os.path.join(a.tree, en.lstrip('/'))
                    if os.path.isfile(f):
                        rec['file_bytes'] = os.path.getsize(f)
                        rec['file_pages'] = pages(f)
                        rec['file'] = en
                elif zf and en.startswith('Lessons/'):
                    nb, tmp = member_bytes(zf, en, '/tmp/_sz.pdf')
                    if nb is not None:
                        rec['file_bytes'] = nb
                        rec['file_pages'] = pages(tmp)
                        rec['file'] = en
                if rec['file_bytes'] and rec['row_bytes']:
                    rec['byte_ratio'] = round(rec['file_bytes'] / rec['row_bytes'], 3)
                else:
                    rec['byte_ratio'] = None
                if rec['file_pages'] is not None and rec['row_pages']:
                    rec['page_ratio'] = round(rec['file_pages'] / rec['row_pages'], 3)
                else:
                    rec['page_ratio'] = None
                rows.append(rec)
    sus = [r for r in rows if (r['byte_ratio'] is not None and r['byte_ratio'] < 0.6)
           or (r['page_ratio'] is not None and r['page_ratio'] < 0.6)]
    by = {}
    for r in sus:
        by[r['subject']] = by.get(r['subject'], 0) + 1
    rep = {'rows_sampled': len(rows), 'subjects': len({r['subject'] for r in rows}),
           'rows_with_a_file': sum(1 for r in rows if r['file_bytes']),
           'suspect_rows': len(sus), 'suspect_by_subject': by,
           'note': 'row-against-file comparison; a row claiming more than 60% more bytes or pages '
                   'than its file carries is counted as suspect (the abridged signature)',
           'detail': rows}
    json.dump(rep, open(a.out, 'w'), ensure_ascii=False, indent=1)
    if a.csv:
        with open(a.csv, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(json.dumps({k: v for k, v in rep.items() if k != 'detail'}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
