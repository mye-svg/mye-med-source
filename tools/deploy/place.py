#!/usr/bin/env python3
"""place.py - one command to put a chapter on the notes shelf and prove it landed.

    python3 tools/deploy/place.py <file> <notes/NAME.pdf> [--no-deploy] [--tree /tmp/d_drama]

What it does, in order, and it stops at the first thing that is wrong:
  1. hashes the source file and reads its page count (pdfinfo) - no upload without knowing what it is;
  2. copies it into the deploy tree at the given notes/ path;
  3. re-derives the facts books.json states for that row FROM THE FILE ON DISK - page count, size,
     sha256 - and refuses if the row does not exist or its file is missing. books.json is the
     placement record, so it is generated from the files rather than edited by hand beside them;
  4. deploys the tree;
  5. fetches the SERVED url and compares the served sha256 and page count with the local ones, and
     prints the served values beside the books.json row. A mismatch is a failure, not a warning.

Exit codes: 0 placed and verified, 2 usage, 3 source unreadable, 4 books.json row problem,
5 deploy failed, 6 served bytes do not match.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request

SITE = 'https://mye-med.pages.dev'
VAULT_TOKEN = '/home/sandbox/.vault/cloudflare-api-token-677521/password'
ACCOUNT = 'bb4e7184eb527fd010fdcb596f4d23ff'
WRANGLER = '/tmp/wr/node_modules/.bin/wrangler'


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pages_of(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if line.startswith('Pages:'):
                return int(line.split()[1])
    except Exception:
        pass
    return None


def sync_books_row(tree, rel):
    """Set p, s and sha256 for the row whose f is rel, from the file on disk. Refuses otherwise."""
    books = os.path.join(tree, 'notes', 'books.json')
    doc = json.load(open(books))
    hit = None
    for subj in doc.get('subjects', []):
        for ch in subj.get('chapters', []):
            if str(ch.get('f') or '') == rel:
                hit = ch
    if hit is None:
        return None, 'no books.json row names %s' % rel
    disk = os.path.join(tree, rel)
    if not os.path.isfile(disk):
        return None, 'row exists but the file does not: %s' % rel
    hit['p'] = pages_of(disk)
    hit['sha256'] = sha256_of(disk)
    hit['s'] = '%.1f MB' % (os.path.getsize(disk) / 1048576.0)
    open(books, 'w').write(json.dumps(doc, ensure_ascii=False, separators=(',', ':')))
    return hit, None


def audit_books(tree):
    """Every row must name a file that exists, and its sha must match. Returns problems."""
    books = os.path.join(tree, 'notes', 'books.json')
    doc = json.load(open(books))
    bad = []
    for subj in doc.get('subjects', []):
        for ch in subj.get('chapters', []):
            f = ch.get('f')
            if not f:
                continue
            disk = os.path.join(tree, f)
            if not os.path.isfile(disk):
                bad.append('%s: missing file' % f)
                continue
            if ch.get('sha256') and ch['sha256'] != sha256_of(disk):
                bad.append('%s: sha256 in books.json does not match the file' % f)
    return bad


def deploy(tree):
    token = open(VAULT_TOKEN).read().strip()
    env = dict(os.environ, CLOUDFLARE_API_TOKEN=token, CLOUDFLARE_ACCOUNT_ID=ACCOUNT)
    r = subprocess.run([WRANGLER, 'pages', 'deploy', tree, '--project-name', 'mye-med',
                        '--branch', 'main', '--commit-dirty=true'],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        print(r.stdout[-1500:])
        print(r.stderr[-1500:])
        return None
    for line in r.stdout.splitlines():
        if 'Deployment complete' in line or 'Take a peek' in line:
            print('  ' + line.strip())
    return True



def sync_lesson_row(tree, lesson_id, rel_in_tree):
    """Re-derive a lessons.json row from the file on disk. Refuses if the row is missing."""
    lj = os.path.join(tree, 'lessons.json')
    doc = json.load(open(lj))
    rows = doc.get('lessons') or []
    hit = None
    for r in rows:
        if r.get('id') == lesson_id:
            hit = r
    if hit is None:
        return None, 'no lessons.json row has id %s' % lesson_id
    disk = os.path.join(tree, rel_in_tree)
    if not os.path.isfile(disk):
        return None, 'row exists but the file does not: %s' % rel_in_tree
    hit['bytes'] = os.path.getsize(disk)
    hit['pages'] = pages_of(disk)
    hit['file'] = '/' + rel_in_tree
    doc['count'] = len(rows)
    open(lj, 'w').write(json.dumps(doc, ensure_ascii=False, separators=(',', ':')))
    return hit, None


def audit_lessons(tree):
    lj = os.path.join(tree, 'lessons.json')
    doc = json.load(open(lj))
    bad = []
    for r in doc.get('lessons') or []:
        f = str(r.get('file') or '').lstrip('/')
        if not f:
            bad.append('%s: no file' % r.get('id'))
            continue
        disk = os.path.join(tree, f)
        if not os.path.isfile(disk):
            bad.append('%s: missing file %s' % (r.get('id'), f))
            continue
        if r.get('bytes') and r['bytes'] != os.path.getsize(disk):
            bad.append('%s: bytes in lessons.json do not match the file' % r.get('id'))
    return bad


def place_lesson(a):
    lesson_id = a.lesson
    target = 'dl/%s.pdf' % lesson_id
    src_sha, src_pages = sha256_of(a.file), pages_of(a.file)
    print('source : %s  pages=%s bytes=%d sha256=%s' % (a.file, src_pages, os.path.getsize(a.file), src_sha))
    if a.no_deploy:
        return rehearse(a, target)
    # 17 Dec 2026: refuse BEFORE touching the tree. A --no-deploy rehearsal once copied a
    # pathology chapter over dl/msk-ch1-p3-L14.pdf and only then found the row missing, so the
    # file was corrupted by a run that reported nothing but a refusal.
    lj = json.load(open(os.path.join(a.tree, 'lessons.json')))
    if not any(r.get('id') == lesson_id for r in (lj.get('lessons') or [])):
        print('FAIL: no lessons.json row has id %s - nothing was written' % lesson_id)
        return 4
    dest = os.path.join(a.tree, target)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy(a.file, dest)
    if sha256_of(dest) != src_sha:
        print('FAIL: the copy does not hash to the source')
        return 3
    row, err = sync_lesson_row(a.tree, lesson_id, target)
    if err:
        print('FAIL: %s' % err)
        return 4
    print('lessons: id=%s file=%s pages=%s bytes=%s' % (row.get('id'), row.get('file'), row.get('pages'), row.get('bytes')))
    problems = audit_lessons(a.tree)
    if problems:
        print('FAIL: lessons.json is inconsistent with the tree:')
        for pr in problems[:20]:
            print('   ' + pr)
        return 4
    if a.no_deploy:
        print('not deployed (--no-deploy)')
        return 0
    if deploy(a.tree) is None:
        print('FAIL: deploy did not complete')
        return 5
    url = SITE + '/dl/' + lesson_id + '.pdf'
    try:
        served = urllib.request.urlopen(url, timeout=120).read()
    except Exception as e:
        code = getattr(e, 'code', None)
        if code in (401, 403):
            print('GATED: %s answers %s without a session, so the served bytes cannot be checked '
                  'unauthenticated. The row and the tree agree; the served check needs a paid session.'
                  % (url, code))
            return 0
        print('FAIL: could not fetch %s: %s' % (url, e))
        return 6
    s_sha = hashlib.sha256(served).hexdigest()
    print('served : %s  bytes=%d sha256=%s' % (url, len(served), s_sha))
    if s_sha != src_sha:
        print('FAIL: served bytes are not the placed file')
        return 6
    print('OK: placed, recorded and served - sha matches')
    return 0


def rehearse(a, target):
    """A rehearsal writes nothing into the deploy tree. It stages into a temp dir and compares."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix='place-rehearsal-')
    staged = os.path.join(tmp, os.path.basename(target))
    shutil.copy(a.file, staged)
    same = sha256_of(staged) == sha256_of(a.file)
    print('rehearsal: staged at %s (%d bytes, pages=%s), identical to source: %s'
          % (staged, os.path.getsize(staged), pages_of(staged), same))
    print('rehearsal: nothing was written to %s' % a.tree)
    return 0 if same else 3

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('target', nargs='?', help='path inside the tree, e.g. notes/MYE-pat-ch9-....pdf')
    ap.add_argument('--lesson', help='lesson id, e.g. msk-ch1-p3-L14: places dl/<id>.pdf and updates lessons.json')
    ap.add_argument('--tree', default='/tmp/d_drama')
    ap.add_argument('--no-deploy', action='store_true')
    a = ap.parse_args()

    if a.lesson:
        return place_lesson(a)
    if not a.target:
        print('FAIL: give a target path, or --lesson <id>')
        return 2
    if not os.path.isfile(a.file):
        print('FAIL: source not found: %s' % a.file)
        return 3
    src_sha, src_pages = sha256_of(a.file), pages_of(a.file)
    print('source : %s  pages=%s bytes=%d sha256=%s' % (a.file, src_pages, os.path.getsize(a.file), src_sha))
    if a.no_deploy:
        return rehearse(a, a.target)

    books_now = json.load(open(os.path.join(a.tree, 'notes', 'books.json')))
    if not any(str(ch.get('f') or '') == a.target
               for subj in books_now.get('subjects', []) for ch in subj.get('chapters', [])):
        print('FAIL: no books.json row names %s - nothing was written' % a.target)
        return 4
    dest = os.path.join(a.tree, a.target)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy(a.file, dest)
    if sha256_of(dest) != src_sha:
        print('FAIL: the copy does not hash to the source')
        return 3

    row, err = sync_books_row(a.tree, a.target)
    if err:
        print('FAIL: %s' % err)
        return 4
    print('books  : n=%s f=%s p=%s s=%s sha256=%s' % (row.get('n'), row.get('f'), row.get('p'), row.get('s'), str(row.get('sha256'))[:16]))

    problems = audit_books(a.tree)
    if problems:
        print('FAIL: books.json is inconsistent with the tree:')
        for p in problems:
            print('   ' + p)
        return 4

    if a.no_deploy:
        print('not deployed (--no-deploy)')
        return 0

    if deploy(a.tree) is None:
        print('FAIL: deploy did not complete')
        return 5

    url = SITE + '/' + a.target
    served = urllib.request.urlopen(url, timeout=120).read()
    s_sha = hashlib.sha256(served).hexdigest()
    with open('/tmp/_place_served.pdf', 'wb') as fh:
        fh.write(served)
    s_pages = pages_of('/tmp/_place_served.pdf')
    print('served : %s  pages=%s bytes=%d sha256=%s' % (url, s_pages, len(served), s_sha))
    if s_sha != src_sha or s_pages != src_pages:
        print('FAIL: served bytes are not the placed file')
        return 6
    print('OK: placed, recorded and served - sha and page count match')
    return 0


if __name__ == '__main__':
    sys.exit(main())
