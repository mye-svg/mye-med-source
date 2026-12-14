#!/usr/bin/env python3
"""The same Commons doubled-author artifact, on the surfaces outside the card stores.

Four places print an image author besides the cards: the horror video image credits, the
background image list, the disease gallery, and the gallery rows on the credits page. All of
them copied the same Commons Artist field, so all of them carry the same artifact.

One value is NOT normalised, because its licence requires a named attribution and Commons has
one: File:Vase (AM 1936.73-6).jpg is CC BY 4.0 with AttributionRequired=true and
Attribution="Auckland Museum". Printing "Unknown author" there would drop a real attribution,
so it takes the name the licence requires.

usage: fix_credit_doubling_surfaces.py --tree /tmp/msk22 [--apply] [--backup DIR]
"""
import argparse, json, os, re, shutil, sys

ATTRIBUTED = {
    # Commons file name (underscores or spaces, either way) -> the attribution its licence requires
    'Vase (AM 1936.73-6).jpg': 'Auckland Museum',
}

def attribution_for(name):
    if not name:
        return None
    n = str(name).split(':')[-1].replace('_', ' ').strip()
    return ATTRIBUTED.get(n)

def normalise(v):
    if not isinstance(v, str):
        return v
    out = re.sub(r'Anonymous\s*Unknown author', 'Anonymous', v)
    prev = None
    while prev != out:                      # any "Unknown <word>" repeated, with or without a separator
        prev = out
        out = re.sub(r'(Unknown \w+)[\s,]*\1', r'\1', out)
    return out

def is_artifact(v):
    # If normalising would change it, it carries the artifact. That covers "Unknown author",
    # "Unknown artist" and "AnonymousUnknown author" without touching a name that doubles for
    # real, which normalise() leaves alone.
    return isinstance(v, str) and normalise(v) != v

def fix_json(path, key, apply_it, report, name_key=None):
    j = json.load(open(path, encoding='utf-8'))
    n = 0
    def walk(o):
        nonlocal n
        if isinstance(o, dict):
            if is_artifact(o.get(key)):
                new = attribution_for(o.get(name_key)) if name_key else None
                new = new or normalise(o[key])
                if new != o[key]:
                    report.append((os.path.basename(path), o.get(key)[:44], new[:44]))
                    if apply_it:
                        o[key] = new
                    n += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    if n and apply_it:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(j, f, ensure_ascii=False, separators=(',', ':'))
    return n

def fix_credits_page(path, apply_it, report, drop_ids):
    s = open(path, encoding='utf-8').read()
    chunks = s.split('<tr>')
    kept, n, dropped = [], 0, []
    for c in chunks:
        m = re.match(r'<td class="ltr">([a-z0-9][a-z0-9-]*?)(?=[<A-Z\u0600-\u06FF\s]|</td>|$)', c)
        cid = m.group(1) if m else None
        if cid in drop_ids:
            dropped.append(cid)
            continue
        if re.match(r'<td class="ltr">[^<]*\.[A-Za-z]{2,4}<', c):   # gallery row: filename, not a card
            new = re.sub(r'<td>([^<]*Unknown author[^<]*)</td>',
                         lambda mm: '<td>%s</td>' % normalise(mm.group(1)) if is_artifact(mm.group(1)) else mm.group(0), c)
            if new != c:
                n += 1
                report.append(('credits.html', 'gallery row', 'normalised'))
                c = new
        kept.append(c)
    if (n or dropped) and apply_it:
        open(path, 'w', encoding='utf-8').write('<tr>'.join(kept))
    return n, dropped

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--backup', default=None)
    ap.add_argument('--drop-stale-row', action='append', default=[],
                    help='a credits-page row id with no card behind it, approved for removal')
    ap.add_argument('--drop-stale-file', default=None,
                    help='a file of such ids, one per line (kept in the repo next to the audit index)')
    a = ap.parse_args()
    drop = set(a.drop_stale_row or [])
    if a.drop_stale_file:
        drop |= {l.strip() for l in open(a.drop_stale_file, encoding='utf-8') if l.strip()}
    files = {
        'data/horror-videos.json': ('a', 'f'),
        'vendor/bg/list.json': ('author', 'title'),
        'dis/dis-1.json': ('artist', 'file'),
    }
    if a.apply and a.backup:
        os.makedirs(a.backup, exist_ok=True)
        for rel in files:
            shutil.copy2(os.path.join(a.tree, rel), os.path.join(a.backup, os.path.basename(rel)))
        shutil.copy2(os.path.join(a.tree, 'practical', 'credits.html'),
                     os.path.join(a.backup, 'credits.html'))
        print('backup: %s' % a.backup)
    report, total = [], 0
    for rel, (key, name_key) in files.items():
        n = fix_json(os.path.join(a.tree, rel), key, a.apply, report, name_key)
        print('%-28s %d' % (rel, n))
        total += n
    n, dropped = fix_credits_page(os.path.join(a.tree, 'practical', 'credits.html'),
                                  a.apply, report, drop)
    print('%-28s %d gallery row(s), %d stale row(s) dropped' % ('practical/credits.html', n, len(dropped)))
    total += n
    for r in report:
        print('   ', r)
    print('%s %d value(s)%s' % ('CHANGED' if a.apply else 'WOULD CHANGE', total,
                                (', dropped ' + ', '.join(dropped)) if dropped else ''))
    return 0

if __name__ == '__main__':
    sys.exit(main())
