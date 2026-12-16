#!/usr/bin/env python3
"""Place a chapter book on both doors and point books.json at it, or verify one that is live.

A chapter book is what the notes library card opens: notes/<file>.pdf, with a second door at
/dl/<file>.pdf. notes/books.json's `f` field is what decides which file a student actually gets,
so a PDF copied into the tree with `f` still naming the old file looks correct in the tree and
shows the student the old book. This does both halves in one step and refuses to do either
half alone.

  place_chapter_book.py --tree /tmp/msk22 --pdf /downloads/MYE-pat-ch7-....pdf \
      --subject pat --chapter 7 --name MYE-pat-ch7-Pulmonary-Pathology.pdf --pages 123 --dry

  place_chapter_book.py --verify MYE-pat-ch7-Pulmonary-Pathology.pdf --local /downloads/...

Nothing is deleted: an existing file at the target is moved into --holding first.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.request

BASE = 'https://mye-med.pages.dev'


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pages_of(pdf):
    out = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True)
    for line in out.stdout.splitlines():
        if line.startswith('Pages:'):
            return int(line.split()[1])
    return None


def size_str(n):
    # books.json writes MiB but labels it MB: the live ch6 row reads 13.9 MB for 14,606,383 bytes,
    # which is 13.93 MiB. Match the existing convention rather than changing every row's number.
    return '%.1f MB' % (n / 1048576.0)


def find_row(books, subject, chapter):
    for s in books.get('subjects', []):
        if s.get('id') == subject:
            for c in s.get('chapters', []):
                if str(c.get('n')) == str(chapter):
                    return s, c
    return None, None


def place(a):
    tree = a.tree
    if not os.path.exists(a.pdf):
        print('REFUSED: pdf not found: %s' % a.pdf)
        return 1
    pages = a.pages or pages_of(a.pdf)
    if not pages:
        print('REFUSED: cannot read a page count from %s, and a carried count is not a measurement' % a.pdf)
        return 1
    size = os.path.getsize(a.pdf)
    src_sha = sha256(a.pdf)

    books_path = os.path.join(tree, 'notes', 'books.json')
    books = json.load(open(books_path, encoding='utf-8'))
    subj, row = find_row(books, a.subject, a.chapter)
    if row is None:
        print('REFUSED: notes/books.json has no subject %r chapter %s' % (a.subject, a.chapter))
        return 1

    old = row.get('f')
    # A chapter that would give the student less does not get placed on a green gate alone.
    # Every check in this project asks whether a file is correct; none asked whether it is
    # worse than the file it replaces, and on 16 Dec 2026 a licence rebuild reached this step
    # with no photographs where the live chapter carried 74 full-page plates, every gate green.
    # The check runs before anything is written, and a loss passes only when someone has
    # declared it, with the reason printed.
    if old:
        old_path = os.path.join(tree, old)
        if os.path.exists(old_path):
            delta = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check_chapter_delta.py')
            cmd = [sys.executable, delta, '--old', old_path, '--new', a.pdf, '--tolerance', str(a.tolerance)]
            if a.declared_loss:
                cmd += ['--declared', a.declared_loss]
            print('delta against the live file:')
            if subprocess.run(cmd).returncode != 0:
                print('REFUSED: the incoming chapter is worse than the live one (table above); nothing was written')
                return 1
        else:
            print('delta: no live file at %s, so there is nothing to compare against' % old_path)
    print('books.json row: subject=%s chapter=%s  f=%s  p=%s  s=%s' % (a.subject, a.chapter, old, row.get('p'), row.get('s')))
    print('placing: %s  (%d pages, %d bytes, sha256 %s)' % (a.name, pages, size, src_sha[:16]))
    print('  -> notes/%s' % a.name)
    print('  -> dl/%s' % a.name)
    print('  -> books.json: f=notes/%s  p=%d  s=%s' % (a.name, pages, size_str(size)))
    if old and os.path.basename(old) != a.name:
        print('  note: the row moves off %s, which stays in the tree (nothing is deleted)' % old)

    if a.dry:
        print('dry run: nothing written')
        return 0

    holding = a.holding
    os.makedirs(holding, exist_ok=True)
    for door in ('notes', 'dl'):
        dest = os.path.join(tree, door, a.name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.exists(dest):
            keep = os.path.join(holding, '%s.%s' % (a.name, door))
            shutil.move(dest, keep)
            print('  moved the existing %s aside to %s' % (dest, keep))
        shutil.copy2(a.pdf, dest)
        got = sha256(dest)
        if got != src_sha:
            print('REFUSED: %s does not hash to the source after copying' % dest)
            return 1
        print('  wrote %s (%d bytes, sha256 %s)' % (dest, os.path.getsize(dest), got[:16]))

    row['f'] = 'notes/%s' % a.name
    row['p'] = pages
    row['s'] = size_str(size)
    json.dump(books, open(books_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  books.json rewritten')
    return 0


def verify(names, local_dir):
    rc = 0
    for name in names:
        for door in ('notes', 'dl'):
            url = '%s/%s/%s?cb=%d' % (BASE, door, name, os.getpid())
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'mye-verify'})
                with urllib.request.urlopen(req, timeout=60) as r:
                    body = r.read()
                    code = r.status
            except Exception as exc:
                print('  FAIL %-58s %s (%s)' % (url, 'error', exc))
                rc = 1
                continue
            local = os.path.join(local_dir, name) if local_dir else None
            same = ''
            if local and os.path.exists(local):
                same = ' sha=%s' % ('MATCH' if sha256(local) == hashlib.sha256(body).hexdigest() else 'DIFFERENT')
            print('  %-4s %-58s %d bytes%s' % ('ok' if code == 200 else 'FAIL', door + '/' + name, len(body), same))
            if code != 200:
                rc = 1
    return rc


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='/tmp/msk22')
    ap.add_argument('--pdf')
    ap.add_argument('--subject', default='pat')
    ap.add_argument('--chapter')
    ap.add_argument('--name')
    ap.add_argument('--pages', type=int)
    ap.add_argument('--holding', default='/tmp/mye/chapter-holding')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--tolerance', type=float, default=3.0,
                    help='per cent of words the incoming chapter may lose before it is refused')
    ap.add_argument('--declared-loss', default='',
                    help='who accepted a figures or words loss and why; without it a loss is refused')
    ap.add_argument('--verify', nargs='*')
    ap.add_argument('--local', default='')
    a = ap.parse_args(argv[1:])
    if a.verify is not None:
        return verify(a.verify, a.local)
    if not (a.pdf and a.chapter and a.name):
        print('need --pdf --chapter --name (or --verify)')
        return 2
    return place(a)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
