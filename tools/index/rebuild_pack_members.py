#!/usr/bin/env python3
"""Rebuild a pack member from the gated /dl document it is supposed to carry.

18 Dec 2026. Provenance settled it: for anat ch1 p1 and p2 the /dl file is the accepted build
(data/accepted-builds.json, hash-checked at publish), and the pack member is an ungated
re-render that lost figures and runs small type. So the pack is rebuilt FROM the /dl file.

Rules this tool enforces, per lesson:
  - the /dl file is never written. It is the record.
  - every other member of the pack keeps its exact bytes; each is hashed before and after.
  - the new member must be byte-identical to the /dl file. A rebuild that differs is a failure,
    not a variant, and the original zip is left in place.
  - the original zip is copied to --backup before it is replaced, so the change is reversible.

  rebuild_pack_members.py --tree <tree> [--apply] [--backup <dir>] [--report <json>]

Also repairs the content-index rows for those lessons so each row's pages and bytes come from
the single document it names (the /dl file), which is what the row was mixing.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from index.guard import require_index_write


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pages(path):
    try:
        o = subprocess.run(['pdfinfo', path], capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
        m = re.search(r'^Pages:\s+(\d+)', o, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--backup', default='/tmp/pack-member-backup')
    ap.add_argument('--report', default='/tmp/rebuild_report.json')
    a = ap.parse_args()
    ipath = os.path.join(a.tree, 'content-index.json')
    idx = json.load(open(ipath, encoding='utf-8'))
    work = []
    for sid, sv in idx['subjects'].items():
        for c, cv in sv['chapters'].items():
            for p, pv in (cv.get('parts') or {}).items():
                for l in pv.get('lessons') or []:
                    en = l.get('en') or ''
                    if not en.startswith('/dl/'):
                        continue
                    zf = os.path.join(a.tree, 'packs', '%s-ch%s-p%s.zip' % (sid, c, p))
                    if not os.path.isfile(zf):
                        continue
                    dl = os.path.join(a.tree, en.lstrip('/'))
                    work.append({'sid': sid, 'c': c, 'p': p, 'row': en, 'zip': zf, 'dl': dl,
                                 'row_ref': l, 'lesson_no': l.get('n')})
    print('lessons to rebuild: %d' % len(work))
    by_zip = {}
    for w in work:
        by_zip.setdefault(w['zip'], []).append(w)
    results, failures = [], []
    for zf, items in by_zip.items():
        with zipfile.ZipFile(zf) as z:
            order = z.namelist()
            data = {n: z.read(n) for n in order}
            infos = {n: z.getinfo(n) for n in order}
        before = {n: sha(b) for n, b in data.items()}
        replaced = []
        for it in items:
            n = it['lesson_no']
            cands = [m for m in order if m.startswith('Lessons/') and m.lower().endswith('.pdf')
                     and re.search(r'L0*%d(?![0-9])' % n, os.path.basename(m), re.I)
                     and not re.search(r'_(AR|ar)\.pdf$', os.path.basename(m))]
            if len(cands) != 1:
                failures.append({'zip': zf, 'row': it['row'], 'why': 'member candidates %d: %s' % (len(cands), cands)})
                continue
            member = cands[0]
            with open(it['dl'], 'rb') as f:
                blob = f.read()
            if sha(blob) != sha(data[member]):
                data[member] = blob
                replaced.append({'member': member, 'old_bytes': len(infos[member].__str__()) and None})
                replaced[-1]['old_sha'] = before[member]
                replaced[-1]['new_sha'] = sha(blob)
                replaced[-1]['bytes'] = len(blob)
                it['member'] = member
            else:
                it['member'] = member
        if not replaced:
            continue
        if not a.apply:
            results.append({'zip': os.path.basename(zf), 'would_replace': replaced})
            continue
        os.makedirs(a.backup, exist_ok=True)
        shutil.copy2(zf, os.path.join(a.backup, os.path.basename(zf)))
        tmp = zf + '.rebuild'
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as out:
            for n in order:
                zi = zipfile.ZipInfo(n, date_time=infos[n].date_time)
                zi.compress_type = infos[n].compress_type
                zi.external_attr = infos[n].external_attr
                out.writestr(zi, data[n])
        # verify: the replaced member must equal its /dl file, every other member must be untouched
        with zipfile.ZipFile(tmp) as z2:
            after = {n: sha(z2.read(n)) for n in z2.namelist()}
        bad = []
        for n in order:
            if n in {r['member'] for r in replaced}:
                continue
            if after.get(n) != before[n]:
                bad.append(n)
        for it in items:
            if 'member' in it:
                with open(it['dl'], 'rb') as f:
                    if after.get(it['member']) != sha(f.read()):
                        bad.append(it['member'])
        if bad:
            failures.append({'zip': zf, 'why': 'verification failed', 'members': bad[:5]})
            os.unlink(tmp)
            continue
        os.replace(tmp, zf)
        results.append({'zip': os.path.basename(zf), 'replaced': replaced})
    # metadata rows: pages and bytes from the /dl file, the one document the row names
    fixed = []
    if a.apply:
        for it in work:
            l = it['row_ref']
            dl = it['dl']
            nb = os.path.getsize(dl)
            np_ = pages(dl)
            if l.get('bytes') != nb or l.get('pages') != np_:
                fixed.append({'row': it['row'], 'pages': [l.get('pages'), np_], 'bytes': [l.get('bytes'), nb]})
                l['bytes'] = nb
                l['pages'] = np_
        if fixed:
            require_index_write('rebuild_pack_members.py', ipath)
            tmp = ipath + '.rebuild'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, ipath)
    rep = {'applied': a.apply, 'lessons': len(work), 'zips_changed': len(results),
           'results': results, 'failures': failures, 'metadata_rows_fixed': len(fixed),
           'metadata_fixed': fixed}
    json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({'lessons': len(work), 'zips_changed': len(results),
                      'failures': len(failures), 'metadata_rows_fixed': len(fixed)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
