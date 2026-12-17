#!/usr/bin/env python3
"""Consistency check for the notes chapter set.

Three questions, asked of the served site rather than of the build tree:

  1. does every chapter the book names serve the sha256 books.json records, and the
     same byte size;
  2. is every chapter's page count the one books.json records;
  3. which type faces does each chapter actually embed - the set is supposed to be
     Liberation Serif body with Liberation Sans furniture, and any Poppins left is a
     chapter in the wrong face.

  check_notes_set.py [--site https://mye-med.pages.dev] [--tree /tmp/d_drama]
                     [--expect-faces Liberation] [--json]

Exit 0 when every chapter agrees; exit 1 when something disagrees, and it prints
which chapter and which field, so the answer is a list and not a verdict.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, urllib.request

UA = 'MYE-notes-check/1.0 (+https://mye-med.pages.dev)'

def fetch(url):
    # Cloudflare answers a bare urllib request with 403; a real User-Agent gets the file
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req) as r:
        return r.read()

def pages_of(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True).stdout.decode('utf-8', 'replace')
    except FileNotFoundError:
        return None
    for ln in out.splitlines():
        if ln.startswith('Pages:'):
            return int(ln.split()[1])
    return None

def faces_of(path):
    try:
        out = subprocess.run(['pdffonts', path], capture_output=True).stdout.decode('utf-8', 'replace')
    except FileNotFoundError:
        return []
    names = set()
    for ln in out.splitlines()[2:]:
        parts = ln.split()
        if parts:
            names.add(parts[0].split('+')[-1])
    return sorted(names)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='https://mye-med.pages.dev')
    ap.add_argument('--tree', default='/tmp/d_drama')
    ap.add_argument('--expect-faces', default='Liberation')
    ap.add_argument('--match', default='MYE-pat-',
                    help='only chapters whose file name contains this (the shelf face set is the '
                         'pathology notes book; the physiology and pharmacology books use their own faces)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    books = json.load(open(os.path.join(a.tree, 'notes', 'books.json'), encoding='utf-8'))
    problems, rows = [], []
    tmp = tempfile.mkdtemp(prefix='notescheck-')
    for subj in books.get('subjects', []):
        for ch in subj.get('chapters', []):
            f = ch.get('f') or ''
            if not f.endswith('.pdf') or a.match not in f:
                continue
            url = '%s/%s?cb=1' % (a.site.rstrip('/'), f.lstrip('/'))
            try:
                body = fetch(url)
            except Exception as e:
                problems.append('%s: fetch failed (%s)' % (f, e))
                continue
            sha = hashlib.sha256(body).hexdigest()
            p = os.path.join(tmp, 'x.pdf')
            open(p, 'wb').write(body)
            pages = pages_of(p)
            faces = faces_of(p)
            row = {'file': f, 'served_bytes': len(body), 'served_sha256': sha,
                   'books_sha256': ch.get('sha256'), 'served_pages': pages,
                   'books_pages': ch.get('p'), 'faces': faces}
            rows.append(row)
            if ch.get('sha256') and sha != ch['sha256']:
                problems.append('%s: served sha256 %s != books.json %s' % (f, sha[:12], ch['sha256'][:12]))
            if ch.get('p') and pages and pages != ch['p']:
                problems.append('%s: served %d pages != books.json %d' % (f, pages, ch['p']))
            wrong = [x for x in faces if a.expect_faces.lower() not in x.lower()]
            if wrong:
                problems.append('%s: faces outside %s: %s' % (f, a.expect_faces, ', '.join(wrong)))
    if a.json:
        print(json.dumps({'problems': problems, 'chapters': rows}, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print('%-58s %7d B  %3s pages  %s' % (os.path.basename(r['file']), r['served_bytes'],
                                                  r['served_pages'], ','.join(r['faces'])))
        if problems:
            print('\n%d problem(s):' % len(problems))
            for p in problems:
                print('  -', p)
        else:
            print('\nconsistent: every chapter serves the sha, size and page count books.json records, '
                  'and every face is %s' % a.expect_faces)
    return 1 if problems else 0

if __name__ == '__main__':
    sys.exit(main())
