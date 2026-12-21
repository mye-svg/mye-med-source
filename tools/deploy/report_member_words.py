#!/usr/bin/env python3
"""Print every member's whole-document word count for the packs this deploy changes.

21 Dec 2026, main's step two: the deploy chain has no length check at all, so a member that never
went through a lane's kit can ship short and nothing here would say so. The kit's own floor is
6,000 whole-document words (check_lesson.py: MIN_WORDS = 6000, counted as every word on every page,
apparatus included), and this tool prints the same unit so the deploy log can never disagree with
the kit about a number.

Reporting only, by design and by instruction: it prints, it never fails a build. The gate itself
goes in later, in a quiet window, on this same unit.

  report_member_words.py --tree T [--parts sid/ch/p,...] [--limit N]
"""
import argparse, json, os, re, subprocess, sys, tempfile, zipfile

FLOOR = 6000
# Apparatus members are not lessons and the kit never grades them: 1_Explanation_EN.pdf is the
# part's own summary, 3_Quiz and 4_Exam are questions, Bank/ is the bank.
APPARATUS = re.compile(r'^\d+[a-z]?_|^Bank/|^manifest|^PACK-NOTES', re.I)


def pack_path(tree, sid, c, p):
    for base in ('paid-packs', 'packs'):
        f = os.path.join(tree, base, '%s-ch%s-p%s.zip' % (sid, c, p))
        if os.path.isfile(f):
            return f
    d = os.path.join(tree, 'packs', sid, 'ch%s' % c, 'p%s' % p)
    return d if os.path.isdir(d) else None


def members(src):
    if src.endswith('.zip'):
        with zipfile.ZipFile(src) as z:
            return [n for n in z.namelist()
                    if n.lower().endswith('.pdf') and not os.path.basename(n).lower().startswith('merged')]
    out = []
    for root, _, files in os.walk(src):
        for fn in files:
            if fn.lower().endswith('.pdf') and not fn.lower().startswith('merged'):
                out.append(os.path.relpath(os.path.join(root, fn), src).replace(os.sep, '/'))
    return out


def words_of(src, rel):
    tmp = tempfile.mkdtemp(prefix='rw')
    try:
        dest = os.path.join(tmp, 'm.pdf')
        if src.endswith('.zip'):
            with zipfile.ZipFile(src) as z, z.open(rel) as f, open(dest, 'wb') as o:
                o.write(f.read())
        else:
            with open(os.path.join(src, rel), 'rb') as f, open(dest, 'wb') as o:
                o.write(f.read())
        txt = subprocess.run(['pdftotext', dest, '-'], capture_output=True, text=True, timeout=180).stdout
        return len(txt.split())
    except Exception:
        return None
    finally:
        subprocess.run(['rm', '-rf', tmp])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--parts', default='', help='sid/ch/p,... - default: every part')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    todo = []
    if a.parts:
        for x in a.parts.split(','):
            bits = x.strip().split('/')
            if len(bits) == 3:
                todo.append((bits[0], bits[1], bits[2]))
    else:
        for path in sorted(__import__('glob').glob(os.path.join(a.tree, 'packs', 'index', '*.json'))):
            sid = os.path.basename(path)[:-5]
            if sid in ('flags', 'partpdfs', '.counts'):
                continue
            try:
                d = json.load(open(path, encoding='utf-8'))
            except Exception:
                continue
            for c, cv in (d.get('chapters') or {}).items():
                for p in ((cv or {}).get('parts') or {}):
                    todo.append((sid, str(c), str(p)))
    if a.limit:
        todo = todo[:a.limit]
    under = 0
    seen = 0
    for sid, c, p in todo:
        src = pack_path(a.tree, sid, c, p)
        if not src:
            continue
        rows = []
        for rel in members(src):
            w = words_of(src, rel)
            if w is None:
                continue
            seen += 1
            if w < FLOOR and not APPARATUS.search(os.path.basename(rel)):
                under += 1
            rows.append((w, rel))
        if not rows:
            continue
        rows.sort()
        print('WORDS %s/%s/%s: %d members, lowest %d %s, highest %d' % (
            sid, c, p, len(rows), rows[0][0], os.path.basename(rows[0][1]), rows[-1][0]))
        for w, rel in rows:
            if w < FLOOR:
                if APPARATUS.search(os.path.basename(rel)):
                    print('  apparatus %d words %s (not a lesson, not graded)' % (w, rel))
                else:
                    print('  UNDER FLOOR %d (floor %d) %s' % (w, FLOOR, rel))
    print('WORD REPORT: %d member(s) counted, %d under the %d-word floor (reporting only, nothing blocked)'
          % (seen, under, FLOOR))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
