#!/usr/bin/env python3
"""Compare a pack index to the pack itself, with no network at all.

check_served.py answers three questions and stops at the first: is the served document the
pack (one HEAD), does the pack hold as many lessons as the index has rows, do the row titles
match the pack's titles. On 14 Dec 2026 the Pages Functions outage took the first question
away - /pf/<subj>/ch<N>/p<M>/en answers 404 for every part - so that check now reports one
finding per part and counts nothing else. This one answers questions two and three only, from
the tree, so the catalogue can still be reviewed while the site's reader door is broken.

usage: check_catalogue_offline.py --root /tmp/msk22 --all [--findings-json OUT]
"""
import argparse, glob, json, os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from title_key import matches
from check_served import merged_source

def read_pack_lessons(kind, zpath):
    try:
        if kind == 'zip':
            with zipfile.ZipFile(zpath) as z:
                if 'lessons.json' not in z.namelist():
                    return None
                return json.loads(z.read('lessons.json'))
        lp = os.path.join(zpath, 'lessons.json')
        return json.loads(open(lp, encoding='utf-8').read()) if os.path.exists(lp) else None
    except Exception:
        return None

def check(root, index_path, subj, chn, pn, pt, out):
    rows = pt.get('lessons') or []
    where = f"{subj} ch{chn} p{pn}"
    kind, zpath, entry, zsize = merged_source(root, subj, chn, pn)
    if not kind:
        out.append({'part': where, 'class': 'no-pack', 'values': {}})
        return
    lj = read_pack_lessons(kind, zpath)
    if isinstance(lj, list) and len(lj) != len(rows):
        out.append({'part': where, 'class': 'lesson-count',
                    'values': {'pack': len(lj), 'index': len(rows)}})
    if isinstance(lj, list):
        cand = [x.get('title_en') or '' for x in lj]
        missed = [r.get('title_en') for r in rows if not any(matches(r.get('title_en'), c) for c in cand)]
        if missed:
            out.append({'part': where, 'class': 'title',
                        'values': {'missed': len(missed), 'first': missed[0]}})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/tmp/msk22')
    ap.add_argument('--index', action='append', default=[])
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--findings-json', default='/tmp/mye/findings-offline.json')
    a = ap.parse_args()
    idx = a.index or (sorted(glob.glob(os.path.join(a.root, 'packs/index/*.json'))) if a.all else [])
    idx = [i if os.path.isabs(i) else os.path.join(a.root, i) for i in idx]
    out, parts = [], 0
    for p in idx:
        if p.endswith('.bak.rows') or not p.endswith('.json'):
            continue
        subj = os.path.basename(p)[:-5]
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            print('unreadable index', p, e); continue
        chapters = d.get('chapters') or {}
        items = chapters.items() if isinstance(chapters, dict) else [(c.get('n'), c) for c in chapters]
        for chn, ch in items:
            parts_map = (ch or {}).get('parts') or {}
            pitems = parts_map.items() if isinstance(parts_map, dict) else [(x.get('n'), x) for x in parts_map]
            for pn, pt in pitems:
                parts += 1
                check(a.root, p, subj, chn, pn, pt or {}, out)
    from collections import Counter
    c = Counter(f['class'] for f in out)
    print(f"indexes: {len(idx)}   parts: {parts}   findings: {len(out)}   by class: {dict(c)}")
    for f in out[:8]:
        print('  ', f['class'], f['part'], f['values'])
    json.dump(out, open(a.findings_json, 'w'), ensure_ascii=False)
    print('written:', a.findings_json)

if __name__ == '__main__':
    main()
