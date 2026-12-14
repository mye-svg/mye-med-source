#!/usr/bin/env python3
"""Edit the window list safely: write a temp file, validate it, then move it into place.

The list is the one artefact whose loss costs a night. A helper that opened it for writing before
reading it once truncated it to two lines, so every edit now goes through this: build the new text in
memory, write a sibling temp file, re-read that temp file and check it, and only then os.replace it.

Checks, all against the version being replaced:
  - the row count may not drop;
  - every row that names a file must still carry a hash-like cell;
  - the file may not shrink by more than a tenth.

    edit_window_list.py --doc <path> append --row '| file.pdf | 12 | abc...def | note |'
    edit_window_list.py --doc <path> replace --old '<exact text>' --new '<exact text>'
    edit_window_list.py --doc <path> delete-row --file '<name in the row>'
"""
import argparse, os, re, sys, tempfile

HASH = re.compile(r'^[0-9a-f]{6,}(\.\.\.[0-9a-f]{2,})?$', re.I)


def stats(text):
    rows = [l for l in text.split('\n') if l.strip().startswith('|') and '---' not in l]
    data = [r for r in rows if re.search(r'\.(pdf|zip)', r, re.I)]
    no_hash = [r for r in data if not any(HASH.match(c.strip()) for c in r.strip('|').split('|'))]
    return {'rows': len(rows), 'data': len(data), 'no_hash': no_hash, 'bytes': len(text)}


def validate(old, new, allow_drop=False):
    a, b = stats(old), stats(new)
    problems = []
    if b['rows'] < a['rows'] and not allow_drop:
        problems.append('rows dropped from %d to %d' % (a['rows'], b['rows']))
    if b['no_hash'] and len(b['no_hash']) > len(a['no_hash']):
        problems.append('%d row(s) name a file with no hash' % (len(b['no_hash']) - len(a['no_hash'])))
    if b['bytes'] < a['bytes'] * 0.9:
        problems.append('file shrank from %d to %d bytes' % (a['bytes'], b['bytes']))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc', required=True)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a1 = sub.add_parser('append'); a1.add_argument('--row', required=True)
    a2 = sub.add_parser('replace'); a2.add_argument('--old', required=True); a2.add_argument('--new', required=True)
    a3 = sub.add_parser('delete-row'); a3.add_argument('--file', required=True)
    a = ap.parse_args()
    old = open(a.doc, encoding='utf-8').read()
    if a.cmd == 'append':
        new = old.rstrip('\n') + '\n' + a.row.rstrip('\n') + '\n'
    elif a.cmd == 'replace':
        if a.old not in old:
            print('REFUSING: the text to replace is not in the file. Nothing written.')
            return 2
        new = old.replace(a.old, a.new)
    else:
        lines = old.split('\n')
        kept = [l for l in lines if a.file not in l]
        if len(kept) == len(lines):
            print('REFUSING: no row names %s. Nothing written.' % a.file)
            return 2
        new = '\n'.join(kept)
    problems = validate(old, new, allow_drop=(a.cmd == 'delete-row'))
    if problems:
        print('REFUSING:')
        for p in problems:
            print('  -', p)
        return 3
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(a.doc)), suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(new)
    again = open(tmp, encoding='utf-8').read()
    if again != new:
        os.unlink(tmp)
        print('REFUSING: the temp file does not read back as written. Nothing replaced.')
        return 4
    os.replace(tmp, a.doc)
    s = stats(again)
    print('ok: %d rows, %d data rows, %d bytes' % (s['rows'], s['data'], s['bytes']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
