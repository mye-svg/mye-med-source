#!/usr/bin/env python3
"""Derive a pack's lesson rows from the lesson PDFs inside the pack.

A pack's lessons.json is a RECORD of the pack's own contents. It drifts whenever it is
written by hand, by a different tool, or before the files were rebuilt: on 17 Dec 2026,
1,077 of 2,007 packs carried a lessons.json that under-declared their own lessons, and one
placed pack carried a row one page short of its file.

So the record is generated from the files, never edited beside them.

    tools/deploy/lesson_rows.py --pack packs/phys-ch1-p1.zip            # print the rows
    tools/deploy/lesson_rows.py --pack packs/phys-ch1-p1.zip --write    # rewrite the member

Members are found by extension, not by the record: every Lessons/*.pdf is a lesson, and a
file ending _AR is the Arabic companion of the same number. Nothing here reads lessons.json
to decide what a lesson is - that is the fault this exists to remove.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

NUM = re.compile(r'L(\d{1,3})')


def _pdfinfo(data):
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
        f.write(data)
        path = f.name
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
        txt = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True).stdout
    finally:
        os.unlink(path)
    pages = None
    for line in out.splitlines():
        if line.startswith('Pages:'):
            pages = int(line.split()[1])
            break
    words = len(re.findall(r'[A-Za-z]{2,}', txt))
    return pages, words


def rows_from_pack(pack_path):
    """Every lesson PDF in the pack, as a row. Raises if a PDF cannot be read."""
    zf = zipfile.ZipFile(pack_path)
    names = zf.namelist()
    lessons = sorted(n for n in names
                     if n.startswith('Lessons/') and n.lower().endswith('.pdf'))
    by_num = {}
    for name in lessons:
        base = os.path.basename(name)[:-4]
        m = NUM.search(base)
        if not m:
            raise SystemExit('lesson file with no L<number> in its name: %s' % name)
        num = int(m.group(1))
        is_ar = base.upper().endswith('_AR')
        title = base[m.end():]
        title = re.sub(r'_(EN|AR)$', '', title, flags=re.I)
        title = title.replace('_', ' ').strip()
        e = by_num.setdefault(num, {'n': num, 'lesson': num, 'title_en': title,
                                    'title_ar': '', 'en': '', 'ar': '',
                                    'words_en': 0, 'words_ar': 0, 'pages': None, 'bytes': 0})
        data = zf.read(name)
        pages, words = _pdfinfo(data)
        if is_ar:
            e['ar'] = name
            e['words_ar'] = words
        else:
            e['en'] = name
            e['words_en'] = words
            e['pages'] = pages
            e['bytes'] = len(data)
            e['title_en'] = title
    rows = []
    for num in sorted(by_num):
        e = by_num[num]
        if not e['en']:
            raise SystemExit('lesson %d has an Arabic file and no English one' % num)
        if e['pages'] is None:
            raise SystemExit('could not read a page count for %s' % e['en'])
        rows.append(e)
    return rows


def write_lessons_json(pack_path, out_path=None):
    """Rewrite the pack with a lessons.json that matches its own files. Returns the rows."""
    rows = rows_from_pack(pack_path)
    payload = json.dumps(rows, ensure_ascii=False, indent=1).encode('utf-8')
    target = out_path or pack_path
    tmp = target + '.tmp-lessons'
    with zipfile.ZipFile(pack_path) as zi, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
        seen = False
        for item in zi.infolist():
            data = zi.read(item.filename)
            if item.filename == 'lessons.json':
                data = payload
                seen = True
            zo.writestr(item, data)
        if not seen:
            zo.writestr('lessons.json', payload)
    os.replace(tmp, target)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack', required=True)
    ap.add_argument('--write', action='store_true', help='rewrite the member in place')
    ap.add_argument('--out', help='write the corrected pack here instead of in place')
    a = ap.parse_args()
    if a.write or a.out:
        rows = write_lessons_json(a.pack, a.out)
        print('wrote %d rows; %d pages total' % (len(rows), sum(r['pages'] for r in rows)))
        return
    rows = rows_from_pack(a.pack)
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    print('%d lessons, %d pages total' % (len(rows), sum(r['pages'] for r in rows)), file=sys.stderr)


if __name__ == '__main__':
    main()
