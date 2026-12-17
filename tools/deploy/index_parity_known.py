#!/usr/bin/env python3
"""Record the pack/index drift that is already live, with a hard ceiling.

Why this exists (17 Dec 2026): check_pack_index_parity.py refuses a deploy when a part's
packs/index row and the pack's own lessons.json disagree. Production was already serving 67
such parts, so the gate refused every deploy of the production tree, including a no-op one.
The owner's ruling: record them as tracked work, not as accepted state.

  - each entry carries the part, the lesson numbers that differ, the row hash, and the todo
    that fixes it;
  - "ceiling" is the number of drifting parts at the time of writing;
  - the gate refuses if the count goes UP (a work queue, not a waiver);
  - the gate also refuses if a recorded part's row CHANGED and still drifts: that is someone
    editing the row of a known-broken part instead of reconciling it.

Run it after a legitimate re-sync (drift should then shrink, never grow):

  tools/deploy/index_parity_known.py --tree /tmp/d_drama --todo todo-XXXX [--write]

Without --write it prints what it would record and touches nothing.
"""
import argparse, hashlib, json, os, sys, zipfile
from datetime import date

DEFAULT_WHY = ('row and pack disagree; tracked by {todo}, not accepted. Fix by re-syncing the '
               'row to the pack (tools/index/sync_part_titles.py) and re-running this recorder.')


def pack_titles(tree, subj, ch, part):
    for base in ('packs', 'paid-packs'):
        zp = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (subj, ch, part))
        if not os.path.exists(zp):
            continue
        try:
            z = zipfile.ZipFile(zp)
        except Exception:
            return None
        for nm in z.namelist():
            if nm.split('/')[-1] == 'lessons.json':
                lj = json.loads(z.read(nm))
                items = lj if isinstance(lj, list) else (lj.get('lessons') or [])
                items = [x for x in items if isinstance(x, dict)]
                out = []
                for x in items:
                    t = (x.get('title') or x.get('title_en') or '').strip()
                    if t:
                        out.append(t)
                return out
        return None
    return None


def row_sha(rowt):
    return hashlib.sha256('\n'.join(rowt).encode('utf-8')).hexdigest()[:16]


def scan(tree):
    idxdir = os.path.join(tree, 'packs', 'index')
    drift = []
    for fn in sorted(os.listdir(idxdir)):
        if not fn.endswith('.json') or fn.endswith('.bak'):
            continue
        subj = fn[:-5]
        if subj.endswith('-planned'):
            continue
        d = json.load(open(os.path.join(idxdir, fn), encoding='utf-8'))
        for ch, chv in (d.get('chapters') or {}).items():
            for pn, pv in (chv.get('parts') or {}).items():
                rows = pv.get('lessons') or []
                if not rows:
                    continue
                titles = pack_titles(tree, subj, ch, pn)
                if titles is None:
                    continue
                rowt = [(r.get('title_en') or r.get('title') or '').strip() for r in rows]
                if len(titles) == len(rowt) and titles == rowt:
                    continue
                nums = []
                for i, (x, y) in enumerate(zip(rowt, titles)):
                    if x != y:
                        n = rows[i].get('n')
                        nums.append(n if n is not None else i + 1)
                if len(rowt) > len(titles):
                    nums.extend(rows[i].get('n') or (i + 1) for i in range(len(titles), len(rowt)))
                drift.append({
                    'key': '%s/%s/%s' % (subj, ch, pn),
                    'row': len(rowt),
                    'pack': len(titles),
                    'lessons': nums,
                    'row_sha': row_sha(rowt),
                })
    return drift


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--todo', required=True)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    kp = os.path.join(a.tree, 'data', 'index-parity-known.json')
    old = {}
    if os.path.exists(kp):
        try:
            for k in json.load(open(kp, encoding='utf-8')).get('known', []):
                old[k['key']] = k
        except Exception as e:
            print('REFUSED: %s unreadable (%s)' % (kp, e))
            return 29
    drift = scan(a.tree)
    known = []
    for it in drift:
        prev = old.get(it['key']) or {}
        it['why'] = prev.get('why') or DEFAULT_WHY.format(todo=a.todo)
        it['todo'] = prev.get('todo') or a.todo
        known.append(it)
    doc = {
        'generated': date.today().isoformat(),
        'note': ('%d parts where packs/index/<subject>.json and the pack\'s own lessons.json disagree. '
                 'These are TRACKED, not accepted: %s fixes them. The ceiling is the count at the time '
                 'of writing - the parity gate refuses if drift grows, and refuses if a recorded part\'s '
                 'row changes while it still drifts.' % (len(known), a.todo)),
        'todo': a.todo,
        'ceiling': len(known),
        'known': sorted(known, key=lambda k: k['key']),
    }
    print('drift now: %d parts (previous file listed %d, ceiling %s)'
          % (len(known), len(old), (json.load(open(kp, encoding='utf-8')).get('ceiling') if os.path.exists(kp) else 'none')))
    for it in doc['known'][:8]:
        print('  %-18s row=%d pack=%d lessons=%s' % (it['key'], it['row'], it['pack'], it['lessons'][:6]))
    if len(doc['known']) > 8:
        print('  ... and %d more' % (len(doc['known']) - 8))
    if not a.write:
        print('DRY RUN: nothing written. Re-run with --write to record.')
        return 0
    with open(kp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('WROTE %s with %d entries, ceiling %d' % (kp, len(doc['known']), doc['ceiling']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
