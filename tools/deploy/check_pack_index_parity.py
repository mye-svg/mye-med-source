#!/usr/bin/env python3
"""Refuse a deploy when a pack and its row in packs/index/<subject>.json disagree.

The row in packs/index/<subject>.json is what the app lists as a part's lessons; the pack's
own lessons.json is what the part actually contains. When a part is rebuilt and the row is
not re-synced, the app shows names that describe a document it no longer serves - on
15 Dec 2026 anes 1/2 listed "lessons" as its first lesson while the pack carried
"The difficult airway: definitions and the DAS framework". A wrong label is not reported by
anyone, which is why this refuses instead of warning.

Compares, per part: the number of lessons, and each lesson title in order.
Parts listed in --known are known drift and are printed, not refused.

Exit 0 clean, 29 on any unknown disagreement, 20 when the tree has no packs/index at all.
"""
import argparse, hashlib, json, os, sys, zipfile

def pack_titles(tree, subj, ch, part):
    for base in ('packs', 'paid-packs'):
        zp = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (subj, ch, part))
        if not os.path.exists(zp):
            continue
        try:
            z = zipfile.ZipFile(zp)
        except Exception:
            return None, 'unreadable zip'
        for nm in z.namelist():
            if nm.split('/')[-1] == 'lessons.json':
                lj = json.loads(z.read(nm))
                items = lj if isinstance(lj, list) else (lj.get('lessons') or [])
                items = [x for x in items if isinstance(x, dict)]
                out = []
                for i, x in enumerate(items, 1):
                    t = (x.get('title') or x.get('title_en') or '').strip()
                    if t:
                        out.append(t)
                return out, None
        return None, 'no lessons.json'
    return None, 'no pack'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--known', default='')
    ap.add_argument('--show', type=int, default=25)
    a = ap.parse_args()
    idxdir = os.path.join(a.tree, 'packs', 'index')
    if not os.path.isdir(idxdir):
        print('PARITY REFUSED: %s has no packs/index - the app would list nothing' % a.tree)
        return 20
    known = {}
    ceiling = None
    kp = a.known or os.path.join(a.tree, 'data', 'index-parity-known.json')
    if os.path.exists(kp):
        try:
            kdoc = json.load(open(kp, encoding='utf-8'))
            known = {k['key']: k for k in kdoc.get('known', [])}
            ceiling = kdoc.get('ceiling')
            if ceiling is None:
                ceiling = len(known)
        except Exception as e:
            print('PARITY REFUSED: %s is unreadable (%s)' % (kp, e))
            return 29
    else:
        ceiling = 0
    checked = same = nopack = 0
    unknown, grandfathered = [], []
    for fn in sorted(os.listdir(idxdir)):
        if not fn.endswith('.json') or fn.endswith('.bak'):
            continue
        subj = fn[:-5]
        if subj.endswith('-planned'):
            continue
        try:
            d = json.load(open(os.path.join(idxdir, fn), encoding='utf-8'))
        except Exception as e:
            print('PARITY REFUSED: packs/index/%s is not JSON (%s)' % (fn, e))
            return 29
        for ch, chv in (d.get('chapters') or {}).items():
            for pn, pv in (chv.get('parts') or {}).items():
                rows = pv.get('lessons') or []
                if not rows:
                    continue
                checked += 1
                titles, why = pack_titles(a.tree, subj, ch, pn)
                if titles is None:
                    nopack += 1
                    continue
                rowt = [(r.get('title_en') or r.get('title') or '').strip() for r in rows]
                if len(titles) == len(rowt) and titles == rowt:
                    same += 1
                    continue
                key = '%s/%s/%s' % (subj, ch, pn)
                item = {'key': key, 'row': len(rowt), 'pack': len(titles),
                        'first_diff': next((i for i, (x, y) in enumerate(zip(rowt, titles), 1) if x != y), None),
                        'row_sha': hashlib.sha256('\n'.join(rowt).encode('utf-8')).hexdigest()[:16]}
                (grandfathered if key in known else unknown).append(item)
    print('pack/index parity: %d parts checked, %d agree, %d known drift, %d unknown, %d with no pack titles'
          % (checked, same, len(grandfathered), len(unknown), nopack))
    for it in unknown[:a.show]:
        print('  UNKNOWN %-16s row=%d pack=%d first differing lesson=%s'
              % (it['key'], it['row'], it['pack'], it['first_diff']))
    if len(unknown) > a.show:
        print('  ... and %d more' % (len(unknown) - a.show))
    if unknown:
        # 19 Dec 2026: this used to prescribe the remedy - "re-sync the row". That advice is
        # right in only one direction. When the PACK is the wrong side (pgaudiovest ch3 p2
        # arrived with every title read as "M Y E _ N", a page header), following it would have
        # written the junk into the catalogue and turned this gate green while making the
        # product worse. A gate may say what disagrees; it may not say what to do unless it
        # knows which side is wrong, and it does not.
        print('PARITY REFUSED: %d part(s) where the catalogue row and the pack disagree about '
              'their lessons. Neither side is known to be correct: compare the two before '
              'syncing either. If the drift is deliberate, record it in %s with a reason.'
              % (len(unknown), kp))
        return 29
    # 17 Dec 2026, the owner's ruling: data/index-parity-known.json is a work queue, not a waiver.
    # It may only shrink. If drift grows past the recorded ceiling, the gate refuses.
    if ceiling is not None and len(grandfathered) > ceiling:
        print('PARITY REFUSED: known drift GREW from %d to %d parts. %s is a work queue, not a waiver - '
              'reconcile the new parts instead of recording them.' % (ceiling, len(grandfathered), kp))
        return 31
    # A recorded part whose row changed and still drifts is someone editing the row of a known-broken
    # part instead of reconciling it. That is exactly the case the ceiling must not hide.
    changed = []
    for it in grandfathered:
        was = (known.get(it['key']) or {}).get('row_sha')
        if was and was != it['row_sha']:
            changed.append(it['key'])
    if changed:
        print('PARITY REFUSED: %d recorded part(s) had their row edited and still disagree with the pack: %s. '
              'Reconcile the part (re-sync the row to the pack) instead of passing it through.'
              % (len(changed), ', '.join(changed[:8])))
        return 32
    print('PARITY OK (%d parts known drift, ceiling %d)' % (len(grandfathered), ceiling))
    return 0

if __name__ == '__main__':
    sys.exit(main())
