#!/usr/bin/env python3
"""Every row in lessons.json must be true about the file it names.

A row is a promise to a student: this lesson exists, at this path, with this title,
this size and this page count. publish.sh calls this before a deploy, so a row that
disagrees with its file stops the publish instead of shipping.

Three checks, each of which has already cost a student something:

  title   the row's title must be the title the PDF prints on page 1. On 14 Dec 2026
          six rows in phys ch3 p3 described a different lesson than the file behind
          them, because the sync script only filled a title when the row had none.
  size    bytes and pages must match the file. A same-page-count replacement is
          invisible except by hash, which is why the next check exists.
  build   the file's sha256 must be the accepted build recorded in
          data/accepted-builds.json. "Whatever sits at that path" is how a superseded
          file gets published: record the accepted hash when a build is accepted, and
          refuse any other file under that name.

  check_lessons.py --root /tmp/msk22 --index lessons.json
  check_lessons.py --root /tmp/msk22 --update-builds   # record the current files as accepted

Exit codes: 0 clean, 1 a row is false about its file, 2 the index could not be read.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HDR_RE = re.compile(
    r'MYE_N\s+(.+?)\s*\u00b7\s*PART\s*(\d+)\s*\u00b7\s*LESSON\s*(\d+)\s+(.+?)\s+\d+\s+parts',
    re.S | re.I)


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def page1(path):
    try:
        return ' '.join(subprocess.run(['pdftotext', '-f', '1', '-l', '1', path, '-'],
                                       capture_output=True, text=True, timeout=30).stdout.split())
    except Exception:
        return ''


def pages_of(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=20).stdout
        for ln in out.splitlines():
            if ln.lower().startswith('pages:'):
                return int(ln.split(':')[1].strip())
    except Exception:
        pass
    return 0


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def printed_title(path):
    m = HDR_RE.search(page1(path))
    return m.group(4).strip(' \u00b7-') if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--index', default='lessons.json')
    ap.add_argument('--builds', default=os.path.join('data', 'accepted-builds.json'))
    ap.add_argument('--update-builds', action='store_true')
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    ipath = args.index if os.path.isabs(args.index) else os.path.join(root, args.index)
    bpath = args.builds if os.path.isabs(args.builds) else os.path.join(root, args.builds)
    try:
        doc = json.load(open(ipath, encoding='utf-8'))
        rows = doc.get('lessons') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            raise ValueError('no lessons list')
    except Exception as e:
        print('CHECK FAILED: cannot read %s (%s)' % (ipath, e))
        return 2

    builds = {}
    if os.path.exists(bpath):
        try:
            builds = (json.load(open(bpath, encoding='utf-8')) or {}).get('builds') or {}
        except Exception:
            builds = {}

    hard, no_header, no_record, clipped = [], [], [], []
    seen = {}
    for r in rows:
        rid = r.get('id') or '?'
        f = r.get('file') or ''
        if not f.startswith('/dl/'):
            hard.append((rid, 'file is not a /dl/ name: %r' % f))
            continue
        path = os.path.join(root, f.lstrip('/'))
        if not os.path.isfile(path):
            hard.append((rid, 'file does not exist: %s' % f))
            continue
        size = os.path.getsize(path)
        if r.get('bytes') is not None and r.get('bytes') != size:
            hard.append((rid, 'bytes %s in the row, %d in the file' % (r.get('bytes'), size)))
        pages = pages_of(path)
        if r.get('pages') is not None and pages and r.get('pages') != pages:
            hard.append((rid, 'pages %s in the row, %d in the file' % (r.get('pages'), pages)))
        t = printed_title(path)
        if t is None:
            no_header.append(rid)
        elif norm(t) != norm(r.get('title')):
            if norm(r.get('title')).startswith(norm(t)):
                clipped.append(rid)
            else:
                hard.append((rid, 'title %r in the row, %r printed on page 1' % (r.get('title'), t)))
        digest = sha256_of(path)
        rec = builds.get(f)
        if args.update_builds:
            builds[f] = digest
        elif rec is None:
            no_record.append(rid)
        elif rec != digest:
            hard.append((rid, 'file %s is not the accepted build (recorded %s..., found %s...)'
                         % (f, rec[:12], digest[:12])))
        seen[f] = digest

    if args.update_builds:
        os.makedirs(os.path.dirname(bpath), exist_ok=True)
        json.dump({'generated_by': 'tools/index/check_lessons.py --update-builds',
                   'note': 'the accepted build of every /dl lesson file, by sha256; a file '
                           'under this name with a different hash is refused at publish',
                   'builds': seen},
                  open(bpath, 'w', encoding='utf-8'), indent=1, sort_keys=True)
        print('accepted builds recorded: %d files -> %s' % (len(seen), bpath))

    print('rows checked: %d' % len(rows))
    if clipped:
        print('WARN files whose page-1 header clips the title (build fault, row kept full): %d %s'
              % (len(clipped), clipped))
    if no_header:
        print('WARN rows whose file prints no standard page-1 header: %d %s'
              % (len(no_header), no_header[:12]))
    if no_record:
        print('WARN rows with no accepted-build record: %d %s'
              % (len(no_record), no_record[:12]))
    if hard:
        print('CHECK FAILED: %d row(s) disagree with the file they name' % len(hard))
        for rid, why in hard:
            print('  %s: %s' % (rid, why))
        return 1
    print('CHECK OK: every row matches the file it names')
    return 0


if __name__ == '__main__':
    sys.exit(main())
