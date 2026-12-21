#!/usr/bin/env python3
"""Generate the SPARTM array in data/spdfn.js from the packs/index shards.

21 Dec 2026. SPARTM is the part catalogue the app reads to draw a chapter's part list, to title
the reader header, and to decide whether a chapter has any part at all. It was hand-maintained,
and the consequence showed up as a gate failure rather than as a missing page: nutrition ch1 p2
was a clean pack, and it could not ship because no row existed for pgnutrition/1/2/en. A pack that
is installed and correct but has no row is invisible in the app, so the row is not cosmetic.

Rule: THE PACK IS TRUTH, the same rule gen_content_index.py follows. Rows are derived from the
shards and the packs, not from what the array happened to contain.

Row shape, as the app reads it: [subject, chapter, part, title_ar, title_en, lang, legacy]
  - lang: 'en' when the part carries an English document, 'ar' when it carries an Arabic one.
  - legacy (index 6) is not read anywhere in js/app.js; it is preserved from the existing row so
    that regenerating does not churn 2,751 rows for a field nothing displays. A NEW row carries
    the part's page count, which is the only real measure available at generation time.

Ordering: existing rows keep their order; rows for parts the array is missing are appended,
sorted by (subject, chapter, part, ar-before-en) so a regenerated file is stable.

  gen_spdfn.py --tree <tree> [--write] [--report <json>]

--write requires MYE_INDEX_WRITE=1, the same guard content-index.json uses: one place decides who
may rewrite the generated catalogue at publish time.
"""
import argparse, glob, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from index.guard import require_index_write

SKIP = {'flags', 'partpdfs', '.counts'}
SPARTM = re.compile(r"(SPARTM\s*=\s*)(\[\[.*?\]\])(\s*;)", re.S)


def shards(tree):
    out = {}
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
            out[sid] = chs
    return out


def members(tree, sid, c, p):
    for base in ('paid-packs', 'packs'):
        f = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (sid, c, p))
        if os.path.isfile(f):
            try:
                return zipfile.ZipFile(f).namelist()
            except Exception:
                pass
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    if os.path.isdir(d):
        out = []
        for root, _, files in os.walk(d):
            for fn in files:
                out.append(os.path.relpath(os.path.join(root, fn), d).replace(os.sep, '/'))
        return out
    return []


def langs_for(tree, sid, c, p, part, mem):
    langs = set()
    for l in (part.get('lessons') or []):
        if str(l.get('en') or '').strip():
            langs.add('en')
        if str(l.get('ar') or '').strip():
            langs.add('ar')
    for m in mem:
        b = os.path.basename(m).lower()
        if b.startswith('merged_en') or b == 'merged_en.pdf':
            langs.add('en')
        if b.startswith('merged_ar') or b == 'merged_ar.pdf':
            langs.add('ar')
    return [x for x in ('ar', 'en') if x in langs]


def build(tree, existing):
    have = set()
    for r in existing:
        try:
            have.add((r[0], int(r[1]), int(r[2]), r[5]))
        except Exception:
            pass
    keep = [list(r) for r in existing]
    new_rows = []
    for sid, chs in sorted(shards(tree).items()):
        for c, cv in (chs or {}).items():
            for p, pv in ((cv or {}).get('parts') or {}).items():
                mem = members(tree, sid, str(c), str(p))
                for lang in langs_for(tree, sid, str(c), str(p), pv, mem):
                    key = (sid, int(c), int(p), lang)
                    if key in have:
                        continue
                    have.add(key)
                    pages = pv.get('pages') or 0
                    new_rows.append([sid, int(c), int(p),
                                     pv.get('part_ar') or '', pv.get('part_en') or '',
                                     lang, pages])
    new_rows.sort(key=lambda r: (r[0], r[1], r[2], 0 if r[5] == 'ar' else 1))
    return keep + new_rows, new_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--report', default='')
    a = ap.parse_args()
    p = os.path.join(a.tree, 'data', 'spdfn.js')
    s = open(p, encoding='utf-8').read()
    m = SPARTM.search(s)
    if not m:
        sys.stderr.write('REFUSED: no SPARTM array found in %s\n' % p)
        return 3
    existing = json.loads(m.group(2))
    rows, added = build(a.tree, existing)
    rep = {'rows_before': len(existing), 'rows_after': len(rows),
           'added': [r for r in added]}
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()},
                     ensure_ascii=False, indent=1))
    if a.report:
        json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    if a.write:
        require_index_write('gen_spdfn.py', p)
        body = json.dumps(rows, ensure_ascii=False, separators=(',', ':'))
        out = s[:m.start(2)] + body + s[m.end(2):]
        tmp = p + '.gen'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(out)
        os.replace(tmp, p)
        print('WROTE ' + p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
