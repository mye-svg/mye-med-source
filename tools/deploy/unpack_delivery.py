#!/usr/bin/env python3
"""Turn a delivered pack into the delivery directory publish_part.sh takes.

A lane delivers a pack: Lessons/L01_..._EN.pdf inside a zip, with lessons.json naming the
titles. The machine takes a flat directory of lesson PDFs with a meta JSON beside each, or a
flat directory with no JSON at all (it then numbers by the member's L<n> and titles from page
one). Every part so far needed that conversion by hand, which is the last manual step between a
delivery and a publish.

This does the conversion and nothing else: it extracts only the lesson members, writes a meta
JSON beside each with the lesson number and the title the pack's own lessons.json gives it, and
writes HASHES.txt so the machine's sha gate verifies the bytes it is about to publish against
the bytes the pack carried. It never edits the pack, never touches the tree, and refuses a pack
whose lesson members and lessons.json disagree about how many lessons there are.

    tools/deploy/unpack_delivery.py --pack /downloads/pat-ch3-p3-a6847ab4.zip \\
        --out /tmp/deliv/pat-ch3-p3 [--force]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile

# Two shapes arrive from the lanes. A built pack names its members Lessons/L01_Title_EN.pdf and
# carries lessons.json with the titles. A gated delivery ships flat files named
# <subject>-ch<N>-p<M>-L<n>.pdf beside a MANIFEST.csv that states each file's sha256 - which is
# better evidence than a hash this tool computes, so when it is there it is the manifest of
# record and the computed hash has to match it.
MEMBER = re.compile(r'Lessons/L(\d+)_(.*)_EN\.pdf$', re.I)
FLAT = re.compile(r'(?:.*/)?[a-z]+-ch\d+-p\d+-L(\d+)\.pdf$', re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(a.pack):
        print('REFUSED: %s is not a file' % a.pack)
        return 1
    if os.path.isdir(a.out) and os.listdir(a.out):
        if not a.force:
            print('REFUSED: %s is not empty (pass --force to replace it)' % a.out)
            return 1
        shutil.rmtree(a.out)
    os.makedirs(a.out, exist_ok=True)

    z = zipfile.ZipFile(a.pack)
    titles = {}
    if 'lessons.json' in z.namelist():
        try:
            # 20 Dec 2026: two generators are in use and they write two shapes - the object
            # {"lessons":[...]} and the bare array of the same entries. This installer accepted
            # only the object, so a well-formed pack from the array generator was refused with
            # "('list' object has no attribute 'get')" and three packs waited on it at the end of
            # a long night. Both are normalised here; a genuinely malformed entry still refuses.
            doc = json.loads(z.read('lessons.json'))
            entries = doc if isinstance(doc, list) else doc.get('lessons', [])
            if not isinstance(entries, list):
                print('REFUSED: lessons.json carries neither a list nor {"lessons":[...]}')
                return 1
            bad = [i for i, r in enumerate(entries) if not isinstance(r, dict)]
            if bad:
                print('REFUSED: lessons.json entry %d is not an object' % bad[0])
                return 1
            for r in entries:
                n = int(r.get('n') or 0)
                t = r.get('title_en') or r.get('title') or ''
                if n:
                    titles[n] = t
        except Exception as e:
            print('REFUSED: the pack carries a lessons.json that will not parse (%s)' % e)
            return 1

    # a MANIFEST.csv beside flat files is the lane's own statement of what it wrote
    stated = {}
    man = next((n for n in z.namelist() if n.split('/')[-1].lower() == 'manifest.csv'), None)
    if man:
        import csv, io
        for row in csv.DictReader(io.StringIO(z.read(man).decode('utf-8', 'replace'))):
            key = (row.get('file') or row.get('name') or row.get('path') or '').split('/')[-1]
            sha = (row.get('sha256') or '').strip().lower()
            if key and sha:
                stated[key] = sha
        print('manifest   : %s names %d file(s) with a sha256' % (man, len(stated)))

    rows = []
    for name in z.namelist():
        m = MEMBER.match(name)
        if not m:
            m = FLAT.match(name)
        if not m:
            continue
        n = int(m.group(1))
        data = z.read(name)
        if MEMBER.match(name):
            base = 'L%02d_%s_EN' % (n, m.group(2))
        else:
            base = 'L%02d' % n
        open(os.path.join(a.out, base + '.pdf'), 'wb').write(data)
        json.dump({'lesson': n, 'title': titles.get(n, ''), 'source_member': name},
                  open(os.path.join(a.out, base + '.json'), 'w'), ensure_ascii=False)
        got = hashlib.sha256(data).hexdigest()
        want = stated.get(name.split('/')[-1])
        if want and want != got:
            print('REFUSED: %s is %s and the MANIFEST says %s' % (name, got[:12], want[:12]))
            return 1
        rows.append((n, base, len(data), want or got))

    if not rows:
        print('REFUSED: the pack carries no Lessons/L<n>_..._EN.pdf members')
        return 1
    rows.sort()
    nums = [r[0] for r in rows]
    if titles and sorted(titles) != nums:
        print('REFUSED: lessons.json names lessons %s and the pack carries %s - the two disagree'
              % (sorted(titles), nums))
        return 1
    missing = [n for n in nums if not titles.get(n)]
    open(os.path.join(a.out, 'HASHES.txt'), 'w').write(
        '\n'.join('%s  %s.pdf' % (r[3], r[1]) for r in rows) + '\n')

    print('pack       : %s (%d bytes)' % (os.path.basename(a.pack), os.path.getsize(a.pack)))
    print('lessons    : %d (%s)' % (len(rows), ', '.join('L%d' % n for n in nums)))
    print('manifest   : %s' % ('the lane\'s MANIFEST.csv, every hash checked against the bytes'
                              if stated else 'HASHES.txt computed from the members'))
    print('titles     : %d from the pack\'s lessons.json%s'
          % (len(titles), (', %d without one' % len(missing)) if missing else ''))
    print('written    : %s (%d PDFs + %d metas + HASHES.txt)'
          % (a.out, len(rows), len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
