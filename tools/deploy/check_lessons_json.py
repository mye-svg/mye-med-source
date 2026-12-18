#!/usr/bin/env python3
"""Fail a pack whose lessons.json does not match the lesson PDFs inside it.

This is a gate, not a repair: it reports, it never writes. The repair is
tools/deploy/lesson_rows.py --write, and the long-term fix is that the pack builder
generates the record, so this gate should only ever catch an outside packer.

    tools/deploy/check_lessons_json.py --pack packs/phys-ch1-p1.zip
    tools/deploy/check_lessons_json.py --tree /tmp/d_drama        # every pack, summary

Exit codes: 0 clean, 1 disagreement, 2 usage.
"""
import argparse
import glob
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lesson_rows import rows_from_pack  # noqa: E402


def check(pack):
    """Return a list of human-readable problems. Empty means the record matches the files."""
    try:
        truth = rows_from_pack(pack)
    except SystemExit as e:
        return ['cannot derive rows: %s' % e]
    with zipfile.ZipFile(pack) as zf:
        names = zf.namelist()
        if 'lessons.json' not in names:
            return ['no lessons.json (the pack holds %d lesson PDFs)' % len(truth)]
        try:
            claimed = json.loads(zf.read('lessons.json'))
        except Exception:
            return ['lessons.json is not valid JSON']
    claimed = [r for r in claimed if isinstance(r, dict)]
    problems = []
    if len(claimed) != len(truth):
        problems.append('record lists %d lessons, pack holds %d' % (len(claimed), len(truth)))
    by_n = {}
    for r in claimed:
        n = r.get('n') if r.get('n') is not None else r.get('lesson')
        by_n[n] = r
    for t in truth:
        c = by_n.get(t['n'])
        if c is None:
            problems.append('lesson %d is in the pack and absent from the record' % t['n'])
            continue
        if c.get('pages') is not None and c.get('pages') != t['pages']:
            problems.append('lesson %d: record says %s pages, file is %d'
                            % (t['n'], c.get('pages'), t['pages']))
        named = c.get('en') or ''
        if named and named != t['en']:
            problems.append('lesson %d: record names %s, file is %s' % (t['n'], named, t['en']))
    return problems


def check_index(index_dir, tree):
    """A catalogue row must equal the sum of its own lesson rows, and each row must match its file.

    Added 17 Dec 2026 after 91 parts were found whose pages field disagreed with the sum of
    their own lesson rows (msk ch3 p1 said 5 pages while its 18 rows summed to 18), and 76 more
    whose lesson rows carried page counts the PDFs did not support.
    """
    import glob as _glob
    problems = []
    for path in sorted(_glob.glob(os.path.join(index_dir, '*.json'))):
        subj = os.path.basename(path)[:-5]
        if '.before' in subj or subj.endswith('-planned'):
            continue
        try:
            doc = json.load(open(path))
        except Exception:
            problems.append('%s: unreadable index' % subj)
            continue
        for cn, ch in (doc.get('chapters') or {}).items():
            for pn, part in ((ch or {}).get('parts') or {}).items():
                rows = [r for r in (part.get('lessons') or []) if isinstance(r, dict)]
                if not rows:
                    continue
                ssum = sum((r.get('pages') or 0) for r in rows)
                pages = part.get('pages')
                if pages is not None and abs(pages - ssum) > 1:
                    problems.append('%s ch%s p%s: part says %s pages, its own rows sum to %d'
                                    % (subj, cn, pn, pages, ssum))
                # The app builds its lesson list from `files` sorted numerically and takes the
                # title from lessons[position], so a row must NAME the file at its position.
                # Added 17 Dec 2026 after 44 parts were found with 554 positions naming the
                # wrong file (a student read one title and opened another lesson).
                filt = re.compile(r'(?:Lessons?/.*|named/.*_L\d+)_EN\.pdf$', re.I)
                listed = sorted([f for f in (part.get('files') or []) if filt.search(f)],
                                key=lambda x: (int((re.search(r'L(\d+)', os.path.basename(x)) or [0, 0])[1])
                                               if re.search(r'L(\d+)', os.path.basename(x)) else 0, x))
                for i, fn in enumerate(listed):
                    if i >= len(rows):
                        problems.append('%s ch%s p%s: the app lists %d lessons, the rows cover %d'
                                        % (subj, cn, pn, len(listed), len(rows)))
                        break
                    if (rows[i].get('en') or '') != fn:
                        problems.append('%s ch%s p%s position %d: title belongs to %s, the file is %s'
                                        % (subj, cn, pn, i + 1, os.path.basename(rows[i].get('en') or '?'),
                                           os.path.basename(fn)))
                pack = os.path.join(tree, 'packs', '%s-ch%s-p%s.zip' % (subj, cn, pn))
                if not os.path.exists(pack):
                    pack = os.path.join(tree, 'paid-packs', '%s-ch%s-p%s.zip' % (subj, cn, pn))
                if os.path.exists(pack):
                    try:
                        truth = {t['n']: t for t in rows_from_pack(pack)}
                    except SystemExit:
                        continue
                    for r in rows:
                        t = truth.get(r.get('n'))
                        if t and r.get('pages') is not None and r['pages'] != t['pages']:
                            problems.append('%s ch%s p%s lesson %s: row says %s pages, file is %d'
                                            % (subj, cn, pn, r.get('n'), r['pages'], t['pages']))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack')
    ap.add_argument('--tree')
    ap.add_argument('--index', help='check the catalogue against the packs (needs --tree)')
    a = ap.parse_args()
    if a.index:
        tree = a.tree or os.path.dirname(os.path.abspath(a.index))
        problems = check_index(a.index, tree)
        for p in problems[:40]:
            print(p)
        print('%d index problems' % len(problems))
        sys.exit(0 if not problems else 1)
    if a.pack:
        problems = check(a.pack)
        for p in problems:
            print(p)
        print('%s: %s' % (a.pack, 'CLEAN' if not problems else 'DISAGREES'))
        sys.exit(0 if not problems else 1)
    if not a.tree:
        ap.error('one of --pack or --tree is required')
    packs = sorted(glob.glob(os.path.join(a.tree, 'packs', '*.zip'))
                   + glob.glob(os.path.join(a.tree, 'paid-packs', '*.zip')))
    dirty = 0
    for pack in packs:
        problems = check(pack)
        if problems:
            dirty += 1
            if dirty <= 5:
                print('%s: %s' % (os.path.basename(pack), problems[0]))
    print('%d packs checked, %d disagree with their own files' % (len(packs), dirty))
    sys.exit(0 if dirty == 0 else 1)


if __name__ == '__main__':
    main()
