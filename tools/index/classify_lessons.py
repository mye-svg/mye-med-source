#!/usr/bin/env python3
"""Classify every catalogue lesson row against the pack that should hold it.

The two numberings are different spaces and comparing them was the fault this replaces. A row's
`n` is its POSITION in the part. A pack's member number is the CHAPTER's numbering: pgchest/5/3
holds L13..L18 for positions 1..6. So "does the pack carry a member with that lesson number" said
no for every part whose members start above 1, and reported whole parts as missing while their
lessons sat in the pack at 40+ pages.

The match is made inside one space at a time, strongest first:
  1. the row's path resolves to a member of the pack;
  2. the row's title matches a member's title (from the pack's lessons.json, else the member name);
  3. the row's position matches a member's position, with the titles compatible.
A row is missing only when none of the three holds and no held row carries its title.

    tools/index/classify_lessons.py --tree <tree> [--json <out>] [--csv-dir <dir>]
"""
import argparse, collections, csv, json, os, re, sys, zipfile

def lesson_no(name):
    b = name.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, b, re.I)
        if m:
            return int(m.group(1))
    return None

def norm(t):
    t = (t or '').lower()
    t = re.sub(r'[^a-z0-9\u0600-\u06ff ]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()

JUNK = re.compile(r'(mye[ _\-]?med|mye_n|\bpage\s*\d+\b|^\W*$|^\s*\d+\s*$)', re.I)

def junk_title(t):
    """A running header or footer captured as a lesson title: the product name, "Page N", a separator
    or a bare number. pgchest/2/3 lesson 5 appears twice, the second time titled "MYE MED - Page 1".
    Such a row fails every title match it is put through and is not content."""
    if not t:
        return False
    t = t.strip()
    if JUNK.search(t):
        return True
    if len(re.sub(r'[^a-z0-9\u0600-\u06ff]+', '', t.lower())) <= 3:
        return True
    return False

def compatible(a, b):
    if not a or not b:
        return True
    if a == b:
        return True
    return a.startswith(b) or b.startswith(a)

def title_from_member(path):
    b = path.split('/')[-1]
    b = re.sub(r'\.pdf$', '', b, flags=re.I)
    b = re.sub(r'^L\d{1,3}[_\-]?', '', b, flags=re.I)
    b = re.sub(r'_(EN|AR)$', '', b, flags=re.I)
    return norm(b.replace('_', ' '))

def pack_for(tree, subj, c, p):
    for cand in ('packs/%s-ch%s-p%s.zip' % (subj, c, p),
                 'paid-packs/%s-ch%s-p%s.zip' % (subj, c, p),
                 'paid-packs/%s/%s-ch%s-p%s.zip' % (subj, subj, c, p)):
        full = os.path.join(tree, cand)
        if os.path.exists(full):
            return full
    return None

def members_of(zpath):
    """Ordered lesson members, plus the set of member names and the manifest entries."""
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if not n.endswith('/')]
        present = set(names)
        man = []
        if 'lessons.json' in present:
            try:
                doc = json.loads(z.read('lessons.json'))
            except Exception:
                doc = None
            lst = None
            if isinstance(doc, list):
                lst = doc
            elif isinstance(doc, dict) and isinstance(doc.get('lessons'), list):
                lst = doc['lessons']
            if lst:
                for i, e in enumerate(lst, 1):
                    if not isinstance(e, dict):
                        continue
                    path = next((e[k] for k in ('pdf', 'en', 'file') if isinstance(e.get(k), str)), None)
                    man.append((i, path, norm(e.get('title_en') or e.get('title') or '')))
    # A part ships several files per lesson (EN, AR, a v2, a -L<n> alias), so the member list has to
    # collapse to one member per lesson number before positions mean anything: 72 members in
    # anat/1/3 are 18 lessons in four variants each.
    def pref(n):
        b = n.split('/')[-1]
        if re.search(r'_EN\.pdf$', b, re.I):
            return 0
        if re.search(r'-L\d{1,3}\.pdf$', b, re.I):
            return 1
        if re.search(r'_EN', b, re.I):
            return 2
        if re.search(r'_AR(_v\d+)?\.pdf$', b, re.I):
            return 3
        return 4
    best = {}
    for n in names:
        if not n.lower().endswith('.pdf'):
            continue
        k = lesson_no(n)
        if k is None:
            continue
        cur = best.get(k)
        if cur is None or (pref(n), len(n)) < (pref(cur), len(cur)):
            best[k] = n
    numbered = sorted(best.items())
    out = []
    for pos, (k, n) in enumerate(numbered, 1):
        t = next((mt for (mp, mpath, mt) in man if mpath == n and mt), None)
        # A title taken from the manifest is evidence; a title guessed from a file name is not, so it
        # is kept for exact matching but does not get to veto a position match. Packs that name their
        # members chest-ch3-p1-L1.pdf would otherwise have every row rejected.
        out.append({'pos': pos, 'member_no': k, 'path': n, 'title': t or title_from_member(n),
                    'title_known': bool(t)})
    known = {m['path'] for m in out}
    for (i, path, mt) in man:
        if path and path in present and path not in known:
            out.append({'pos': None, 'member_no': lesson_no(path), 'path': path, 'title': mt,
                        'manifest_only': True})
    return out, present, man

def classify(tree):
    idx = json.load(open(os.path.join(tree, 'content-index.json'), encoding='utf-8'))
    rows_out = []; counts = collections.Counter(); parts_out = {}; mismatch = []; gaps = []
    for subj, s in idx['subjects'].items():
        for c, ch in s.get('chapters', {}).items():
            for p, part in ch.get('parts', {}).items():
                key = '%s/%s/%s' % (subj, c, p)
                zp = pack_for(tree, subj, c, p)
                rows = sorted([r for r in part.get('lessons', []) if isinstance(r.get('n'), int)],
                              key=lambda r: r['n'])
                if not zp:
                    for r in rows:
                        counts['no pack for the part'] += 1
                        rows_out.append({'part': key, 'lesson': r['n'], 'class': 'no pack for the part',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or ''})
                    parts_out[key] = {'rows': len(rows), 'pack': None}
                    continue
                mem, present, man = members_of(zp)
                by_title = {}
                for m in mem:
                    by_title.setdefault(m['title'], []).append(m)
                by_pos = {m['pos']: m for m in mem if m['pos']}
                parts_out[key] = {'rows': len(rows), 'members': len(mem),
                                  'pack': os.path.basename(zp), 'manifest': len(man)}
                held_titles = set(); pending = []
                for r in rows:
                    n = r['n']; path_ok = None
                    for f in ('en', 'ar'):
                        w = r.get(f)
                        if not w:
                            continue
                        w = str(w)
                        if w.startswith('/'):
                            if os.path.exists(os.path.join(tree, w.lstrip('/'))):
                                path_ok = ('dl', w)
                        elif w.lstrip('/') in present:
                            path_ok = ('member', w.lstrip('/'))
                    if path_ok:
                        counts['held, path resolves'] += 1
                        held_titles.add(norm(r.get('title_en')))
                        rows_out.append({'part': key, 'lesson': n, 'class': 'held, path resolves',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or ''})
                        continue
                    t = norm(r.get('title_en'))
                    if junk_title(r.get('title_en') or ''):
                        counts['junk title, a header or footer captured'] += 1
                        rows_out.append({'part': key, 'lesson': n, 'class': 'junk title, a header or footer captured',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or ''})
                        continue
                    hit = by_title.get(t)
                    if hit:
                        counts['held, title matches a member'] += 1
                        held_titles.add(t)
                        rows_out.append({'part': key, 'lesson': n, 'class': 'held, title matches a member',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or '',
                                         'member': hit[0]['path']})
                        continue
                    m = by_pos.get(n)
                    if m and (not m['title_known'] or compatible(t, m['title'])):
                        counts['held, position matches a member'] += 1
                        held_titles.add(t)
                        rows_out.append({'part': key, 'lesson': n, 'class': 'held, position matches a member',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or '',
                                         'member': m['path']})
                        continue
                    pending.append((r, t))
                # A catalogue row with no path whose title is a truncation of a held row's title is the
                # same lesson listed twice - pgchest/5/3 rows 7 and 8 are rows 1 and 2 with the titles
                # cut short. It is a duplicate, not a lesson to write. The 15-character floor keeps
                # "Shock" from swallowing "Shock: types and management".
                def dup_of(t):
                    if not t or len(t) < 15:
                        return None
                    for h in held_titles:
                        if h and (t == h or (len(min(t, h, key=len)) >= 15 and (t.startswith(h) or h.startswith(t)))):
                            return h
                    return None
                # A row whose title is the same lesson reworded is still the same lesson: pgchest/3/1
                # lists "Recognising Interstitial Lung Disease" against a held "Recognising interstitial
                # disease". Token overlap catches those without pretending to be certain, so they are
                # marked for a check rather than written.
                STOP = {'and', 'the', 'of', 'in', 'a', 'to', 'for', 'with', 'on'}
                def tokens(t):
                    return {w for w in t.split() if w not in STOP and len(w) > 2}
                def digits(t):
                    return {w for w in t.split() if any(ch.isdigit() for ch in w)}
                held_tok = [(h, tokens(h), digits(h)) for h in held_titles if h]
                # Two guards on the reworded test, both learned from cases it got wrong:
                # - a title that differs by a token carrying a number is a different lesson:
                #   "Antibiotics acting on the 50S subunit" is not "antibiotics acting on the 30S subunit";
                # - a part that ships one merged lesson for many rows cannot have a duplicate row - every
                #   unheld row there is a lesson the pack does not hold, and the parent's rule says so.
                many = len(mem) >= 2
                def near_dup(t):
                    tt = tokens(t)
                    if not many or len(tt) < 2:
                        return None
                    td = digits(t)
                    for h, ht, hd in held_tok:
                        if not ht or td != hd:
                            continue
                        inter = tt & ht
                        if len(inter) >= 2 and len(inter) / len(tt | ht) >= 0.6:
                            return h
                    return None
                for r, t in pending:
                    d = dup_of(t)
                    if not d:
                        nd = near_dup(t)
                        if nd:
                            counts['possible duplicate of a held row, title reworded'] += 1
                            rows_out.append({'part': key, 'lesson': r['n'],
                                             'class': 'possible duplicate of a held row, title reworded',
                                             'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or '',
                                             'member': 'closest held title: ' + nd})
                            continue
                    if d:
                        counts['duplicate of a held row by title'] += 1
                        rows_out.append({'part': key, 'lesson': r['n'],
                                         'class': 'duplicate of a held row by title',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or '',
                                         'member': 'same title as: ' + d})
                    else:
                        counts['genuinely missing'] += 1
                        rows_out.append({'part': key, 'lesson': r['n'], 'class': 'genuinely missing',
                                         'title': r.get('title_en') or '', 'title_ar': r.get('title_ar') or ''})
                nums = sorted({m['member_no'] for m in mem if m['member_no']})
                if len(nums) > 1:
                    for k in range(nums[0] + 1, nums[-1]):
                        if k not in nums:
                            counts['gap in the pack numbering'] += 1
                            gaps.append({'part': key, 'class': 'gap in the pack numbering, do not write',
                                         'lesson': k, 'title': '', 'title_ar': '',
                                         'member_numbers': nums})
                if mem:
                    diffs = [abs(m['member_no'] - m['pos']) for m in mem if m['pos'] and m['member_no']]
                    if len(nums) >= 4 and diffs and max(diffs) > 1:
                        mismatch.append({'part': key, 'members': len(mem),
                                         'member_numbers': [m['member_no'] for m in mem],
                                         'max_offset': max(diffs), 'rows': len(rows)})
    mismatch.sort(key=lambda x: (-x['max_offset'], -x['members'], x['part']))
    return rows_out, counts, parts_out, mismatch, gaps

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--json', default=None)
    ap.add_argument('--csv-dir', default=None)
    a = ap.parse_args()
    rows, counts, parts, mismatch, gaps = classify(a.tree)
    print('rows classified: %d' % sum(counts.values()))
    for k in ('held, path resolves', 'held, title matches a member', 'held, position matches a member',
              'duplicate of a held row by title', 'possible duplicate of a held row, title reworded',
              'junk title, a header or footer captured', 'genuinely missing', 'no pack for the part', 'gap in the pack numbering'):
        print('  %-38s %6d' % (k, counts[k]))
    held = sum(v for k, v in counts.items() if k.startswith('held'))
    dups = counts['duplicate of a held row by title'] + counts['possible duplicate of a held row, title reworded']
    print('held total: %d   missing: %d   duplicates: %d   gaps: %d'
          % (held, counts['genuinely missing'], dups, counts['gap in the pack numbering']))
    print('parts whose member numbers sit more than one above their position: %d' % len(mismatch))
    for m in mismatch[:3]:
        print('  %-22s rows %-3d members %-3d numbers %s offset %d'
              % (m['part'], m['rows'], m['members'], m['member_numbers'][:8], m['max_offset']))
    if a.json:
        json.dump({'counts': dict(counts), 'mismatch': mismatch[:40], 'parts': parts,
                   'gaps': len(gaps)},
                  open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if a.csv_dir:
        F = ['part', 'class', 'lesson', 'title', 'title_ar']
        miss = [r for r in rows if r['class'] in ('genuinely missing', 'no pack for the part')] + gaps
        junk = [r for r in rows if r['class'] == 'junk title, a header or footer captured']
        dup = [r for r in rows if r['class'] in ('duplicate of a held row by title',
                                                 'possible duplicate of a held row, title reworded')]
        pos = [r for r in rows if r['class'] == 'held, position matches a member']
        def w(path, rs):
            os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
            with open(path, 'w', newline='', encoding='utf-8') as f:
                wr = csv.DictWriter(f, fieldnames=F + (['member'] if rs and 'member' in rs[0] else []),
                                    extrasaction='ignore')
                wr.writeheader(); wr.writerows(rs)
        w(os.path.join(a.csv_dir, 'missing-lessons.csv'), miss)
        w(os.path.join(a.csv_dir, 'rows-duplicate-title.csv'), dup)
        w(os.path.join(a.csv_dir, 'rows-held-by-position.csv'), pos)
        w(os.path.join(a.csv_dir, 'rows-junk-title.csv'), junk)
        by = collections.defaultdict(list)
        for r in miss:
            by[r['part'].split('/')[0]].append(r)
        subs = sorted({r['part'].split('/')[0] for r in rows})
        for s in subs:
            w(os.path.join(a.csv_dir, 'missing-lessons', '%s.csv' % s), by.get(s, []))
        print('csv: %d missing rows (%d to write + %d gaps), %d duplicates, %d junk titles, %d held-by-position, %d subject files'
              % (len(miss), len(miss) - len(gaps), len(gaps), len(dup), len(junk), len(pos), len(subs)))
    return 0

if __name__ == '__main__':
    sys.exit(main())
