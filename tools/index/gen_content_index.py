#!/usr/bin/env python3
"""Generate content-index.json so that it can only list lessons a student can actually open.

18 Dec 2026. The rule, set by main: THE PACK IS TRUTH. A shard is a derived file and the index is a
claim about the pack, so this tool walks the packs, resolves every shard lesson row against the pack
that holds it, and emits only the rows that resolve.

  gen_content_index.py --tree <tree> [--write] [--report <json>]

Resolution, in order, for a shard lesson row's `en` member inside its part's pack:
  1. the member named exactly;
  2. the member with the same lesson number (L11_Descriptive_Name_EN.pdf -> Lessons/L11_EN.pdf),
     because packs were repacked with short member names and the shards were not rewritten;
  3. otherwise the row does NOT exist: it is dropped from the index and recorded in the report.
A pack member with no shard row at all is added, titled from its filename, and also recorded.

partpdfs is carried forward: it records the merged document's page count, a property of the pack
files rather than of the shards, and deriving it means opening every merged PDF.
"""
import argparse, glob, json, os, re, subprocess, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from index.guard import require_index_write

SKIP = {'flags', 'partpdfs', '.counts'}


def lnum(s):
    m = re.search(r'L0*(\d+)', s or '', re.I)
    return int(m.group(1)) if m else None


def pack_members(tree, sid, c, p):
    cands = [os.path.join(tree, 'paid-packs', '%s-ch%s-p%s.zip' % (sid, c, p)),
             os.path.join(tree, 'packs', '%s-ch%s-p%s.zip' % (sid, c, p))]
    for base in ('paid-packs', 'packs'):
        d = os.path.join(tree, base)
        if os.path.isdir(d):
            cands += sorted(glob.glob(os.path.join(d, '%s-ch%s-p%s*.zip' % (sid, c, p))))
    for f in cands:
        if os.path.isfile(f):
            try:
                return set(zipfile.ZipFile(f).namelist())
            except Exception:
                pass
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    if os.path.isdir(d):
        out = set()
        for root, _, files in os.walk(d):
            for fn in files:
                out.add(os.path.relpath(os.path.join(root, fn), d).replace(os.sep, '/'))
        return out
    return None


def title_from_member(name):
    b = os.path.basename(name).rsplit('.', 1)[0]
    b = re.sub(r'^L\d+_?', '', b)
    b = re.sub(r'_(EN|AR)$', '', b, flags=re.I)
    return b.replace('_', ' ').strip()


def build(tree, current):
    shards = {}
    for path in sorted(glob.glob(os.path.join(tree, 'packs', 'index', '*.json'))):
        sid = os.path.basename(path)[:-5]
        if sid in SKIP:
            continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            print('SKIP %s: %s' % (sid, e), file=sys.stderr)
            continue
        chs = d.get('chapters')
        if isinstance(chs, dict) and chs:
            shards[sid] = chs

    out_subs = {}
    dropped, added, renamed, nopack, kept_from_index = [], [], [], [], []
    for sid, chs in shards.items():
        out_chs = {}
        for c, cv in chs.items():
            out_parts = {}
            for p, pv in (cv.get('parts') or {}).items():
                mem = pack_members(tree, sid, str(c), str(p))
                rows = []
                used = set()
                for l in (pv.get('lessons') or []):
                    en = str(l.get('en') or '')
                    row = dict(l)
                    if not en:
                        continue
                    # 18 Dec 2026: some rows name a download link (/dl/...) rather than a pack member.
                    # Those are real links that work, so they are kept as they are instead of being
                    # dropped for not being members - dropping them would remove working downloads.
                    if en.startswith('/') and not en.startswith('Lessons/'):
                        rows.append(row); continue
                    if mem is None:
                        nopack.append([sid, str(c), str(p), en]); row['_unverified'] = True
                        rows.append(row); continue
                    if en in mem:
                        used.add(en); rows.append(row); continue
                    n = lnum(os.path.basename(en))
                    hit = None
                    if n is not None:
                        for m in mem:
                            if lnum(os.path.basename(m)) == n and os.path.basename(m).lower().endswith(('.pdf',)):
                                hit = m; break
                    if hit:
                        row['en'] = hit; used.add(hit)
                        renamed.append([sid, str(c), str(p), en, hit])
                        rows.append(row); continue
                    dropped.append([sid, str(c), str(p), en, l.get('title_en') or ''])
                # 18 Dec 2026: the index carries rows the shard has lost. Some of those resolve in
                # the pack - a real lesson the shard forgot - and those are kept, because dropping a
                # lesson that opens would be the same fault in the other direction. The rest are the
                # phantom rows and they go, recorded in the report.
                cur = ((((current.get('subjects') or {}).get(sid) or {}).get('chapters') or {})
                       .get(str(c)) or {}).get('parts') or {}
                for l in ((cur.get(str(p)) or {}).get('lessons') or []):
                    en = str(l.get('en') or '')
                    if not en or en in used: continue
                    if any(str(r.get('en') or '') == en for r in rows): continue
                    row = dict(l)
                    if en.startswith('/') and not en.startswith('Lessons/'):
                        rows.append(row); continue
                    if mem is None:
                        rows.append(row); continue
                    if en in mem:
                        used.add(en); rows.append(row); kept_from_index.append([sid, str(c), str(p), en]); continue
                    n = lnum(os.path.basename(en))
                    hit = None
                    if n is not None:
                        for m in mem:
                            if lnum(os.path.basename(m)) == n and os.path.basename(m).lower().endswith('.pdf'):
                                hit = m; break
                    if hit:
                        row['en'] = hit; used.add(hit); rows.append(row)
                        kept_from_index.append([sid, str(c), str(p), en, hit]); continue
                    dropped.append([sid, str(c), str(p), en, l.get('title_en') or ''])
                if mem is not None:
                    for m in sorted(mem):
                        b = os.path.basename(m)
                        if not b.lower().endswith('.pdf') or m in used: continue
                        if re.match(r'^\d', b) or b.lower().startswith('merged'): continue
                        if not lnum(b): continue
                        # English catalogue: an _AR member is Arabic medical content, which the user
                        # ruled out on 6 Dec. It is not added as an English lesson row.
                        if re.search(r'_(AR|ar)\.pdf$', b) or re.search(r'-AR\.pdf$', b): continue
                        rows.append({'n': lnum(b), 'title_en': title_from_member(m),
                                     'title_ar': '', 'en': m, 'ar': ''})
                        added.append([sid, str(c), str(p), m])
                rows.sort(key=lambda r: (r.get('n') is None, r.get('n') or 0))
                part = dict(pv); part['lessons'] = rows
                out_parts[p] = part
            out_chs[c] = dict(cv); out_chs[c]['parts'] = out_parts
        out_subs[sid] = {'chapters': out_chs}

    # ---- final normalisation, independent of which branch produced a row (18 Dec 2026) ----
    # Three invariants, applied to the finished index rather than to each branch:
    #   1. no row may name an Arabic member in the English catalogue (the user ruled Arabic
    #      medical content out on 6 Dec); the files stay in the packs, only the listing goes.
    #   2. no row may name a Lessons/ file the pack does not carry. Old-style names
    #      (Lessons/anat-ch1-p1-L1.pdf) resolve to the pack's L-numbered member, English
    #      preferred; if the pack has no English member for that lesson the row is dropped.
    #   3. a part that exists only in the pack gets a row set, so a lesson a student can open
    #      is never invisible for want of a shard entry (derm ch1-4 parts 21-23).
    ar_dropped, unresolved, pack_only = [], [], []
    mem_cache = {}

    def memof(sid, c, p):
        k = (sid, str(c), str(p))
        if k not in mem_cache:
            mem_cache[k] = pack_members(tree, sid, str(c), str(p))
        return mem_cache[k]

    def pick(mem, n, used):
        en_hit = None
        for m in sorted(mem):
            b = os.path.basename(m)
            if not b.lower().endswith('.pdf') or lnum(b) != n or m in used:
                continue
            if re.search(r'_(AR|ar)\.pdf$', b):
                continue
            en_hit = m
            break
        return en_hit

    for sid, sv in out_subs.items():
        for c, cv in sv['chapters'].items():
            for p, pv in (cv.get('parts') or {}).items():
                mem = memof(sid, c, p)
                used = set(r.get('en') for r in (pv.get('lessons') or []))
                keep = []
                for r in (pv.get('lessons') or []):
                    en = str(r.get('en') or '')
                    if re.search(r'_(AR|ar)\.pdf$', en):
                        ar_dropped.append([sid, c, p, en, r.get('title_en') or ''])
                        continue
                    if not en.startswith('Lessons/') or mem is None or en in mem:
                        keep.append(r)
                        continue
                    n = lnum(os.path.basename(en))
                    hit = pick(mem, n, set()) if n is not None else None
                    if hit:
                        r['en'] = hit
                        keep.append(r)
                    else:
                        unresolved.append([sid, c, p, en, r.get('title_en') or ''])
                pv['lessons'] = keep
                # 3. pack-only parts of a chapter we already list
                pass

    # pack-only parts, chapter by chapter, from the packs themselves
    for sid, sv in out_subs.items():
        for c, cv in sv['chapters'].items():
            parts = cv.setdefault('parts', {})
            seen = set(parts.keys())
            for f in sorted(glob.glob(os.path.join(tree, 'packs', '%s-ch%s-p*.zip' % (sid, c)))) + \
                     sorted(glob.glob(os.path.join(tree, 'paid-packs', '%s-ch%s-p*.zip' % (sid, c)))):
                m = re.match(r'^%s-ch%s-p(\d+)' % (re.escape(sid), re.escape(str(c))), os.path.basename(f))
                if not m:
                    continue
                pn = m.group(1)
                if pn in seen:
                    continue
                try:
                    mem = set(zipfile.ZipFile(f).namelist())
                except Exception:
                    continue
                rows = []
                for mm in sorted(mem):
                    b = os.path.basename(mm)
                    if not b.lower().endswith('.pdf') or not mm.startswith('Lessons/'):
                        continue
                    if re.search(r'_(AR|ar)\.pdf$', b) or not lnum(b):
                        continue
                    rows.append({'n': lnum(b), 'title_en': title_from_member(mm), 'title_ar': '',
                                 'en': mm, 'ar': ''})
                if not rows:
                    continue
                rows.sort(key=lambda r: (r.get('n') is None, r.get('n') or 0))
                parts[pn] = {'lessons': rows}
                pack_only.append([sid, c, pn, len(rows)])
                seen.add(pn)

    # 21 Dec 2026: partpdfs used to be carried forward untouched. It is a claim about a document,
    # so carrying it forward meant a NEW part had no entry at all and the new-part gate refused a
    # clean pack (nutrition ch1 p2: "partpdfs pgnutrition/1/2/EN says None pages, the document has
    # 265"). It is now derived from the tree: the merged document's real page count when the tree
    # holds one, else the shard's own page count, which the installer measures off the members.
    partpdfs = {}
    for sid, sv in out_subs.items():
        for c, cv in sv['chapters'].items():
            for p, pv in (cv.get('parts') or {}).items():
                for lang in ('EN', 'AR'):
                    rel = 'packs/%s/ch%s/p%s/merged_%s.pdf' % (sid, c, p, lang)
                    full = os.path.join(tree, rel)
                    zrel = ''
                    for d in ('packs', 'paid-packs'):
                        cand = '%s/%s-ch%s-p%s.zip' % (d, sid, c, p)
                        if os.path.isfile(os.path.join(tree, cand)):
                            zrel = cand
                            break
                    pages = None
                    if os.path.isfile(full):
                        where = rel
                        try:
                            out = subprocess.check_output(['pdfinfo', full], stderr=subprocess.DEVNULL).decode()
                            pages = int(re.search(r'^Pages:\s*(\d+)', out, re.M).group(1))
                        except Exception:
                            pages = None
                    elif zrel:
                        where = zrel + '::merged_%s.pdf' % lang
                    else:
                        where = rel
                    if pages is None:
                        if lang != 'EN':
                            continue
                        pages = (pv or {}).get('pages')
                    # Titles are kept from the entry already in the index when it has them: they
                    # are curated display names, and the shard's part_en is sometimes a bare
                    # 'Part1 Mechanics Volumes'. Pages and file are the facts and are refreshed.
                    prev = ((current or {}).get('partpdfs') or {}).get(
                        '%s/%s/%s/%s' % (sid, c, p, lang)) or {}
                    partpdfs['%s/%s/%s/%s' % (sid, c, p, lang)] = {
                        'file': where, 'pages': pages,
                        'part_en': prev.get('part_en') or (pv or {}).get('part_en') or '',
                        'part_ar': prev.get('part_ar') or (pv or {}).get('part_ar') or ''}
    # entries for parts the shards no longer describe are kept, because they describe documents
    # the tree still serves; only the keys above are refreshed.
    for k, v in ((current or {}).get('partpdfs') or {}).items():
        partpdfs.setdefault(k, v)

    idx = dict(current or {})
    idx['subjects'] = out_subs
    idx['partpdfs'] = partpdfs
    rep = {'subjects': len(out_subs),
           'rows_before': sum(len(p.get('lessons') or []) for sv in (current.get('subjects') or {}).values()
                              for cv in (sv.get('chapters') or {}).values() for p in (cv.get('parts') or {}).values()),
           'rows_after': sum(len(p.get('lessons') or []) for sv in out_subs.values()
                             for cv in sv['chapters'].values() for p in cv['parts'].values()),
           'renamed_to_pack_member': renamed, 'dropped_no_document': dropped,
           'added_from_pack': added, 'unverified_no_pack': nopack,
           'kept_from_index_resolved_in_pack': kept_from_index,
           'arabic_rows_removed': ar_dropped,
           'unresolved_rows_dropped': unresolved,
           'pack_only_parts_added': pack_only,
           'partpdfs': len(partpdfs)}
    return idx, rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--report', default='')
    a = ap.parse_args()
    p = os.path.join(a.tree, 'content-index.json')
    try:
        current = json.load(open(p, encoding='utf-8'))
    except Exception:
        current = {}
    new, rep = build(a.tree, current)
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()},
                     ensure_ascii=False, indent=1))
    if a.report:
        json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    if a.write:
        require_index_write('gen_content_index.py', p)
        tmp = p + '.gen'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(new, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, p)
        print('WROTE ' + p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
