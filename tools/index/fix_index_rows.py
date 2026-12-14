#!/usr/bin/env python3
"""Repair catalogue rows whose path is wrong, in two separate steps, from the packs.

Two defects, both measured on 14 Dec 2026:

  wrong-number (119 rows in 50 parts): the row says lesson 19 and its path opens lesson 1's file.
    A student acting on that studies the wrong lesson and never finds out. The row's own number is
    the promise; if the pack has no member for that number the lesson is MISSING, so the path is
    removed rather than pointed at a neighbour - which is the state 3,112 rows already have.

  wrong-path (1,016 rows): the pack carries a member with exactly the row's lesson number, under a
    different filename, and the row's path names something that is not there. The member is the
    truth, so the row is pointed at it.

Neither step renumbers anything: file names, footers and cross-references depend on the numbers, so
a path that matches its number is the fix.

    tools/index/fix_index_rows.py --tree <tree> --step wrong-number [--apply]
    tools/index/fix_index_rows.py --tree <tree> --step wrong-path   [--apply]
"""
import argparse, json, os, re, sys, zipfile, collections

AUX = re.compile(r'merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|part[_\-]?doc', re.I)


def lesson_no(name):
    b = name.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, b, re.I)
        if m:
            return int(m.group(1))
    return None


def pack(tree, subj, c, p):
    for d in ('packs', 'paid-packs'):
        f = os.path.join(tree, d, '%s-ch%s-p%s.zip' % (subj, c, p))
        if os.path.exists(f):
            return f
    return None


def scan(tree, step):
    idx = json.load(open(os.path.join(tree, 'content-index.json'), encoding='utf-8'))
    changed = []
    per_part = collections.Counter()
    for subj, s in idx['subjects'].items():
        for c, ch in s.get('chapters', {}).items():
            for p, part in ch.get('parts', {}).items():
                z = pack(tree, subj, c, p)
                if not z:
                    continue
                members = [n.lstrip('/') for n in zipfile.ZipFile(z).namelist()]
                mset = set(members)
                by_num = {}
                for n in members:
                    if n.lower().endswith('.pdf') and not AUX.search(n.split('/')[-1]):
                        k = lesson_no(n)
                        if k is not None:
                            by_num.setdefault(k, n)
                key = '%s/%s/%s' % (subj, c, p)
                for r in part.get('lessons', []):
                    n = r.get('n')
                    if not isinstance(n, int):
                        continue
                    for f in ('en', 'ar'):
                        w = r.get(f)
                        if not w or str(w).startswith('/'):
                            continue
                        rel = str(w).lstrip('/')
                        if rel in mset:
                            if step == 'wrong-number' and lesson_no(rel) and lesson_no(rel) != n:
                                del r[f]
                                changed.append({'part': key, 'lesson': n, 'field': f,
                                                'was': rel, 'now': None,
                                                'reason': 'opened lesson %d' % lesson_no(rel)})
                                per_part[key] += 1
                        elif step == 'wrong-path' and n in by_num:
                            r[f] = by_num[n]
                            changed.append({'part': key, 'lesson': n, 'field': f,
                                            'was': rel, 'now': by_num[n],
                                            'reason': 'the pack carries this lesson under another name'})
                            per_part[key] += 1
    return idx, changed, per_part


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--step', required=True, choices=('wrong-number', 'wrong-path'))
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--report', default=None)
    a = ap.parse_args()
    idx, changed, per_part = scan(a.tree, a.step)
    print('step %s: %d row field(s) would change in %d part(s)' % (a.step, len(changed), len(per_part)))
    for key, n in per_part.most_common(10):
        print('  %-16s %d' % (key, n))
    for c in changed[:5]:
        print('  e.g. %s L%d %s: %s -> %s' % (c['part'], c['lesson'], c['field'], c['was'], c['now']))
    if a.report:
        json.dump({'step': a.step, 'count': len(changed), 'parts': len(per_part),
                   'largest': per_part.most_common(10), 'changes': changed},
                  open(a.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if not a.apply:
        print('DRY RUN: nothing written.')
        return 0
    path = os.path.join(a.tree, 'content-index.json')
    tmp = path + '.new'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)
    print('APPLIED to %s' % path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
