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
            zo.writestr('lessons.json', json.dumps({'lessons': rows}, ensure_ascii=False, indent=1))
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
            new.append(e)
        part['lessons'] = new
        json.dump(d, open(idx_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(f'index        : {key} updated ({len(new)} lessons)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
