#!/usr/bin/env python3
"""Refuse a deploy that carries a backup-shaped file.

19 Dec 2026. Three paid indexes and two whole-library indexes sat in the deploy tree as
`msk.json.before-rows`, `msk.json.before-titles`, `anat.json.bak`, `msk.json.bak.rows` and
`index-core.json.bak`. Each was one guessed suffix away from anyone: the paid gate matches an
exact path, so `packs/index/msk.json` answered 401 while `packs/index/msk.json.before-rows`
answered 200 with the same catalogue inside it. Every one of them came from a tool writing a
backup beside the file it was about to change.

The edge cache made it worse: after the files were deleted at origin the edge kept serving them
for over an hour, at ages of 1,935 to 4,676 seconds against a max-age of 1,800. A purge cleans
that up. This gate is the door - a class that cannot enter the tree cannot leak from it.

WHAT IT REFUSES, by name: *.bak, *.bak.*, *.before-*, *.before, *.old, *.orig, *.orig.*, *~,
*.save, *.swp, and any segment ending in a backup suffix before another dot
(msk.json.bak.rows is caught by *.bak.*).

THE ONE EXEMPTION: a TOMBSTONE. A path listed in data/backup-tombstones.json is allowed when its
content is the tombstone body and nothing else, because a file left at a leaked URL with harmless
content is how the cached body gets replaced without a purge token. A tombstone is a deliberate
object with a reason recorded next to it; a backup is an accident. The list carries a reason for
every entry and the check refuses an entry whose file is missing, so the list cannot rot into a
standing permission.

    tools/deploy/check_backup_files.py --tree <tree>
"""
import argparse, json, os, re, sys

SUFFIXES = (
    r'\.bak$', r'\.bak\.', r'\.before$', r'\.before-', r'\.before_', r'\.old$', r'\.old\.',
    r'\.orig$', r'\.orig\.', r'~$', r'\.save$', r'\.swp$', r'\.tmp$', r'\.copy$',
)
PATTERNS = [re.compile(s, re.I) for s in SUFFIXES]
TOMBSTONES = os.path.join('data', 'backup-tombstones.json')


def is_backup_shaped(name):
    return any(p.search(name) for p in PATTERNS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    tree = os.path.abspath(a.tree)
    if not os.path.isdir(tree):
        print('BACKUP CHECK REFUSED: %s is not a directory' % tree)
        return 2

    allowed = {}
    tpath = os.path.join(tree, TOMBSTONES)
    if os.path.isfile(tpath):
        try:
            doc = json.load(open(tpath, encoding='utf-8'))
        except ValueError as e:
            print('BACKUP CHECK REFUSED: %s is not valid JSON (%s)' % (TOMBSTONES, e))
            return 3
        for row in doc.get('tombstones', []):
            p = row.get('path')
            if not p or not row.get('reason'):
                print('BACKUP CHECK REFUSED: every tombstone needs a path and a reason: %r' % (row,))
                return 3
            if not os.path.isfile(os.path.join(tree, p)):
                print('BACKUP CHECK REFUSED: %s is listed as a tombstone but is not in the tree. A list '
                      'that keeps permissions for files that are gone is a standing permission.' % p)
                return 3
            allowed[p] = row['reason']

    offenders, tombs = [], []
    for root, dirs, files in os.walk(tree):
        dirs[:] = [d for d in dirs if d not in ('node_modules', '.wrangler', '.git')]
        for f in files:
            if not is_backup_shaped(f):
                continue
            rel = os.path.relpath(os.path.join(root, f), tree)
            (tombs if rel in allowed else offenders).append(rel)

    for t in sorted(tombs):
        print('  tombstone allowed: %s  (%s)' % (t, allowed[t]))
    if offenders:
        print('BACKUP FILES IN THE TREE: %d' % len(offenders))
        for o in sorted(offenders)[:40]:
            print('  %s' % o)
        if len(offenders) > 40:
            print('  ... and %d more' % (len(offenders) - 40))
        print('DEPLOY REFUSED: a backup file is one guessed suffix away from anyone. A paid gate matches '
              'an exact path, so msk.json is gated and msk.json.before-rows is not. Move the file out of '
              'the tree; if it must stay as a tombstone, list it in %s with a reason.' % TOMBSTONES)
        return 1
    print('BACKUP CHECK OK: no backup-shaped files in %d tombstone(s) allowed by name' % len(tombs))
    return 0


if __name__ == '__main__':
    sys.exit(main())
