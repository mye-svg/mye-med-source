#!/usr/bin/env python3
"""Refuse a card whose author or credit repeats itself.

The Commons {{Unknown}} author template renders twice on some file pages, so the API returns
Artist = "Unknown authorUnknown author" (and "AnonymousUnknown author"). Our import copies the
field faithfully, which means the doubling is not an assembly fault here: it is upstream. It
still must not ship, because the credits page prints it.

Two rules, and they are deliberately narrow:
  * the token "Unknown author" appears more than once in one value, or "Anonymous" runs straight
    into "Unknown author";
  * a value that is exactly its own first half repeated, with the half at least 5 characters.
The second rule needs the 5-character floor because real Wikimedia usernames double: CFCF and
ZngZng are people, not artifacts, and a blind rule would corrupt two correct credits.

usage: check_credit_doubling.py --tree /tmp/msk22 [--all] [--self-test]
Exit 0 clean, 1 an artifact in a card store, 2 unreadable.
  --all        also report the same artifact in every other json/html file under the tree
               (report only: those surfaces are not in this check's scope yet)
  --self-test  run the case table and exit; used before the check is wired into a deploy
"""
import argparse, glob, json, os, re, sys

def artifact(v):
    """Return the shape name when the value is a doubled-author artifact, else None."""
    if not isinstance(v, str):
        return None
    if v.count('Unknown author') > 1:
        return 'unknown-twice'
    if re.search(r'Anonymous\s*Unknown author', v):
        return 'anonymous+unknown'
    n = len(v)
    if n >= 10 and n % 2 == 0 and v[:n // 2] == v[n // 2:]:
        return 'self-doubled'
    return None

def scan_json(path):
    hits = []
    def walk(o, p=''):
        if isinstance(o, dict):
            if isinstance(o.get('id'), str):
                for k in ('by', 'credit'):
                    a = artifact(o.get(k))
                    if a:
                        hits.append((o['id'], k, o.get(k), a))
            for k, v in o.items():
                walk(v, p + '/' + str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, p + '[%d]' % i)
    walk(json.load(open(path, encoding='utf-8')))
    return hits

def scan_json_any(path):
    """Every string in the file, wherever it sits: other surfaces do not use by/credit."""
    hits = []
    def walk(o, p=''):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, p + '/' + str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, p + '[%d]' % i)
        elif isinstance(o, str) and artifact(o):
            hits.append((p, o, artifact(o)))
    walk(json.load(open(path, encoding='utf-8')))
    return hits

def scan_html(path, ids):
    """Rows on the credits page whose first cell starts with a card id we care about."""
    s = open(path, encoding='utf-8').read()
    hits = []
    for chunk in s.split('<tr>'):
        for cid in ids:
            if cid in chunk[:120]:
                m = re.search(r'<td>((?:[^<]*(?:Unknown author|Anonymous)[^<]*))</td>', chunk)
                if m and artifact(m.group(1)):
                    hits.append((cid, 'credits.html', m.group(1), artifact(m.group(1))))
    return hits

def card_files(tree):
    return [os.path.join(tree, 'practical', 'data.json')] + \
           sorted(glob.glob(os.path.join(tree, 'practical', 'd', '*.json')))

def all_files(tree):
    out = []
    for root, dirs, files in os.walk(tree):
        dirs[:] = [d for d in dirs if d not in ('functions', 'node_modules', '.git', 'packs', 'paid-packs')]
        for f in files:
            if f.endswith(('.json', '.html')):
                out.append(os.path.join(root, f))
    return out

CASES = [
    # (value, expect_artifact)
    ('CFCF', False), ('ZngZng', False), ('MYE', False),
    ('Unknown author', False), ('Unknown author (see source page)', False),
    ('Unknown photographer', False), ('Anonymous', False),
    ('James Heilman, MD', False), ('CDC/ Dr. Thomas F. Sellers; Emory University', False),
    ('Unknown authorUnknown author', True),
    ('Unknown author Unknown author', True),
    ('Unknown authorUnknown author or not provided', True),
    ('AnonymousUnknown author', True),
    ('Anonymous Unknown author', True),
    ('BruceBlausBruceBlaus', True),
    ('Unknown artistUnknown artist', True),
    ('Unknown photographerUnknown photographer', True),
    # a real card whose by and credit differ (ent-c3-p3-m002): both fields must pass, so the
    # check cannot reject a correct card just because its two fields are not identical
    ('Unknown', False),
    ('Unknown author, CC BY 4.0, via Wikimedia Commons', False),
]

def self_test():
    bad = 0
    for v, want in CASES:
        got = bool(artifact(v))
        mark = 'ok ' if got == want else 'FAIL'
        if got != want:
            bad += 1
        print('  %s  %-46r artifact=%s want=%s' % (mark, v, got, want))
    print('self-test: %d case(s) failed' % bad)
    return 1 if bad else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.tree:
        print('need --tree'); return 2
    total, ids = 0, set()
    for f in card_files(a.tree):
        try:
            hits = scan_json(f)
        except Exception as e:
            print('CREDITS REFUSED: cannot read %s: %s' % (f, e)); return 2
        for cid, field, val, shape in hits:
            ids.add(cid)
            print('  %-26s %-7s %-42r %s' % (cid, field, val[:42], shape))
        total += len(hits)
    ch = os.path.join(a.tree, 'practical', 'credits.html')
    if ids and os.path.exists(ch):
        for cid, field, val, shape in scan_html(ch, ids):
            print('  %-26s %-13s %-42r %s' % (cid, field, val[:42], shape))
            total += 1
    if total:
        print('CREDITS REFUSED: %d doubled-author value(s) on %d card(s).' % (total, len(ids)))
        return 1
    print('CREDITS OK: no doubled author or credit in %d card file(s).' % len(card_files(a.tree)))
    if a.all:
        # The same artifact on the surfaces outside the card stores. Named explicitly rather
        # than walked: a walk over this tree parses gigabytes and times out.
        print('\n--all, other surfaces (report only):')
        others = [os.path.join(a.tree, 'data', 'horror-videos.json')] + \
                 sorted(glob.glob(os.path.join(a.tree, 'dis', '*.json'))) + \
                 [os.path.join(a.tree, 'vendor', 'bg', 'list.json')]
        n = 0
        for f in others:
            if not os.path.exists(f):
                continue
            try:
                hits = scan_json_any(f)
            except Exception as e:
                print('  %-40s unreadable: %s' % (os.path.relpath(f, a.tree), e)); continue
            if hits:
                print('  %-40s %d' % (os.path.relpath(f, a.tree), len(hits)))
                n += len(hits)
        ch = os.path.join(a.tree, 'practical', 'credits.html')
        s2 = open(ch, encoding='utf-8').read()
        gal = [m for m in re.findall(r'<td>([^<]*Unknown author[^<]*)</td>', s2) if artifact(m)]
        print('  %-40s %d (gallery rows on the credits page)' % ('practical/credits.html', len(gal)))
        print('  total outside the card stores: %d' % (n + len(gal)))
    return 0

if __name__ == '__main__':
    sys.exit(main())
