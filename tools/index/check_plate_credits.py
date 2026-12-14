#!/usr/bin/env python3
"""A plate replacement must leave a record, and the catalogue must agree with it.

On 14 Dec 2026 a card's plate was replaced with original work, the manifest said "Original work",
and the card still credited the photographer whose photo the plate replaced. A credit is a licence
claim: printing the wrong one is worse than printing none, and the app sells this content.

So two checks, both from files in the tree:

  * every card the patch manifest calls original work must have a record that says so - a manifest
    entry whose card still carries an external licence is a replacement nobody finished;
  * every card whose image is a drawn replacement (a PNG in practical/img-replacements/ named for
    the card itself, which is the shape the drawn plates take) must not still carry an external
    licence either.

    tools/index/check_plate_credits.py --tree <tree>

exit 0 = every recorded replacement agrees with the catalogue, exit 1 = at least one does not,
exit 2 = the manifest is missing (reported UNVERIFIED, never PASS).
"""
import argparse, glob, json, os, sys

ORIGINAL = 'original work'


def is_original(lic):
    return str(lic or '').strip().lower().startswith('original')


def cards(tree):
    out = {}
    for f in glob.glob(os.path.join(tree, 'practical', 'd', '*.json')):
        d = json.load(open(f, encoding='utf-8'))
        if not isinstance(d, dict):
            continue
        for part in d.values():
            if not isinstance(part, dict):
                continue
            for it in part.get('items', []) or []:
                if isinstance(it, dict) and it.get('id'):
                    out[it['id']] = (os.path.basename(f), it)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    man_path = os.path.join(a.tree, 'practical', 'plate-patches.json')
    if not os.path.exists(man_path):
        print('UNVERIFIED: no patch manifest at practical/plate-patches.json')
        return 2
    man = json.load(open(man_path, encoding='utf-8'))
    by_id = cards(a.tree)
    bad = []
    for p in man.get('patches', []):
        cid = p.get('card_id')
        if not cid or not is_original(p.get('lic')):
            continue
        rec = by_id.get(cid)
        if not rec:
            bad.append((cid, 'recorded as original work, no card in practical/d'))
        elif not is_original(rec[1].get('lic')):
            bad.append((cid, 'recorded as original work, card still says %r by %r'
                        % (rec[1].get('lic'), rec[1].get('by'))))
    drawn = []
    for cid, (f, it) in by_id.items():
        img = it.get('img') or ''
        if 'img-replacements/' not in img:
            continue
        fn = img.split('/')[-1]
        if fn.rsplit('.', 1)[0].replace('-', '') != cid.replace('-', ''):
            continue
        if fn.lower().endswith('.png') and not is_original(it.get('lic')):
            drawn.append((cid, it.get('lic'), it.get('by'), f))
    print('manifest entries: %d' % len(man.get('patches', [])))
    print('manifest/catalogue disagreements: %d' % len(bad))
    for cid, why in bad[:10]:
        print('  %s - %s' % (cid, why))
    print('drawn replacement plates still carrying an external licence: %d' % len(drawn))
    for cid, lic, by, f in drawn[:10]:
        print('  %s - %s by %s (%s)' % (cid, lic, by, f))
    return 1 if (bad or drawn) else 0


if __name__ == '__main__':
    sys.exit(main())
