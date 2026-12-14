#!/usr/bin/env python3
"""One place that answers: what is this lesson called?

Order of trust (never invent a title):
  1. the kit's structured JSON in the lesson directory -> meta.title
  2. the lesson PDF's own first page (brand line, breadcrumb line, then the title)
  3. refuse, with the reason

usage:
  lesson_titles.py --dir DIR              # report every lesson found in DIR
  lesson_titles.py --json-file F ...      # unit-test the structured path only
"""
import argparse, glob, json, os, re, subprocess, sys

BRAND = re.compile(r'^MYE', re.I)
BREADCRUMB = re.compile(r'(\bLESSON\b|·)')


def from_json(path):
    d = json.load(open(path, encoding='utf-8'))
    meta = d.get('meta') or {}
    t = (meta.get('title') or '').strip()
    if not t:
        return None, 'json has no meta.title'
    return t, f'json:{os.path.basename(path)}'


def from_pdf(path):
    txt = subprocess.run(['pdftotext', '-f', '1', '-l', '1', path, '-'],
                         capture_output=True, text=True).stdout
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    if not lines:
        return None, 'pdf page 1 has no text'
    i = 1 if BRAND.match(lines[0]) else 0
    if i < len(lines) and BREADCRUMB.search(lines[i]):
        i += 1
    if i >= len(lines):
        return None, 'no line after the breadcrumb'
    t = lines[i]
    if not (8 <= len(t) <= 140):
        return None, f'title candidate looks wrong: {t[:40]!r}'
    return t, 'pdf:page1'


def lesson_title(lesson_dir, n):
    cands = sorted(glob.glob(os.path.join(lesson_dir, f'*-L{n}-lesson-*.json')))
    cands += sorted(glob.glob(os.path.join(lesson_dir, f'*-p*-{n}.json')))
    for c in cands:
        t, why = from_json(c)
        if t:
            return t, why
    for pdf in sorted(glob.glob(os.path.join(lesson_dir, f'L{n:02d}_*_EN.pdf')) +
                      glob.glob(os.path.join(lesson_dir, f'*L{n}_*_EN.pdf'))):
        t, why = from_pdf(pdf)
        if t:
            return t, why
    return None, 'no json and no usable pdf title'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir')
    ap.add_argument('--json-file', nargs='*')
    a = ap.parse_args()
    if a.json_file:
        ok = 0
        lens = []
        for f in a.json_file:
            t, why = from_json(f)
            if t:
                ok += 1; lens.append(len(t))
            else:
                print(f'FAIL {os.path.basename(f)}: {why}')
        print(f'json path: {ok}/{len(a.json_file)} titles, at-48: {sum(1 for x in lens if x == 48)}, '
              f'longest: {max(lens) if lens else 0}')
        return 0 if ok == len(a.json_file) else 1
    if a.dir:
        n = 1
        while True:
            t, why = lesson_title(a.dir, n)
            if t is None and n > 1:
                break
            print(f'L{n:<3} {t!r:60} [{why}]')
            n += 1
            if n > 60:
                break
        return 0
    ap.print_help()
    return 2


if __name__ == '__main__':
    sys.exit(main())
