#!/usr/bin/env python3
"""Check notes/books.json against the files it describes.

Every row names a file (`f`), a page count (`p`) and a size string (`s`). None of the three is
derived from the file at deploy time, so replacing a PDF at the same name leaves the reader showing
a page count for a document that no longer has that many pages. On 15 Dec 2026
notes/MYE-pharm-ch2-v2.pdf was replaced with a 110-page build while books.json still said 111, and
nothing in the pipeline compared them.

Three checks per row:
  * the file exists at `f` under the tree;
  * its page count equals `p`;
  * its size rounds to `s` (the string is accepted as decimal MB or binary MiB, because both have
    been written by hand here; a stated value that matches neither is an error).

    usage: check_books.py [--tree DIR] [--books notes/books.json] [--quiet]

Exit 0 when every row agrees, 1 when any row does not, 2 when there is nothing to check (so a
missing or empty books.json cannot read as a clean pass).
"""
import argparse, json, os, re, subprocess, sys
# No ThreadPoolExecutor here on purpose: tools/deploy/queue.py shadows the stdlib `queue`
# module when this runs as tools/deploy/check_books.py, and ThreadPoolExecutor imports it.
# pdfinfo on a few hundred local files is fast enough run in a plain loop.

UNITS = {'B': 1, 'KB': 1000, 'MB': 1000 ** 2, 'GB': 1000 ** 3,
         'KIB': 1024, 'MIB': 1024 ** 2, 'GIB': 1024 ** 3}


def parse_size(s):
    """"2.2 MB" -> (2.2, 'MB'). Returns None when the string is not a size."""
    if not isinstance(s, str):
        return None
    m = re.match(r'^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMG]i?B|B)\s*$', s.strip(), re.I)
    if not m:
        return None
    return float(m.group(1)), m.group(2).upper()


def pages(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, timeout=60).stdout.decode('utf-8', 'replace')
    except Exception:
        return None
    m = re.search(r'^Pages:\s+(\d+)', out, re.M)
    return int(m.group(1)) if m else None


def size_ok(stated, nbytes):
    """A stated size agrees when it rounds to the file's size in either decimal MB or MiB."""
    parsed = parse_size(stated)
    if parsed is None:
        return False, 'unreadable size string %r' % (stated,)
    value, unit = parsed
    if unit in ('B', 'KB', 'KIB'):
        # small units are stated exactly or not at all
        exact = nbytes / UNITS[unit]
        return abs(exact - value) < 0.5, 'file is %.1f %s' % (exact, unit)
    dec = nbytes / 1000 ** 2
    binary = nbytes / 1024 ** 2
    if round(dec, 1) == round(value, 1) or round(binary, 1) == round(value, 1):
        return True, ''
    return False, 'file is %.1f MB (%.1f MiB), row says %s' % (dec, binary, stated)


def rows(books):
    for subj in books.get('subjects', []):
        sname = subj.get('name_en') or subj.get('id') or '?'
        for ch in subj.get('chapters', []):
            yield sname, subj.get('id') or sname, ch


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--books', default='notes/books.json')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(argv)

    path = os.path.join(a.tree, a.books)
    if not os.path.exists(path):
        print('BOOKS CHECK: no %s under %s - nothing to check' % (a.books, a.tree))
        return 2
    try:
        books = json.load(open(path, encoding='utf-8'))
    except Exception as exc:
        print('BOOKS CHECK: %s is not readable JSON (%s)' % (path, exc))
        return 1

    todo = list(rows(books))
    if not todo:
        print('BOOKS CHECK: %s has no chapter rows - nothing to check' % path)
        return 2

    def check(item):
        sname, sid, ch = item
        f = ch.get('f') or ''
        rel = f[len('notes/'):] if f.startswith('notes/') else f
        full = os.path.join(a.tree, 'notes', rel)
        label = '%s ch%s (%s)' % (sname, ch.get('n'), f or 'no file field')
        if not f:
            return ('ERROR', label, 'no `f` field')
        if not os.path.exists(full):
            return ('ERROR', label, 'file does not exist at %s' % f)
        nbytes = os.path.getsize(full)
        got = pages(full)
        if got is None:
            return ('ERROR', label, 'page count unreadable (is it a PDF?)')
        want = ch.get('p')
        if want is None:
            return ('ERROR', label, 'row carries no page count')
        if int(want) != got:
            return ('ERROR', label, 'pages: row says %s, file has %d' % (want, got))
        ok, why = size_ok(ch.get('s'), nbytes)
        if not ok:
            return ('ERROR', label, 'size: ' + why)
        return ('OK', label, '%d pages, %d bytes' % (got, nbytes))

    results = [check(item) for item in todo]

    bad = [r for r in results if r[0] != 'OK']
    if not a.quiet:
        for st, label, why in bad:
            print('BOOKS %-5s %-52s %s' % (st, label, why))
        if bad:
            print('BOOKS CHECK: %d of %d row(s) disagree with the file they name' % (len(bad), len(results)))
        else:
            print('BOOKS OK: %d row(s) match their files (pages and size)' % len(results))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
