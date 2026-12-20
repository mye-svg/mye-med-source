#!/usr/bin/env python3
"""Dual-key member path gate (20 Dec 2026).

Why this exists: a served lessons.json row can carry TWO path keys, `pdf` pointing at the real
member and `en` pointing at a path the pack does not contain. make_pack resolves `en` before
`pdf`, so a lane can pack, write the new lessons under a path the archive never got, replace zero
members, leave every row on the old stub, and pass every structural check. The repro ch3 p1 lane
caught it by hand and would otherwise have shipped eighteen five-page stubs beside eighteen full
lessons.

This gate is static over the packs tree: it opens each pack's own zip, reads lessons.json, and
asserts that EVERY path-bearing key on every row names an entry the archive actually contains.
It needs no network and no downloads.

Exit 0 clean, 1 on any dangling path, 2 on a pack whose lessons.json cannot be read.
"""
import argparse
import json
import os
import sys
import zipfile

# Every key the pack templates have used to carry a member path. A key that is not listed here is
# treated as data, not a path - so a new template that adds a path key must add it here too.
PATH_KEYS = ('pdf', 'en', 'ar', 'file', 'path', 'member', 'member_en', 'member_ar', 'src', 'doc')
# Keys that look like paths but carry prose; never checked.
SKIP_KEYS = ('title', 'title_en', 'title_ar', 'note', 'note_en', 'note_ar')


def norm(v):
    v = v.strip().replace('\\', '/')
    while v.startswith('./'):
        v = v[2:]
    return v


def check_pack(path):
    """Return (rows, dangling_pdf, dangling_en, dangling_other, details) or raise."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if 'lessons.json' not in names:
            return None
        doc = json.loads(z.read('lessons.json'))
    rows = doc.get('lessons') if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise ValueError('lessons.json is neither a list nor {lessons: [...]}')
    dp = de = do = 0
    details = []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            continue
        for k, v in r.items():
            if k in SKIP_KEYS or k not in PATH_KEYS:
                continue
            if not isinstance(v, str) or not v.strip():
                continue
            if norm(v) in names:
                continue
            if k == 'pdf':
                dp += 1
            elif k == 'en':
                de += 1
            else:
                do += 1
            details.append({'row': i, 'key': k, 'path': v})
    return len(rows), dp, de, do, details


def pages_check(path, rows_enumerated):
    """Compare each row's declared `pages` to pdfinfo on the member it names.

    Returns (checked, mismatches). A row with no declared pages, or no member the archive
    contains, is skipped here - the dangling-path check owns that failure.
    """
    import subprocess
    import tempfile
    checked = 0
    bad = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for i, r in rows_enumerated:
            if not isinstance(r, dict):
                continue
            declared = r.get('pages')
            if not isinstance(declared, int) or isinstance(declared, bool):
                continue
            member = None
            for k in ('pdf', 'en', 'ar', 'file', 'path', 'member'):
                v = r.get(k)
                if isinstance(v, str) and norm(v) in names:
                    member = norm(v)
                    break
            if member is None:
                continue
            try:
                data = z.read(member)
            except Exception:
                continue
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=True) as tf:
                tf.write(data)
                tf.flush()
                try:
                    out = subprocess.run(['pdfinfo', tf.name], capture_output=True, text=True, timeout=30).stdout
                    actual = int(out.split('Pages:')[1].split()[0])
                except Exception:
                    continue
            checked += 1
            if actual != declared:
                bad.append({'row': i, 'declared': declared, 'actual': actual, 'member': member})
    return checked, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', action='append', required=True, help='a packs directory; repeatable')
    ap.add_argument('--show', type=int, default=40, help='how many offending packs to print')
    ap.add_argument('--json-out', default='', help='write the full per-pack result here')
    ap.add_argument('--allowlist', default='',
                    help='JSON {known:[{pack, reason}], ceiling}. A pack on the list is reported as '
                         'known, not as a failure, and the list size is printed every run.')
    ap.add_argument('--pages', action='store_true',
                    help='also check every row\'s declared pages against pdfinfo on the packed member')
    ap.add_argument('--pages-limit', type=int, default=0,
                    help='with --pages, stop after this many packs (0 = every pack)')
    a = ap.parse_args()

    packs = []
    for root in a.root:
        for fn in sorted(os.listdir(root)):
            if fn.endswith('.zip'):
                packs.append(os.path.join(root, fn))

    known = {}
    ceiling = None
    if a.allowlist and os.path.exists(a.allowlist):
        try:
            kdoc = json.load(open(a.allowlist, encoding='utf-8'))
            known = {k['pack']: k.get('reason', '') for k in kdoc.get('known', [])}
            ceiling = kdoc.get('ceiling')
            if ceiling is None:
                ceiling = len(known)
        except Exception as e:
            print('MEMBER PATHS REFUSED: %s is unreadable (%s)' % (a.allowlist, e))
            return 29

    bad, unreadable, scanned, rows_total, grandfathered = [], [], 0, 0, []
    pages_scanned = pages_checked = 0
    pages_bad = []
    for p in packs:
        scanned += 1
        try:
            res = check_pack(p)
        except Exception as e:
            unreadable.append((os.path.basename(p), str(e)[:120]))
            continue
        if res is None:
            continue
        rows, dp, de, do, details = res
        rows_total += rows
        if a.pages and (not a.pages_limit or pages_scanned < a.pages_limit):
            pages_scanned += 1
            with zipfile.ZipFile(p) as z:
                doc = json.loads(z.read('lessons.json'))
            rws = doc.get('lessons') if isinstance(doc, dict) else doc
            n, mism = pages_check(p, list(enumerate(rws, 1)))
            pages_checked += n
            for m in mism:
                m['pack'] = os.path.basename(p)
                pages_bad.append(m)
        if dp or de or do:
            item = {'pack': os.path.basename(p), 'path': p, 'rows': rows,
                    'dangling_pdf': dp, 'dangling_en': de, 'dangling_other': do,
                    'details': details}
            if os.path.basename(p) in known:
                grandfathered.append(item)
            else:
                bad.append(item)

    print('MEMBER PATHS: %d pack(s) scanned, %d row(s), %d pack(s) with a dangling path, %d unreadable'
          % (scanned, rows_total, len(bad), len(unreadable)))
    if known:
        print('  allowlist: %d pack(s) carried as known drift (ceiling %s)' % (len(known), ceiling))
    for g in grandfathered:
        print('  KNOWN    %-34s rows=%d pdf=%d en=%d other=%d' %
              (g['pack'], g['rows'], g['dangling_pdf'], g['dangling_en'], g['dangling_other']))
    bad.sort(key=lambda b: -(b['dangling_pdf'] + b['dangling_en'] + b['dangling_other']))
    for b in bad[:a.show]:
        print('  DANGLING %-34s rows=%d pdf=%d en=%d other=%d'
              % (b['pack'], b['rows'], b['dangling_pdf'], b['dangling_en'], b['dangling_other']))
        for d in b['details'][:3]:
            print('      row %-3d %-4s %s' % (d['row'], d['key'], d['path']))
    if len(bad) > a.show:
        print('  ... and %d more' % (len(bad) - a.show))
    if a.pages:
        print('MEMBER PAGES: %d pack(s) checked, %d row(s) compared to pdfinfo, %d mismatch(es)'
              % (pages_scanned, pages_checked, len(pages_bad)))
        for m in pages_bad[:a.show]:
            print('  PAGES %-30s row %-3d declared %d, pdfinfo %d  %s'
                  % (m['pack'], m['row'], m['declared'], m['actual'], m['member'][:40]))
    for name, err in unreadable[:10]:
        print('  UNREADABLE %-34s %s' % (name, err))
    if a.json_out:
        json.dump({'scanned': scanned, 'rows': rows_total, 'bad': bad, 'unreadable': unreadable},
                  open(a.json_out, 'w'), indent=1)
    if pages_bad:
        print('MEMBER PAGES REFUSED: %d row(s) declare a page count the member does not have. A lesson '
              'declared at one page is a lesson the reader treats as a stub.' % len(pages_bad))
        return 1
    if bad:
        print('MEMBER PATHS REFUSED: %d pack(s) name a member their own archive does not contain. '
              'A row that resolves to nothing replaces nothing and leaves the old member in place.'
              % len(bad))
        return 1
    if unreadable:
        print('MEMBER PATHS REFUSED: %d pack(s) have an unreadable lessons.json' % len(unreadable))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
