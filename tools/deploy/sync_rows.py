#!/usr/bin/env python3
"""Set every lesson row's pages, bytes and words_en from the file that row publishes.

Why this exists
---------------
merge_lessons.py rewrites a part's total and the loose copy but never a per-lesson row, so
per-row pages/bytes/words were set by hand and drifted: measured 16 Dec 2026, 201 rows
disagreed with the file they publish (cvs 58, anat 49, phys 43, msk 30 and a handful each
in pgcard, pgortho, pgpsych, anes). ch6 p5's own part pages field said 10 while its document
is 91 pages. A readiness marker drawn on a field like that inherits the drift, which makes
the marker worse than the silence it replaces.

What it measures
----------------
For each row: resolve its `en` exactly the way /pf/ does - an absolute /dl/ name is the file
in dl/, anything else is a member of that part's pack (paid-packs/ first, then packs/). Read
the PDF, take its page count, its byte size, and its English word count from its text.

Anything it cannot resolve is REPORTED and left alone, never guessed: a row whose file is
missing is a finding, not a row to invent a number for.

Usage
  sync_rows.py --tree /tmp/msk22 [--dry] [--parts msk/1/2,anat/5/1] [--json-out FILE]
"""
import argparse, io, json, os, re, sys, zipfile

WORD = re.compile(r"[A-Za-z0-9']+")


def pdf_info(data):
    """(pages, words) or (None, None) when the bytes are not a readable PDF."""
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        pages = len(r.pages)
    except Exception:
        return None, None
    words = 0
    try:
        for pg in r.pages:
            words += len(WORD.findall(pg.extract_text() or ''))
    except Exception:
        words = None
    return pages, words


def pack_path(tree, sid, ch, p):
    for base in ('paid-packs', 'packs'):
        cand = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (sid, ch, p))
        if os.path.isfile(cand):
            return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--parts', default='', help='comma-separated sid/ch/p to limit the run')
    ap.add_argument('--json-out', default='')
    a = ap.parse_args()

    only = set()
    for t in a.parts.split(','):
        t = t.strip().strip('/')
        if not t:
            continue
        sid, ch, p = t.split('/')
        only.add((sid, str(int(ch)), str(int(p))))

    idxdir = os.path.join(a.tree, 'packs', 'index')
    if not os.path.isdir(idxdir):
        print('no packs/index under %s' % a.tree)
        return 2

    changed, unresolved, scanned = [], [], 0
    for fn in sorted(os.listdir(idxdir)):
        if not fn.endswith('.json'):
            continue
        sid = fn[:-5]
        path = os.path.join(idxdir, fn)
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            print('unreadable index %s: %s' % (fn, e))
            continue
        dirty = False
        zips = {}
        for ck, cv in (doc.get('chapters') or {}).items():
            for pk, pv in ((cv or {}).get('parts') or {}).items():
                key = (sid, str(ck), str(pk))
                if only and key not in only:
                    continue
                rows = (pv or {}).get('lessons') or []
                for r in rows:
                    en = str(r.get('en') or '')
                    if not en:
                        continue
                    scanned += 1
                    data = None
                    if en.startswith('/dl/'):
                        f = os.path.join(a.tree, 'dl', en.split('/dl/')[-1])
                        if os.path.isfile(f):
                            data = open(f, 'rb').read()
                    else:
                        zp = pack_path(a.tree, sid, ck, pk)
                        if zp:
                            if zp not in zips:
                                try:
                                    zips[zp] = zipfile.ZipFile(zp)
                                except Exception:
                                    zips[zp] = None
                            zf = zips[zp]
                            if zf is not None and en in zf.namelist():
                                data = zf.read(en)
                    if data is None:
                        unresolved.append('%s/%s/%s L%s: no file for %s' % (sid, ck, pk, r.get('n'), en))
                        continue
                    pages, words = pdf_info(data)
                    if pages is None:
                        unresolved.append('%s/%s/%s L%s: not a readable PDF (%s)' % (sid, ck, pk, r.get('n'), en))
                        continue
                    new = {'pages': pages, 'bytes': len(data)}
                    if words:
                        new['words_en'] = words
                    diff = {k: (r.get(k), v) for k, v in new.items() if r.get(k) != v}
                    if diff:
                        changed.append('%s/%s/%s L%s %s: %s' % (
                            sid, ck, pk, r.get('n'), os.path.basename(en),
                            ', '.join('%s %s->%s' % (k, o, n) for k, (o, n) in diff.items())))
                        r.update(new)
                        dirty = True
        if dirty and not a.dry:
            json.dump(doc, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('sync_rows: %d row(s) scanned, %d row(s) %s, %d unresolved'
          % (scanned, len(changed), 'would change' if a.dry else 'changed', len(unresolved)))
    for line in changed[:20]:
        print('  %s' % line)
    if len(changed) > 20:
        print('  ... %d more' % (len(changed) - 20))
    for line in unresolved[:20]:
        print('  UNRESOLVED %s' % line)
    if len(unresolved) > 20:
        print('  ... %d more unresolved' % (len(unresolved) - 20))
    if a.json_out:
        json.dump({'scanned': scanned, 'changed': changed, 'unresolved': unresolved},
                  open(a.json_out, 'w'), indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
