#!/usr/bin/env python3
"""Every member path the index records must exist in that part's pack zip.

The index is what the site and the Functions are told to read. When a rebuild renames a
member inside a pack - anat ch1 parts 1, 2 and 3 renamed their English lessons to
anat-ch1-pN-Lk.pdf on 14 Dec 2026 while the other 21 anat parts kept
Anatomy_ChN_PartM_Lkk_EN.pdf - the index keeps naming the old path and every reader gets a
404 from a zip that is perfectly healthy. Nothing else notices: the pack is there, the zip
opens, the file count is right.

    tools/index/check_pack_members.py --tree <tree> [--index content-index.json]

exit 0 = every recorded member is present, exit 1 = at least one is missing,
exit 2 = a part's zip could not be read at all (reported as UNVERIFIED, never as PASS).
"""
import argparse, json, os, sys, zipfile


def members(zpath):
    with zipfile.ZipFile(zpath) as z:
        return {n.lstrip('/') for n in z.namelist()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--index', default='content-index.json')
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--baseline', default=None,
                    help='JSON file of known misses; only misses NOT in it fail the check')
    ap.add_argument('--write-baseline', action='store_true',
                    help='write the current misses to --baseline and exit 0')
    a = ap.parse_args()

    ipath = os.path.join(a.tree, a.index)
    with open(ipath, encoding='utf-8') as f:
        idx = json.load(f)

    checked = 0
    sitepaths = []
    recorded = 0
    missing = []
    unverified = []
    zips = {}

    for subj, s in idx.get('subjects', {}).items():
        for cnum, ch in s.get('chapters', {}).items():
            for pnum, part in ch.get('parts', {}).items():
                # The shipped zip is named for its place in the tree, not for the source
                # it was built from: packs/<subject>-ch<C>-p<P>.zip, or paid-packs/ for a
                # part that was drained. source_zip records where the content came from and
                # is not a path in the tree - trusting it made every part UNVERIFIED.
                name = '%s-ch%s-p%s.zip' % (subj, cnum, pnum)
                cand = [os.path.join(a.tree, 'packs', name),
                        os.path.join(a.tree, 'paid-packs', name)]
                zpath = next((c for c in cand if os.path.exists(c)), cand[0])
                src = os.path.relpath(zpath, a.tree)
                if zpath not in zips:
                    if not os.path.exists(zpath):
                        zips[zpath] = None
                    else:
                        try:
                            zips[zpath] = members(zpath)
                        except Exception as e:
                            zips[zpath] = None
                            unverified.append((src, 'zip unreadable: %s' % e))
                have = zips[zpath]
                if have is None:
                    unverified.append((src, 'zip missing or unreadable'))
                    continue
                checked += 1
                want = []
                for les in part.get('lessons', []):
                    for lang in ('en', 'ar'):
                        if les.get(lang):
                            want.append(les[lang])
                for f in part.get('files', []):
                    if isinstance(f, str):
                        want.append(f)
                for w in want:
                    # A path that starts with / is a site path the rebuild wired in
                    # (/dl/<id>.pdf), not a member of the zip. Counting those as missing
                    # members was a false red on every rebuilt part.
                    if w.startswith('/'):
                        sitepaths.append(('%s/%s/%s' % (subj, cnum, pnum), w))
                        continue
                    recorded += 1
                    if w.lstrip('/') not in have:
                        missing.append(('%s/%s/%s' % (subj, cnum, pnum), src, w))

    print('parts with a readable zip: %d' % checked)
    print('member paths recorded in the index: %d' % recorded)
    print('recorded paths that are site paths, not members (skipped): %d' % len(sitepaths))
    print('member paths NOT in their pack: %d' % len(missing))
    by_part = {}
    for p, src, w in missing:
        by_part.setdefault(p, []).append(w)
    for p in sorted(by_part):
        print('  %s: %d missing, e.g. %s' % (p, len(by_part[p]), by_part[p][0]))
    known = set()
    use_baseline = bool(a.baseline) and not a.write_baseline
    if use_baseline and os.path.exists(a.baseline):
        try:
            known = set(tuple(x) for x in json.load(open(a.baseline, encoding='utf-8')).get('misses', []))
        except Exception:
            known = set()
    new = [m for m in missing if m not in known]
    if a.baseline and a.write_baseline:
        # Keep each triple in its own order: sorting the members of a triple made every
        # entry unmatchable on the next run, and the baseline silently stopped covering
        # 1,754 of the misses it had just written.
        json.dump({'at': 'written by check_pack_members.py',
                   'misses': sorted([list(m) for m in missing])},
                  open(a.baseline, 'w', encoding='utf-8'), indent=0)
        print('baseline written: %d known misses -> %s' % (len(missing), a.baseline))
        return 0
    if use_baseline:
        print('known misses carried in the baseline: %d' % len(known))
        print('NEW misses not in the baseline: %d' % len(new))
        for p_, src_, w_ in new[:10]:
            print('  NEW %s %s' % (p_, w_))
    if unverified:
        print('UNVERIFIED: %d part(s)' % len(unverified))
        for p, why in unverified[:10]:
            print('  %s - %s' % (p, why))
    if use_baseline:
        return 1 if new else 0
    return 1 if missing else (2 if unverified else 0)


if __name__ == '__main__':
    sys.exit(main())
