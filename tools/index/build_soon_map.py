#!/usr/bin/env python3
"""Put the filler lessons into the app's existing "soon" list instead of dropping their rows.

19 Dec 2026. The app already has this state: data/lessons-soon.json maps a pack key to lesson
numbers, and a row in that list renders as "soon" with no download (js/app.js, __soonHas). It is
live today for eleven msk packs. So a filler lesson that sits among real ones needs no new UI and
no renumbering: it keeps its number and its title, and stops offering a download.

That is option (a) as ruled. It is a visible content change and the owner sees it before it ships.

    build_soon_map.py --tree DIR [--write]

Filler is the text signature, never size: page 1 of the member, "the set " three or more times. A
three-hit threshold cannot tell the body's thermostat from a broken template - physiology says
"the set point" - so the report prints what it matched and how much it read.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drop_stub_rows import member_text, is_stub  # noqa: E402

SOON = os.path.join('data', 'lessons-soon.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--subjects', default='', help='comma list; default every subject with a shard')
    a = ap.parse_args()
    shard_dir = os.path.join(a.tree, 'packs', 'index')
    subs = [s.strip() for s in a.subjects.split(',') if s.strip()] or \
           sorted(f[:-5] for f in os.listdir(shard_dir) if f.endswith('.json'))
    soon = {}
    p = os.path.join(a.tree, SOON)
    if os.path.exists(p):
        soon = json.load(open(p, encoding='utf-8'))
    added = read = 0
    for sid in subs:
        fn = os.path.join(shard_dir, '%s.json' % sid)
        if not os.path.exists(fn):
            continue
        j = json.load(open(fn, encoding='utf-8'))
        for ch, cd in (j.get('chapters') or {}).items():
            for pn, pd in ((cd or {}).get('parts') or {}).items():
                rows = pd.get('lessons') or []
                for r in rows:
                    t = member_text(a.tree, sid, ch, pn, r.get('en') or '')
                    if t is None:
                        continue
                    read += 1
                    if not is_stub(r, t):
                        continue
                    key = '%s/ch%s/p%s' % (sid, ch, pn)
                    nums = set(soon.get(key) or [])
                    if int(r.get('n') or 0) not in nums:
                        nums.add(int(r.get('n') or 0))
                        added += 1
                    soon[key] = sorted(nums)
    print('SOON MAP: %d members read, %d lesson(s) added, %d pack key(s) in the file'
          % (read, added, len(soon)))
    for k in sorted(soon)[:12]:
        print('  %-16s %s' % (k, soon[k]))
    if a.write:
        json.dump(soon, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %s' % p)
    else:
        print('REHEARSAL: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
