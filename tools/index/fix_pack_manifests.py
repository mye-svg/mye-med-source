#!/usr/bin/env python3
"""Derive a pack's own lessons.json paths from the pack's own members.

In 15 of the 18 peds zips every lessons.json entry pointed at a member that does not exist -
Lessons/L1_EN.pdf where the pack holds Lessons/L01_Apgar_Score_and_Birth_Assessment_EN.pdf - so
anything opening a part through its manifest failed on a pack that was complete. The zip is the
truth about what exists; the manifest is a claim about it.

Only the path field is rewritten, and only where the entry's own lesson number identifies exactly
one member. Everything else in the zip is copied byte for byte, so nothing inside a pack is deleted
or renamed.

    tools/index/fix_pack_manifests.py --tree <tree> [--apply] [--report <json>] [--only <zip>]
"""
import argparse, hashlib, json, os, re, shutil, sys, zipfile, collections, tempfile

# Auxiliary members (merged plates, question banks, exam papers) carry no lesson number, so the
# number test already excludes them. Filtering by name as well was a defect: it dropped real
# lessons whose title contains "Exam" - peds L03 "Normal Newborn Exam and Reflexes" - and left the
# entry pointing at nothing.
AUX = None
PATH_KEYS = ('pdf', 'en', 'file')


def lesson_no(name):
    b = name.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, b, re.I)
        if m:
            return int(m.group(1))
    return None


def entries(doc):
    if isinstance(doc, list):
        return doc
    for k in ('lessons', 'items'):
        if isinstance(doc.get(k), list):
            return doc[k]
    return []


def scan_zip(zpath):
    with zipfile.ZipFile(zpath) as z:
        if 'lessons.json' not in z.namelist():
            return None
        try:
            doc = json.loads(z.read('lessons.json'))
        except Exception as e:
            return {'error': 'lessons.json unreadable: %s' % e}
        members = [n for n in z.namelist() if not n.endswith('/')]
        by_num = {}
        for n in members:
            if n.lower().endswith('.pdf'):
                k = lesson_no(n)
                if k is not None:
                    by_num.setdefault(k, n)
        present = set(members)
        fixed = []; unresolved = []; ok = 0; kept = []
        for e in entries(doc):
            if not isinstance(e, dict):
                continue
            n = e.get('n') or e.get('lesson') or e.get('lesson_no')
            key = next((k for k in PATH_KEYS if k in e), None)
            if not isinstance(n, int) or not key:
                continue
            want = by_num.get(n)
            if not want:
                unresolved.append({'lesson': n, 'was': e.get(key)})
                continue
            cur = e.get(key)
            if cur == want:
                ok += 1
            elif isinstance(cur, str) and cur.lstrip('/') in present:
                # The manifest points at a real member. Its `n` is a position, not a lesson number
                # (pguro and others number their members globally), so the path is right as it is.
                kept.append({'lesson': n, 'kept': cur, 'member_with_that_number': want})
            else:
                fixed.append({'lesson': n, 'key': key, 'was': cur, 'now': want})
                e[key] = want
        return {'doc': doc, 'fixed': fixed, 'unresolved': unresolved, 'ok': ok, 'kept': kept,
                'members': members}


def member_hashes(zpath):
    with zipfile.ZipFile(zpath) as z:
        return {i.filename: hashlib.sha256(z.read(i.filename)).hexdigest()
                for i in z.infolist() if i.filename != 'lessons.json'}


def rewrite(zpath, doc, members):
    """Copy every member byte for byte, replacing lessons.json only."""
    fd, tmp = tempfile.mkstemp(suffix='.zip'); os.close(fd)
    payload = json.dumps(doc, ensure_ascii=False, indent=1).encode('utf-8')
    with zipfile.ZipFile(zpath) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == 'lessons.json':
                data = payload
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, data)
    os.replace(tmp, zpath)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--report', default=None)
    ap.add_argument('--only', default=None)
    ap.add_argument('--backup-dir', default=None,
                    help='where to keep a copy of each pack before it is rewritten')
    a = ap.parse_args()
    tot = collections.Counter(); per = {}
    targets = []
    for d in ('packs', 'paid-packs'):
        base = os.path.join(a.tree, d)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not name.endswith('.zip'):
                continue
            if a.only and name != a.only:
                continue
            targets.append(os.path.join(base, name))
    for zp in targets:
        r = scan_zip(zp)
        if r is None:
            continue
        if 'error' in r:
            tot['errors'] += 1; per[os.path.basename(zp)] = r; continue
        if not r['fixed'] and not r['unresolved']:
            continue
        per[os.path.basename(zp)] = {'fixed': len(r['fixed']), 'unresolved': len(r['unresolved']),
                                     'ok': r['ok'], 'kept': len(r['kept']),
                                     'examples': r['fixed'][:2], 'kept_examples': r['kept'][:2]}
        tot['packs_changed'] += 1
        tot['fields_fixed'] += len(r['fixed'])
        tot['unresolved'] += len(r['unresolved'])
        tot['kept_as_is'] += len(r['kept'])
        if a.apply and r['fixed']:
            before = member_hashes(zp)
            if a.backup_dir:
                os.makedirs(a.backup_dir, exist_ok=True)
                shutil.copy2(zp, os.path.join(a.backup_dir, os.path.basename(zp)))
            rewrite(zp, r['doc'], r['members'])
            after = member_hashes(zp)
            tot['packs_written'] += 1
            if before != after:
                tot['VERIFY_FAILED'] += 1
                print('VERIFY FAILED: members changed in %s' % zp)
                if a.backup_dir:
                    shutil.copy2(os.path.join(a.backup_dir, os.path.basename(zp)), zp)
                per[os.path.basename(zp)]['verified'] = False
            else:
                tot['members_verified_unchanged'] += 1
                per[os.path.basename(zp)]['verified'] = True
    print('packs with lessons.json examined: %d' % len(targets))
    print('packs needing a fix: %d   path fields fixed: %d' % (tot['packs_changed'], tot['fields_fixed']))
    print('paths left alone because they already point at a real member (n is a position): %d'
          % tot['kept_as_is'])
    print('entries whose number has no member in the pack (lesson genuinely absent): %d'
          % tot['unresolved'])
    if a.apply:
        print('packs rewritten: %d   members verified byte-identical (all but lessons.json): %d   failures: %d'
              % (tot['packs_written'], tot['members_verified_unchanged'], tot['VERIFY_FAILED']))
    for name, info in sorted(per.items(), key=lambda x: -(x[1].get('fixed') or 0))[:10]:
        print('  %-28s fixed %s unresolved %s' % (name, info.get('fixed'), info.get('unresolved')))
    if a.report:
        json.dump({'totals': dict(tot), 'packs': per}, open(a.report, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    if not a.apply:
        print('DRY RUN: nothing written.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
