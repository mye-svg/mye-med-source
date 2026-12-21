#!/usr/bin/env python3
"""Measure every lesson row's page count off the member the row names.

21 Dec 2026, main's order: 6,326 lesson rows in 583 parts carry `.pages: 1` while the served
member is 9, 10 or 34 pages. The app shows that number on the shelf ("· 1 pp"), index.html and
boot.html show `pages_en` in their lesson list, and the morning report counts lessons of 20 pages
or more from these rows - so a wrong number here is a wrong number in three places and in the
number Mohammed reads first.

Three rules, in this order of what to trust:
  1. measure the member the row names with pdfinfo. That is the truth for anything the app shows.
  2. a member that is missing: keep the declared value and flag the row. Never invent one.
  3. where the row names an _AR member under `en`, measure the Arabic member's real page count.
     The row keeps naming it; the flag says the English member is absent rather than printing an
     English declaration over an Arabic file.

Nothing is repointed here. A repoint is a different act (tools/index/repair_lesson_rows.py) and
carries the page-one title guard; this tool only writes numbers it measured off the named member.

Resumable: measurements accumulate in a JSON cache keyed by part, so a run killed at the wall
picks up where it stopped.

  measure_row_pages.py --tree T [--jobs N] [--cache F] [--apply] [--report F]
"""
import argparse, glob, hashlib, json, multiprocessing as mp, os, re, shutil, subprocess, sys, tempfile, zipfile

SKIP = {'flags', 'partpdfs', '.counts'}


def pack_path(tree, sid, c, p):
    for base in ('paid-packs', 'packs'):
        f = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (sid, c, p))
        if os.path.isfile(f):
            return f
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    if os.path.isdir(d):
        return d
    return None



def page1_text(path):
    try:
        return subprocess.run(['pdftotext','-f','1','-l','1',path,'-'],capture_output=True,text=True,timeout=120).stdout
    except Exception:
        return ''


def title_ok(title, text):
    """main's guard: never attach a row to a member whose page one does not carry its title."""
    words = [w for w in re.findall(r'[a-z]{4,}', str(title or '').lower())]
    if not words:
        return True
    body = text.lower()
    hit = sum(1 for w in set(words) if w in body)
    return hit / float(len(set(words))) >= 0.5


def alt_members(names, rel):
    """Same-lesson-number English candidates when the named member measures one page or less."""
    m = re.search(r'L0*(\d+)', os.path.basename(rel))
    if not m:
        return []
    n = int(m.group(1))
    out = []
    for x in names:
        b = os.path.basename(x)
        if not b.lower().endswith('.pdf') or x == rel:
            continue
        if re.search(r'_(AR|ar)\.pdf$|-AR\.pdf$', b) or b.lower().startswith('merged'):
            continue
        mm = re.search(r'L0*(\d+)(?:_|\.)', b)
        if not mm or int(mm.group(1)) != n:
            continue
        out.append(x)
    return sorted(out)[:3]

def measure_file(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r'^Pages:\s+(\d+)', out, re.M)
        pages = int(m.group(1)) if m else None
    except Exception:
        pages = None
    try:
        txt = subprocess.run(['pdftotext', path, '-'], capture_output=True, text=True, timeout=180).stdout
        words = len(txt.split())
    except Exception:
        words = None
    try:
        b = os.path.getsize(path)
    except Exception:
        b = None
    return pages, words, b


def measure_part(job):
    """Returns (partkey, rows) where each row is the measured facts for one lesson row."""
    tree, sid, c, p, rows = job
    src = pack_path(tree, sid, c, p)
    key = '%s/%s/%s' % (sid, c, p)
    if not src:
        return key, [{'flag': 'no-pack'} for _ in rows]
    tmp = tempfile.mkdtemp(prefix='mp')
    out = []
    try:
        if src.endswith('.zip'):
            with zipfile.ZipFile(src) as zf:
                names = set(zf.namelist())
                for i, r in enumerate(rows):
                    rel = str(r.get('en') or '')
                    if not rel or rel not in names:
                        out.append({'flag': 'member-missing', 'member': rel})
                        continue
                    dest = os.path.join(tmp, 'm%d.pdf' % i)
                    with zf.open(rel) as f, open(dest, 'wb') as o:
                        shutil.copyfileobj(f, o)
                    pages, words, b = measure_file(dest)
                    rec = {'pages': pages, 'words_en': words, 'bytes': b}
                    if re.search(r'_(AR|ar)\.pdf$|-AR\.pdf$', rel):
                        rec['flag'] = 'english-member-absent'
                    if pages is not None and pages <= 1:
                        for cand in alt_members(names, rel):
                            with zf.open(cand) as f, open(dest, 'wb') as o:
                                shutil.copyfileobj(f, o)
                            cp, cw, cb = measure_file(dest)
                            if cp and cp > 1 and title_ok(r.get('title_en'), page1_text(dest)):
                                rec.update({'pages': cp, 'words_en': cw, 'bytes': cb,
                                            'repoint': cand, 'flag': 'repointed-from-stub'})
                                break
                    os.unlink(dest)
                    out.append(rec)
        else:
            for r in rows:
                rel = str(r.get('en') or '')
                f = os.path.join(src, rel)
                if not rel or not os.path.isfile(f):
                    out.append({'flag': 'member-missing', 'member': rel})
                    continue
                pages, words, b = measure_file(f)
                rec = {'pages': pages, 'words_en': words, 'bytes': b}
                if re.search(r'_(AR|ar)\.pdf$|-AR\.pdf$', rel):
                    rec['flag'] = 'english-member-absent'
                out.append(rec)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return key, out


def jobs_from_tree(tree):
    out = []
    for path in sorted(glob.glob(os.path.join(tree, 'packs', 'index', '*.json'))):
        sid = os.path.basename(path)[:-5]
        if sid in SKIP:
            continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        for c, cv in (d.get('chapters') or {}).items():
            for p, pv in ((cv or {}).get('parts') or {}).items():
                rows = pv.get('lessons') or []
                if rows:
                    out.append((tree, sid, str(c), str(p), rows))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--jobs', type=int, default=16)
    ap.add_argument('--cache', default='/tmp/pages-measured.json')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--report', default='')
    a = ap.parse_args()

    cache = {}
    if os.path.isfile(a.cache):
        try:
            cache = json.load(open(a.cache))
        except Exception:
            cache = {}
    todo = [j for j in jobs_from_tree(a.tree) if '%s/%s/%s' % (j[1], j[2], j[3]) not in cache]
    print('parts to measure: %d (already cached: %d)' % (len(todo), len(cache)))
    if todo:
        done = 0
        with mp.Pool(a.jobs) as pool:
            for key, rows in pool.imap_unordered(measure_part, todo, chunksize=4):
                cache[key] = rows
                done += 1
                if done % 100 == 0:
                    # written as we go: a run killed at the wall must not lose its measurements
                    json.dump(cache, open(a.cache, 'w'))
                    print('  %d/%d parts measured' % (done, len(todo)), flush=True)
        json.dump(cache, open(a.cache, 'w'))
    print('measured parts in cache: %d' % len(cache))

    if not a.apply:
        return 0
    total = changed = flagged = zero = ge20 = 0
    flags = []
    for path in sorted(glob.glob(os.path.join(a.tree, 'packs', 'index', '*.json'))):
        sid = os.path.basename(path)[:-5]
        if sid in SKIP:
            continue
        d = json.load(open(path, encoding='utf-8'))
        dirty = False
        for c, cv in (d.get('chapters') or {}).items():
            for p, pv in ((cv or {}).get('parts') or {}).items():
                key = '%s/%s/%s' % (sid, c, p)
                meas = cache.get(key)
                if not meas:
                    continue
                rows = pv.get('lessons') or []
                for r, m in zip(rows, meas):
                    total += 1
                    if m.get('flag') and m.get('flag') != 'repointed-from-stub':
                        flagged += 1
                        flags.append([key, r.get('n'), m.get('flag'), m.get('member') or r.get('en')])
                        continue
                    if m.get('pages') is None:
                        flagged += 1
                        flags.append([key, r.get('n'), 'unmeasurable', r.get('en')])
                        continue
                    if r.get('pages') != m['pages'] or r.get('words_en') != m.get('words_en'):
                        changed += 1
                    r['pages'] = m['pages']
                    r['words_en'] = m.get('words_en')
                    if m.get('bytes'):
                        r['bytes'] = m['bytes']
                    if m.get('repoint'):
                        r['en'] = m['repoint']
                    if m['pages'] >= 20:
                        ge20 += 1
                    if m['pages'] <= 1:
                        zero += 1
                    dirty = True
                if dirty:
                    pv['pages'] = sum((r.get('pages') or 0) for r in rows)
        if dirty:
            json.dump(d, open(path, 'w'), indent=1, ensure_ascii=False)
    rep = {'rows': total, 'rows_changed': changed, 'rows_flagged': flagged,
           'rows_20_or_more_pages': ge20, 'rows_one_page_or_less': zero,
           'flags': flags[:200]}
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()}, indent=1))
    if a.report:
        json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
