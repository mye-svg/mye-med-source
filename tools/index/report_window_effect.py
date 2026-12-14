#!/usr/bin/env python3
"""What a window actually changed, counted from the tree rather than from the file list.

Three numbers, kept apart because they mean different things to a student:
  opened   rows that could not be opened before and resolve now
  rebuilt  rows that already resolved and now point at a different member
  unchanged rows that resolved then and resolve now to the same member

A member "resolves" when the path names a file inside the part's pack, or a file on disk when the path
is absolute. That is the test a student's tap goes through.

    tools/index/report_window_effect.py --tree /tmp/msk22 --before tools/index/index-before-window-20261214.json
"""
import argparse, json, os, sys, zipfile


def pack_for(tree, subj, ch, part):
    for cand in ('packs/%s-ch%s-p%s.zip' % (subj, ch, part), 'paid-packs/%s-ch%s-p%s.zip' % (subj, ch, part)):
        p = os.path.join(tree, cand)
        if os.path.exists(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--before', required=True)
    a = ap.parse_args()
    before = json.load(open(a.before, encoding='utf-8'))
    after = json.load(open(os.path.join(a.tree, 'content-index.json'), encoding='utf-8'))
    counts = {'opened': 0, 'rebuilt': 0, 'unchanged': 0, 'lost': 0, 'still_missing': 0}
    detail = {'opened': [], 'rebuilt': [], 'lost': []}
    for subj, s in after['subjects'].items():
        for ch, chd in s.get('chapters', {}).items():
            for part, pd in chd.get('parts', {}).items():
                zp = pack_for(a.tree, subj, ch, part)
                members = set()
                if zp:
                    with zipfile.ZipFile(zp) as z:
                        members = {n.lstrip('/') for n in z.namelist()}

                def resolves(path):
                    if not path:
                        return False
                    path = str(path)
                    if path.startswith('/'):
                        return os.path.exists(os.path.join(a.tree, path.lstrip('/')))
                    return path.lstrip('/') in members

                old = {}
                bp = before.get('subjects', {}).get(subj, {}).get('chapters', {}).get(ch, {}).get('parts', {}).get(part)
                if bp:
                    old = {r['n']: r.get('en') for r in bp.get('lessons', [])}
                for row in pd.get('lessons', []):
                    now, was = row.get('en'), old.get(row['n'])
                    if resolves(now) and not resolves(was):
                        counts['opened'] += 1
                        detail['opened'].append('%s/%s/%s L%s' % (subj, ch, part, row['n']))
                    elif resolves(now) and resolves(was) and now != was:
                        counts['rebuilt'] += 1
                        detail['rebuilt'].append('%s/%s/%s L%s' % (subj, ch, part, row['n']))
                    elif resolves(now):
                        counts['unchanged'] += 1
                    elif resolves(was) and not resolves(now):
                        counts['lost'] += 1
                        detail['lost'].append('%s/%s/%s L%s' % (subj, ch, part, row['n']))
                    else:
                        counts['still_missing'] += 1
    print('opened (could not open before, opens now): %d' % counts['opened'])
    print('rebuilt (resolved before, different member now): %d' % counts['rebuilt'])
    print('unchanged: %d   still missing: %d   LOST (regression): %d'
          % (counts['unchanged'], counts['still_missing'], counts['lost']))
    for k in ('opened', 'rebuilt', 'lost'):
        if detail[k]:
            print('\n%s:' % k)
            for d in detail[k]:
                print('  ', d)
    return 1 if counts['lost'] else 0


if __name__ == '__main__':
    sys.exit(main())
