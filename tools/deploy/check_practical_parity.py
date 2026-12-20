#!/usr/bin/env python3
"""practical/d/*.json (the shards, source of truth) against practical/data.json (the fallback).

The app loads /practical/d/<subject>.json and falls back to /practical/data.json. A fallback
that silently disagrees with the thing it is a fallback for is worse than no fallback: a
student sees whichever copy answered. This fails the deploy when the two disagree on any
field a student sees.

usage: check_practical_parity.py --tree /tmp/msk22 [--json]
"""
import argparse, glob, json, os, sys

VISIBLE = ('credit', 'lic', 'img', 'title', 'q', 'a', 'px')


def load_shards(tree):
    cards, parts = {}, {}
    for p in sorted(glob.glob(os.path.join(tree, 'practical/d/*.json'))):
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        if not any(isinstance(v, dict) and isinstance(v.get('items'), list) for v in d.values()):
            continue
        for part, box in d.items():
            items = box.get('items') if isinstance(box, dict) else None
            if not isinstance(items, list):
                continue
            parts[part] = os.path.basename(p)
            for c in items:
                if isinstance(c, dict) and c.get('id'):
                    cards[c['id']] = c
    return cards, parts


def load_data(tree):
    p = os.path.join(tree, 'practical/data.json')
    if not os.path.exists(p):
        return {}, {}
    d = json.load(open(p, encoding='utf-8'))
    cards, parts = {}, {}
    if isinstance(d, dict):
        for part, box in d.items():
            items = box.get('items') if isinstance(box, dict) else None
            if not isinstance(items, list):
                continue
            parts[part] = 'data.json'
            for c in items:
                if isinstance(c, dict) and c.get('id'):
                    cards[c['id']] = c
    return cards, parts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--max-report', type=int, default=15)
    ap.add_argument('--known', default='',
                    help='JSON {ceiling, reason}. Problems up to the ceiling are printed as KNOWN '
                         'DRIFT and do not refuse; anything above it does. A ceiling that is never '
                         'printed is a gate that has been switched off quietly.')
    a = ap.parse_args()

    s_cards, s_parts = load_shards(a.tree)
    d_cards, d_parts = load_data(a.tree)
    problems = []

    for cid in sorted(set(s_cards) - set(d_cards)):
        problems.append((cid, 'missing from practical/data.json'))
    for cid in sorted(set(d_cards) - set(s_cards)):
        problems.append((cid, 'missing from the shards'))
    for cid in sorted(set(s_cards) & set(d_cards)):
        s, d = s_cards[cid], d_cards[cid]
        diff = [f for f in VISIBLE if str(s.get(f, '')) != str(d.get(f, ''))]
        if diff:
            problems.append((cid, 'differs on ' + ','.join(diff)))
    for part in sorted(set(s_parts) ^ set(d_parts)):
        problems.append((part, 'part present in only one store'))

    ceiling = None
    reason = ''
    if a.known:
        try:
            k = json.load(open(a.known, encoding='utf-8'))
            ceiling = k.get('ceiling')
            reason = k.get('reason', '')
        except Exception as e:
            print('PRACTICAL PARITY REFUSED: %s is unreadable (%s)' % (a.known, e))
            return 29

    if a.json:
        print(json.dumps({'cards_shards': len(s_cards), 'cards_data': len(d_cards),
                          'problems': len(problems),
                          'detail': problems[:a.max_report]}, ensure_ascii=False))
    else:
        print('PRACTICAL PARITY: %d cards in the shards, %d in practical/data.json, %d problem(s)'
              % (len(s_cards), len(d_cards), len(problems)))
        for cid, why in problems[:a.max_report]:
            print('  %s: %s' % (cid, why))
        if len(problems) > a.max_report:
            print('  ... and %d more' % (len(problems) - a.max_report))
    if problems and ceiling is not None:
        print('PRACTICAL PARITY KNOWN DRIFT: %d problem(s), ceiling %s - %s'
              % (len(problems), ceiling, reason))
        if len(problems) > ceiling:
            print('PRACTICAL PARITY REFUSED: %d problem(s) above the ceiling of %s - the drift grew'
                  % (len(problems), ceiling))
            return 1
        return 0
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
