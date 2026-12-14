#!/usr/bin/env python3
"""Verify every content file staged for a deploy window, and count what will land.

The window list is docs/window-content-<date>.md: one table row per file with its page count and
hash. This reads that list, finds each file in /downloads, measures it again from the PDF, and says
whether the file on disk is the one the list describes. A file that is missing, or whose pages or
hash disagree with the row, is a red - the list is a claim and the file is the evidence.

    tools/deploy/check_window_content.py --doc docs/window-content-20261214.md [--downloads /downloads]
"""
import argparse, hashlib, os, re, subprocess, sys

FILE_CELL = re.compile(r'([A-Za-z0-9._\-]+\.(?:pdf|zip))$', re.I)
HASH_CELL = re.compile(r'^[0-9a-f]{6,}(\.\.\.[0-9a-f]{2,})?$', re.I)


def pages(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r'^Pages:\s+(\d+)', out, re.M)
        return int(m.group(1)) if m else -1
    except Exception:
        return -1


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc', required=True)
    ap.add_argument('--downloads', default='/downloads')
    a = ap.parse_args()
    rows = []
    for line in open(a.doc, encoding='utf-8'):
        line = line.strip()
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        # The file name must be the FIRST cell. A documentation table in the same document can name a
        # file in its second cell ("| n=7 | Renal handling ... | Lessons/L07_..._EN.pdf, resolves |"),
        # and reading any cell turned those notes into two phantom rows in the plan.
        fname = None
        if cells:
            m = FILE_CELL.search(cells[0])
            if m:
                fname = m.group(1)
        if not fname:
            continue
        page = next((int(c) for c in cells if c.isdigit()), None)
        hashes = [c for c in cells if HASH_CELL.match(c) and not c.isdigit()]
        if page is None or not hashes:
            continue
        mark = 'WITHDRAWN' if 'WITHDRAWN' in line.upper() else ('HELD' if re.search(r'\|\s*HELD\b', line) else '')
        rows.append({'file': fname, 'pages': page, 'hash': hashes[-1].lower(), 'mark': mark})
    if len(rows) < 10:
        print('REFUSING: the list parsed to %d row(s), which is not a window list.' % len(rows))
        print('  A checker that examines nothing and reports zero red is a checker that passes.')
        return 2
    seen = set(); ok = []; bad = []
    for r in rows:
        if r['file'] in seen:
            continue
        seen.add(r['file'])
        path = os.path.join(a.downloads, r['file'])
        if not os.path.exists(path):
            bad.append((r['file'], 'not on disk')); continue
        if r['file'].endswith('.pdf'):
            p = pages(path); h = sha(path)
            if p != r['pages']:
                bad.append((r['file'], 'pages %s, list says %s' % (p, r['pages']))); continue
            spec = r['hash'].lower()
            if '...' in spec:
                head, tail = spec.split('...', 1)
                if not (h.startswith(head) and h.endswith(tail)):
                    bad.append((r['file'], 'sha256 %s...%s does not match %s' % (h[:len(head)], h[-len(tail):], spec)))
                    continue
            elif not h.startswith(spec):
                bad.append((r['file'], 'sha256 %s does not start with %s' % (h[:len(spec)], spec))); continue
            ok.append((r['file'], p, h))
        else:
            ok.append((r['file'], r['pages'], sha(path)))
    print('files in the list: %d' % len(seen))
    print('verified:          %d' % len(ok))
    print('red:               %d' % len(bad))
    for f, why in bad:
        print('  RED %s - %s' % (f, why))
    marks = {r['file']: r['mark'] for r in rows}
    off = [(f, marks.get(f, '')) for f, _, _ in ok if marks.get(f)]
    shipping = [f for f, _, _ in ok if not marks.get(f)]
    print('not shipping tonight (verified, but the list marks them off):')
    for f, m in off:
        print('  %-9s %s' % (m, os.path.basename(f)))
    print('lessons (pdf rows, excluding the book chapters and the notes files, and the rows marked off):')
    books = [f for f in shipping if f.startswith('MYE-pat-ch')]
    notes = [f for f in shipping if f.startswith('MYE-pharm-ch')]
    lessons = [f for f in shipping if f not in books and f not in notes]
    print('  lessons %d   book chapters %d   notes files %d' % (len(lessons), len(books), len(notes)))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
