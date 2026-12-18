#!/usr/bin/env python3
"""Read-only census: for every content-index row that points at a /dl/ file, compare the
document the app's reader opens with the copy inside the part's pack.

18 Dec 2026. Two documents for the same lesson means the student and the catalogue disagree
about what the lesson is. This tool changes nothing: it reports lesson id, /dl pages and bytes,
pack member pages and bytes, and whether they match.

  dl_pack_census.py --tree <tree> [--out <json>] [--csv <csv>]

Page counts come from pdfinfo on the file itself (the /dl copy) and on the member extracted
from the pack. Byte counts are exact: os.stat for the /dl file, zipinfo.file_size for the member.
"""
import argparse, csv, glob, json, os, re, subprocess, sys, tempfile, zipfile


def lnum(s):
    m = re.search(r'L0*(\d+)', s or '', re.I)
    return int(m.group(1)) if m else None


def pages(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
        m = re.search(r'^Pages:\s+(\d+)', out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def pack_for(tree, sid, c, p):
    """The part's pack: a zip if one exists, otherwise the unzipped directory form that some
    subjects ship as (packs/<sid>/ch<N>/p<M>/). Both are a pack; only the storage differs."""
    for f in [os.path.join(tree, 'paid-packs', '%s-ch%s-p%s.zip' % (sid, c, p)),
              os.path.join(tree, 'packs', '%s-ch%s-p%s.zip' % (sid, c, p))]:
        if os.path.isfile(f):
            return f
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    return d if os.path.isdir(d) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--out', default='/tmp/dl_pack_census.json')
    ap.add_argument('--csv', default='')
    a = ap.parse_args()
    idx = json.load(open(os.path.join(a.tree, 'content-index.json'), encoding='utf-8'))
    rows, mism, nopack, meta_bug = [], [], [], []
    zips = {}
    for sid, sv in idx['subjects'].items():
        for c, cv in sv['chapters'].items():
            for p, pv in (cv.get('parts') or {}).items():
                lessons = pv.get('lessons') or []
                for l in lessons:
                    en = l.get('en') or ''
                    if not en.startswith('/dl/'):
                        continue
                    dlp = os.path.join(a.tree, en.lstrip('/'))
                    dl_b = os.path.getsize(dlp) if os.path.isfile(dlp) else None
                    dl_p = pages(dlp) if dl_b else None
                    zf = pack_for(a.tree, sid, str(c), str(p))
                    pb = pp = None
                    member = None
                    if zf and os.path.isdir(zf):
                        n = lnum(os.path.basename(en))
                        cands = []
                        if n is None:
                            pass  # a /dl name with no lesson number (chest-ch5-p2-01.pdf) has no
                                  # member to compare against: it must not fall through to merged_EN
                        for root, _, files in (os.walk(zf) if n is not None else []):
                            for fn in files:
                                full = os.path.join(root, fn)
                                if fn.lower().endswith('.pdf') and lnum(fn) == n \
                                        and not re.search(r'_(AR|ar)\.pdf$', fn):
                                    cands.append(full)
                        if cands:
                            full = sorted(cands)[0]
                            member = os.path.relpath(full, zf).replace(os.sep, '/')
                            pb = os.path.getsize(full)
                            pp = pages(full)
                    elif zf:
                        key = (zf,)
                        if key not in zips:
                            zips[key] = zipfile.ZipFile(zf)
                        z = zips[key]
                        n = lnum(os.path.basename(en))
                        cands = [] if n is None else [m for m in z.namelist()
                                 if m.startswith('Lessons/') and m.lower().endswith('.pdf')
                                 and lnum(os.path.basename(m)) == n
                                 and not re.search(r'_(AR|ar)\.pdf$', os.path.basename(m))]
                        if cands:
                            member = sorted(cands)[0]
                            info = z.getinfo(member)
                            pb = info.file_size
                            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as t:
                                t.write(z.read(member)); tmp = t.name
                            pp = pages(tmp)
                            os.unlink(tmp)
                    else:
                        nopack.append([sid, c, p, en])
                    # A part whose pack carries no per-lesson file (a merged-only pack) has nothing
                    # to diverge from: the /dl file is the only lesson document. That is its own
                    # class, not a mismatch, so it does not inflate the divergent count.
                    no_member = (member is None and zf is not None)
                    match = (dl_b is not None and pb is not None and dl_b == pb and dl_p == pp)
                    rows.append({'subject': sid, 'chapter': c, 'part': p, 'lesson_no': l.get('n'),
                                 'row': en, 'dl_pages': dl_p, 'dl_bytes': dl_b,
                                 'pack_member': member, 'pack_pages': pp, 'pack_bytes': pb,
                                 'pack_has_lesson_member': member is not None,
                                 'match': match})
                    if not match and not no_member:
                        mism.append(rows[-1])
                    # the row's own metadata against the two documents it sits between
                    rp, rb = l.get('pages'), l.get('bytes')
                    if rp is not None and rb is not None and (dl_p is not None or pp is not None):
                        if (rp == dl_p and rb == pb and dl_b != pb) or (rb == pb and rp != pp and dl_p == rp):
                            meta_bug.append({'subject': sid, 'chapter': c, 'part': p, 'lesson_no': l.get('n'),
                                             'row': en, 'row_pages': rp, 'row_bytes': rb,
                                             'dl_pages': dl_p, 'dl_bytes': dl_b,
                                             'pack_pages': pp, 'pack_bytes': pb})
    by_subj = {}
    for m in mism:
        by_subj[m['subject']] = by_subj.get(m['subject'], 0) + 1
    rep = {'rows': len(rows), 'mismatches': len(mism), 'mismatches_by_subject': by_subj,
           'rows_with_no_pack': len(nopack), 'metadata_mixed_rows': len(meta_bug),
           'detail': rows, 'mismatch_detail': mism, 'metadata_mixed_detail': meta_bug}
    json.dump(rep, open(a.out, 'w'), ensure_ascii=False, indent=1)
    if a.csv:
        with open(a.csv, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
    print(json.dumps({k: v for k, v in rep.items() if not k.endswith('detail')}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
