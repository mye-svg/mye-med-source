#!/usr/bin/env python3
"""Write a part's lesson titles where the app reads them: lessons.json in the pack,
and the part's row in packs/index/<subject>.json.

Every title comes from lesson_titles.lesson_title (kit JSON first, PDF page 1 second).
If any lesson has no title the whole part is refused - a half-filled manifest is how the
old pipeline produced a 10-row lessons.json for an 18-lesson part.

rehearsal (default) prints what it would write; --apply writes.
"""
import argparse, json, os, re, shutil, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lesson_titles import lesson_title


def lesson_numbers(src):
    nums = set()
    for name in os.listdir(src):
        m = re.match(r'L(\d+)[_.]', name) or re.match(r'.*-L(\d+)-lesson-.*\.json$', name)
        if m:
            nums.add(int(m.group(1)))
    return sorted(nums)


def collect(src):
    rows, missing = [], []
    for n in lesson_numbers(src):
        t, why = lesson_title(src, n)
        if t is None:
            missing.append((n, why))
        else:
            rows.append({'n': n, 'title_en': t})
    return rows, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', required=True)
    ap.add_argument('--chapter', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    rows, missing = collect(a.src)
    print(f'lessons.json : {len(rows)} rows from {a.src}')
    if missing:
        # A PARTIAL delivery carries only some of the part's lessons, and its PDFs may carry no
        # title the reader can recover. The catalogue row for that lesson already has one - it was
        # written when the part was planned - so the honest thing is to keep it rather than refuse
        # the part. A lesson with no title in the source AND no row title is still refused: that is
        # the half-filled manifest this check exists to stop.
        idx0 = os.path.join(a.tree, 'packs/index', f'{a.subject}.json')
        have = {}
        try:
            d0 = json.load(open(idx0, encoding='utf-8'))
            for r in (d0['chapters'][a.chapter]['parts'][a.part].get('lessons') or []):
                if r.get('title_en'):
                    have[int(r.get('n') or 0)] = r['title_en']
        except Exception:
            have = {}
        kept = 0
        for n, why in list(missing):
            if have.get(n):
                rows.append({'n': n, 'title_en': have[n]})
                missing.remove((n, why))
                kept += 1
        rows.sort(key=lambda r: r['n'])
        if kept:
            print(f'  kept       : {kept} title(s) from the catalogue row (the source carries none)')
    if missing:
        print(f'REFUSED: {len(missing)} lesson(s) have no title, first: L{missing[0][0]} ({missing[0][1]})')
        return 1
    if not rows:
        print('REFUSED: no lesson titles found in the source directory')
        return 1
    print(f'  first      : {rows[0]["title_en"]!r}')
    print(f'  last       : {rows[-1]["title_en"]!r}')
    at48 = [r for r in rows if len(r['title_en']) == 48]
    print(f'  at 48 chars: {len(at48)}')
    key = f'{a.subject}/{a.chapter}/{a.part}'
    idx_path = os.path.join(a.tree, 'packs/index', f'{a.subject}.json')
    old = None
    if os.path.exists(idx_path):
        d = json.load(open(idx_path, encoding='utf-8'))
        try:
            old = d['chapters'][a.chapter]['parts'][a.part].get('lessons') or []
        except Exception:
            old = None
    print(f'index row    : {key} lessons {len(old) if old is not None else "missing"} -> {len(rows)}')
    if not a.apply:
        print('REHEARSAL: nothing written (pass --apply)')
        return 0
    # lessons.json into the pack
    zp = os.path.join(a.tree, 'packs', f'{a.subject}-ch{a.chapter}-p{a.part}.zip')
    if not os.path.exists(zp):
        # 21 parts are paid and live in paid-packs/. Writing lessons.json only into packs/ meant a
        # paid part never got one, and the new-part gate refuses a pack with no lessons.json - so a
        # new PAID part could never be published. Same root order as publish_part.sh.
        zp = os.path.join(a.tree, 'paid-packs', f'{a.subject}-ch{a.chapter}-p{a.part}.zip')
    if os.path.exists(zp):
        tmp = zp + '.tmp'
        with zipfile.ZipFile(zp) as z:
            entries = [(i.filename, z.read(i.filename)) for i in z.infolist()]
        # The row must name the member that actually carries the lesson. On 15 Dec 2026 pgpsych
        # 1/11's rows pointed at L2..L7 while the members were L1..L6, so lesson 1 opened lesson
        # 2's document - the defect that reads as a wrong lesson rather than a missing one.
        member = {}
        for name, _ in entries:
            m = re.match(r'(?:.*/)?L(\d+)[_.].*\.pdf$', name, re.I)
            if m:
                member[int(m.group(1))] = name
        for r in rows:
            if r['n'] in member:
                r['en'] = member[r['n']]
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
            for name, data in entries:
                if name.lower() == 'lessons.json':
                    continue
                zo.writestr(name, data)
            # The pack's own lessons.json must list every lesson member it carries, not only the
            # ones this delivery covered: msk ch3 p2 has 18 members and a delivery of 14, and a
            # 14-row lessons.json made the pack and its catalogue row disagree.
            covered_n = {r['n'] for r in rows}
            pack_rows = list(rows)
            try:
                d0 = json.load(open(idx_path, encoding='utf-8'))
                for e in (d0['chapters'][a.chapter]['parts'][a.part].get('lessons') or []):
                    n0 = int(e.get('n') or 0)
                    if n0 and n0 not in covered_n:
                        pack_rows.append({'n': n0, 'title_en': e.get('title_en') or '', 'en': e.get('en') or ''})
            except Exception:
                pass
            pack_rows.sort(key=lambda r: r['n'])
            zo.writestr('lessons.json', json.dumps({'lessons': pack_rows}, ensure_ascii=False, indent=1))
        os.replace(tmp, zp)
        print(f'pack         : lessons.json written into {os.path.basename(zp)}')
    # index row
    if os.path.exists(idx_path):
        d = json.load(open(idx_path, encoding='utf-8'))
        part = d['chapters'][a.chapter]['parts'][a.part]
        old = part.get('lessons') or []
        by_n = {int(x.get('n') or 0): x for x in old}
        new = []
        for r in rows:
            e = by_n.get(r['n']) or {'n': r['n']}
            e['title_en'] = r['title_en']
            # The row must name the member that actually carries the lesson. This copied the title
            # and left `en` alone, so a part whose members are named L1_... kept rows pointing at
            # L01_..., and the deploy's parity check refused it: 9 rows naming a file the pack does
            # not carry and 9 members no row named.
            if r.get('en'):
                e['en'] = r['en']
            new.append(e)
        # A PARTIAL delivery carries only some of the part's lessons. Replacing the row list with
        # the rows we have would delete the catalogue rows for the lessons it does not cover - msk
        # ch3 p2 would have gone from 18 rows to 14 - so the list keeps every row it had, with the
        # titles of the rows this run wrote, and only appends a row that was not there at all.
        covered = {r['n'] for r in rows}
        kept_rows = [e for e in old if int(e.get('n') or 0) not in covered]
        merged_rows = sorted(list(new) + kept_rows, key=lambda e: int(e.get('n') or 0))
        if kept_rows:
            print('  kept       : %d catalogue row(s) the delivery does not cover' % len(kept_rows))
        part['lessons'] = merged_rows
        json.dump(d, open(idx_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(f'index        : {key} updated ({len(new)} lessons)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
