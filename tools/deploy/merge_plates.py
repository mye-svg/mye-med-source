#!/usr/bin/env python3
"""Apply a consolidated plate package: row edits with a "from" check, then report.

Never forces. If a row's current value is not what the package says it was when the package was
built, the row moved and that is information: it is listed and left alone.
"""
import argparse, json, os, sys, zipfile

def find_item(container, key, cid):
    rows = container.get(key)
    if rows is None:
        return None, None
    if isinstance(rows, dict) and isinstance(rows.get('items'), list):
        rows = rows['items']
    if isinstance(rows, dict):
        for k, v in rows.items():
            if isinstance(v, dict) and v.get('id') == cid:
                return v, k
        return None, None
    for v in rows:
        if isinstance(v, dict) and v.get('id') == cid:
            return v, None
    return None, None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pkg', action='append', required=True,
                    help='repeatable, applied in the order given - the gap package must come after '
                         '11-108 because one card is in both and the later render must win')
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    edits = []
    for pkg in a.pkg:
        z = zipfile.ZipFile(pkg)
        names = [n for n in z.namelist() if n.startswith('row-edits') and n.endswith('.json')]
        if not names:
            print('  %s: plates only, no row edits' % os.path.basename(pkg))
            continue
        name = names[0]
        ed = json.loads(z.read(name))
        print('  %s: %d edit(s) from %s' % (os.path.basename(pkg), len(ed['edits']), name))
        edits += ed['edits']
    cache = {}
    applied = same = moved = missing = 0
    moved_list = []
    for e in edits:
        cid, key = e['id'], e['key']
        for f in e['files']:
            p = os.path.join(a.tree, f)
            if p not in cache:
                cache[p] = json.load(open(p, encoding='utf-8'))
            doc = cache[p]
            item, _ = find_item(doc, key, cid)
            if item is None:
                # the package's key can be short: bio-c11-v1841 arrives as "bio/0" while the row
                # lives at "bio/0/3". Find it by id rather than skip a card the lane verified.
                for k2 in doc:
                    it2, _2 = find_item(doc, k2, cid)
                    if it2 is not None:
                        item, key = it2, k2
                        moved_list.append('%s: edit said %s, found at %s' % (cid, e['key'], k2))
                        break
            if item is None:
                missing += 1
                moved_list.append('%s %s: row not found in %s' % (cid, key, f))
                continue
            drift = [k for k, v in (e.get('from') or {}).items() if k in item and item.get(k) != v]
            if drift:
                moved += 1
                moved_list.append('%s %s: %s differ in %s (%s -> now %r)' % (
                    cid, key, ','.join(drift), f,
                    {k: e['from'][k] for k in drift}, {k: item.get(k) for k in drift}))
                continue
            if all(item.get(k) == v for k, v in (e.get('set') or {}).items()):
                same += 1
                continue
            if a.apply:
                item.update(e.get('set') or {})
            applied += 1
    print('cards %d | rows written %d | already correct %d | moved %d | row missing %d'
          % (len(edits), applied, same, moved, missing))
    for line in moved_list[:15]:
        print('  ', line)
    if len(moved_list) > 15:
        print('   ... %d more' % (len(moved_list) - 15))
    if a.apply:
        for p, doc in cache.items():
            json.dump(doc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print('wrote %d file(s)' % len(cache))
    else:
        print('REHEARSAL: nothing written')
    return 0

if __name__ == '__main__':
    sys.exit(main())
