#!/usr/bin/env python3
"""Normalise the Commons doubled-author artifact on the cards that carry it.

The value comes from Commons itself (the {{Unknown}} author template renders twice), so this is
a display repair, not an import repair. It writes the SAME normalised value to both stores, the
data file and the shard, because a card lives in two files and a fix to one leaves them
disagreeing with themselves.

Mapping, and nothing else:
  "Unknown authorUnknown author"  -> "Unknown author"
  "Unknown author Unknown author" -> "Unknown author"
  "AnonymousUnknown author"       -> "Anonymous"
  and the same inside a longer credit string, e.g.
  "Unknown author Unknown author, Public domain, via Wikimedia Commons"
    -> "Unknown author, Public domain, via Wikimedia Commons"

usage: fix_credit_doubling.py --tree /tmp/msk22 [--apply] [--backup DIR]
Without --apply it prints what it would change and writes nothing.
"""
import argparse, glob, json, os, re, shutil, sys, time

def normalise(v):
    if not isinstance(v, str):
        return v
    out = v
    out = re.sub(r'Anonymous\s*Unknown author', 'Anonymous', out)
    prev = None
    while prev != out:                      # collapse three or more copies too
        prev = out
        out = re.sub(r'Unknown author[\s,]*Unknown author', 'Unknown author', out)
    return out

def fix_json(path, apply_it, report):
    j = json.load(open(path, encoding='utf-8'))
    changed = []
    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get('id'), str):
                for k in ('by', 'credit'):
                    if isinstance(o.get(k), str):
                        nv = normalise(o[k])
                        if nv != o[k]:
                            changed.append((o['id'], k, o[k], nv))
                            if apply_it:
                                o[k] = nv
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    if changed and apply_it:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(j, f, ensure_ascii=False, separators=(',', ':'))
    for c in changed:
        report.append((os.path.basename(path),) + c)
    return len(changed)

def fix_credits_html(path, ids, apply_it, report):
    s = open(path, encoding='utf-8').read()
    chunks = s.split('<tr>')
    n = 0
    for i, chunk in enumerate(chunks):
        head = chunk[:160]
        hit = next((c for c in ids if c in head), None)
        if not hit:
            continue
        def rep(m):
            nv = normalise(m.group(1))
            return '<td>%s</td>' % nv if nv != m.group(1) else m.group(0)
        new = re.sub(r'<td>([^<]*Unknown author[^<]*)</td>', rep, chunk)
        if new != chunk:
            report.append(('credits.html', hit, 'author cell', 'normalised'))
            n += 1
            chunks[i] = new
    if n and apply_it:
        open(path, 'w', encoding='utf-8').write('<tr>'.join(chunks))
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--backup', default=None)
    a = ap.parse_args()
    tree = a.tree
    files = [os.path.join(tree, 'practical', 'data.json')] + \
            sorted(glob.glob(os.path.join(tree, 'practical', 'd', '*.json')))
    if a.apply and a.backup:
        os.makedirs(a.backup, exist_ok=True)
        for f in files:
            shutil.copy2(f, os.path.join(a.backup, os.path.basename(f)))
        shutil.copy2(os.path.join(tree, 'practical', 'credits.html'),
                     os.path.join(a.backup, 'credits.html'))
        print('backup: %s' % a.backup)
    report, ids, total = [], set(), 0
    for f in files:
        n = fix_json(f, a.apply, report)
        total += n
    for r in report:
        ids.add(r[1])
    n = fix_credits_html(os.path.join(tree, 'practical', 'credits.html'), ids, a.apply, report)
    total += n
    for row in report:
        if len(row) == 5:
            print('  %-20s %-26s %-7s %r -> %r' % row)
        else:
            print('  %s' % (row,))
    print('%s %d value(s) on %d card(s).' % ('CHANGED' if a.apply else 'WOULD CHANGE', total, len(ids)))
    return 0

if __name__ == '__main__':
    sys.exit(main())
