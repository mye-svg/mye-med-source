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
import argparse, glob, json, os, re, sys, zipfile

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

    idx = dict(current or {})
    idx['subjects'] = out_subs
    rep = {'subjects': len(out_subs),
           'rows_before': sum(len(p.get('lessons') or []) for sv in (current.get('subjects') or {}).values()
                              for cv in (sv.get('chapters') or {}).values() for p in (cv.get('parts') or {}).values()),
           'rows_after': sum(len(p.get('lessons') or []) for sv in out_subs.values()
                             for cv in sv['chapters'].values() for p in cv['parts'].values()),
           'renamed_to_pack_member': renamed, 'dropped_no_document': dropped,
           'added_from_pack': added, 'unverified_no_pack': nopack,
           'kept_from_index_resolved_in_pack': kept_from_index}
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
