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

MEMBER = re.compile(r'Lessons/L(\d+)_(.*)_EN\.pdf$', re.I)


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
            for r in json.loads(z.read('lessons.json')).get('lessons', []):
                n = int(r.get('n') or 0)
                t = r.get('title_en') or r.get('title') or ''
                if n:
                    titles[n] = t
        except Exception as e:
            print('REFUSED: the pack carries a lessons.json that will not parse (%s)' % e)
            return 1

    rows = []
    for name in z.namelist():
        m = MEMBER.match(name)
        if not m:
            continue
        n = int(m.group(1))
        data = z.read(name)
        base = 'L%02d_%s_EN' % (n, m.group(2))
        open(os.path.join(a.out, base + '.pdf'), 'wb').write(data)
        json.dump({'lesson': n, 'title': titles.get(n, ''), 'source_member': name},
                  open(os.path.join(a.out, base + '.json'), 'w'), ensure_ascii=False)
        rows.append((n, base, len(data), hashlib.sha256(data).hexdigest()))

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
    print('titles     : %d from the pack\'s lessons.json%s'
          % (len(titles), (', %d without one' % len(missing)) if missing else ''))
    print('written    : %s (%d PDFs + %d metas + HASHES.txt)'
          % (a.out, len(rows), len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
