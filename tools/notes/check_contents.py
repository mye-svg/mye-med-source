#!/usr/bin/env python3
"""Check a chapter book's contents page against its own cover and its own body.

19 Dec 2026, from main: the section-to-part mapping in the book builder must be declared in the
source, not derived from the first component of the section number. Anatomy numbers sections by
chapter (4.1 ... 4.25), so a builder that reads int(s['num'].split('.')[0]) puts every section under
the chapter's own part and leaves the rest of the parts empty.

This is the gate for that, and it checks three things on a BUILT book, because the built book is what
a student opens:

  1. every part carries at least one entry
  2. the entries sum to the total the cover claims
  3. no section appears under two parts

Two input modes:

    check_contents.py --pdf notes/MYE-anat-ch4-Abdomen.pdf
    check_contents.py --json book.json      (parts: [{num, title, sections: [{num, title}]}], cover_total)

A gate that has never failed has never been tested. The live four pass; the way to prove the gate
works is to feed it a copy with one entry moved under a second part (see --selftest).

Exit 0 pass, 1 fail, 2 unreadable input.
"""
import argparse, json, re, subprocess, sys

# A part line on the contents page: the part number, then the title, then the page it starts on.
# "1                 The Shoulder and the Axilla                                          6"
PART = re.compile(r'^\s*(\d{1,2})\s{2,}(\S.*?)\s{2,}(\d{1,3})\s*$')
# A section line: the section number and its title. "4.13   The hindgut: ...   39"
SECTION = re.compile(r'^\s*(\d{1,2}\.\d{1,2})\s{2,}(\S.*?)\s{2,}(\d{1,3})\s*$')
# A section line whose title wrapped onto the line above, so this line is only number + page.
SECTION_BARE = re.compile(r'^\s*(\d{1,2}\.\d{1,2})\s{2,}(\d{1,3})\s*$')
# Question-bank entries: "QB1   Questions   78" and the older "5.1   Questions   94".
QB = re.compile(r'^\s*(QB\d{1,2})\s{2,}(\S.*?)\s{2,}(\d{1,3})\s*$')
COVER = re.compile(r'(\d{1,3})\s+sections\b')


END_OF_CONTENTS = re.compile(r'(?m)^\s*Figures and tables\s*$')


def contents_page(pdf):
    """The front-matter contents, which may run onto a second page.

    19 Dec 2026: the first version read ONE page and so called a correct book wrong - pat ch3
    Neoplasia lists 4.1 on the contents page and continues 4.2, 4.3 onto the next one, which read as
    "29 listed against a cover of 31". The list ends where the figures and tables list begins.
    """
    start = None
    for page in (2, 3, 4):
        t = subprocess.run(['pdftotext', '-f', str(page), '-l', str(page), '-layout', pdf, '-'],
                           capture_output=True, text=True).stdout
        if re.search(r'(?m)^\s*Contents\s*$', t):
            start = page
            break
    if start is None:
        return None, ''
    chunks = []
    for page in range(start, start + 3):
        t = subprocess.run(['pdftotext', '-f', str(page), '-l', str(page), '-layout', pdf, '-'],
                           capture_output=True, text=True).stdout
        m = END_OF_CONTENTS.search(t)
        if m:
            chunks.append(t[:m.start()])
            break
        chunks.append(t)
    return start, '\n'.join(chunks)


def cover_total(pdf):
    t = subprocess.run(['pdftotext', '-f', '1', '-l', '1', '-layout', pdf, '-'],
                       capture_output=True, text=True).stdout
    m = COVER.search(t)
    return int(m.group(1)) if m else None


def parse_pdf(pdf):
    page, text = contents_page(pdf)
    if page is None:
        return None
    parts, cur, seen = {}, None, []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = SECTION.match(line) or SECTION_BARE.match(line) or QB.match(line)
        if m:
            ident = m.group(1)
            if cur is None:
                raise SystemExit('contents page %d: entry %s appears before any part' % (page, ident))
            parts[cur]['entries'].append(ident)
            seen.append((ident, cur))
            continue
        m = PART.match(line)
        if m:
            # A part line ends with a page number and carries no dot in its number.
            cur = int(m.group(1))
            parts.setdefault(cur, {'title': m.group(2).strip(), 'entries': []})
    body = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True).stdout
    body_ids = sorted(set(re.findall(r'(?m)^\s*(\d{1,2}\.\d{1,2})\s{2,}\S', body)))
    return {'cover_total': cover_total(pdf), 'parts': parts, 'entries': seen, 'body_ids': body_ids,
            'page': page}


def parse_json(path):
    j = json.load(open(path, encoding='utf-8'))
    parts, seen = {}, []
    for p in j.get('parts') or []:
        num = int(p.get('num') or 0)
        parts[num] = {'title': p.get('title') or '', 'entries': []}
        for s in p.get('sections') or []:
            ident = str(s.get('num') or '')
            parts[num]['entries'].append(ident)
            seen.append((ident, num))
    return {'cover_total': j.get('cover_total'), 'parts': parts, 'entries': seen,
            'body_ids': [str(x) for x in (j.get('body_sections') or [])], 'page': None}


def check(doc):
    fails, notes = [], []
    if doc['cover_total'] is None:
        fails.append('the cover does not state a section total, so the sum has nothing to check against')
    empty = sorted(n for n, p in doc['parts'].items() if not p['entries'])
    if empty:
        fails.append('part(s) %s carry no entries' % ', '.join(str(n) for n in empty))
    listed = len(doc['entries'])
    if doc['cover_total'] is not None and listed != doc['cover_total']:
        fails.append('the contents page lists %d entries and the cover claims %d'
                     % (listed, doc['cover_total']))
    by_id = {}
    for ident, part in doc['entries']:
        by_id.setdefault(ident, []).append(part)
    twice = {k: v for k, v in by_id.items() if len(v) > 1}
    if twice:
        fails.append('section(s) under more than one part: '
                     + ', '.join('%s -> parts %s' % (k, ','.join(str(x) for x in v))
                                 for k, v in sorted(twice.items())))
    # A section under the WRONG part is invisible to the three checks above - the total still adds
    # up and no number is listed twice. What betrays it is the numbering: the sections run in one
    # sequence through the book, so a part holds an unbroken run and the runs follow each other.
    numbered = [(i, p) for i, p in doc['entries'] if re.match(r'^\d+\.\d+$', i)]
    def key(ident):
        a, b = ident.split('.')
        return (int(a), int(b))
    seq = [key(i) for i, _ in numbered]
    out_of_order = [(numbered[n][0], numbered[n - 1][0]) for n in range(1, len(seq)) if seq[n] <= seq[n - 1]]
    if out_of_order:
        fails.append('section numbering runs backwards at: '
                     + ', '.join('%s after %s' % (b, a) for b, a in out_of_order[:6]))
    for part, p in sorted(doc['parts'].items()):
        mine = [key(i) for i in p['entries'] if re.match(r'^\d+\.\d+$', i)]
        if len(mine) < 2:
            continue
        if len({m[0] for m in mine}) > 1:
            fails.append('part %d mixes chapter prefixes %s, so it holds sections from two runs'
                         % (part, sorted({m[0] for m in mine})))
            continue
        lo, hi = min(m[1] for m in mine), max(m[1] for m in mine)
        span = hi - lo + 1
        if span != len(mine):
            gaps = sorted(set(range(lo, hi + 1)) - {m[1] for m in mine})
            fails.append('part %d holds %d section(s) spanning %d numbers, so its run is broken at %s'
                         % (part, len(mine), span, ', '.join('%d.%02d' % (mine[0][0], g) for g in gaps[:6])))
    if doc['body_ids']:
        missing = [s for s in doc['body_ids'] if s not in by_id]
        extra = [s for s in by_id if s not in doc['body_ids'] and '.' in s]
        if missing:
            fails.append('the body carries %d section(s) the contents page does not list: %s'
                         % (len(missing), ', '.join(missing[:8])))
        if extra:
            fails.append('the contents page lists %d section(s) the body does not carry: %s'
                         % (len(extra), ', '.join(sorted(extra)[:8])))
    for n in sorted(doc['parts']):
        notes.append('  part %d: %d entr%s  %s' % (n, len(doc['parts'][n]['entries']),
                                                   'y' if len(doc['parts'][n]['entries']) == 1 else 'ies',
                                                   doc['parts'][n]['title'][:60]))
    return fails, notes


def selftest(pdf):
    """Break a passing book in the two ways this gate exists to catch, and demand a FAIL each time.

    What this gate CANNOT see: whether a section sits under the RIGHT part. That is a property of the
    source's declared membership, not of the page, and pretending otherwise would be the same fault
    as a size rule calling a one-page lesson filler. Two things it can see, and both are how the
    fault shows up: an entry that lands under two parts, and a part left with nothing in it.
    """
    base = parse_pdf(pdf)
    if not base or not base['parts']:
        raise SystemExit('selftest needs a book whose contents page parses')
    order = sorted(base['parts'])
    first, second = order[0], order[1]
    ok = True

    # The case main asked for by name: one section MOVED under a second part. Nothing is listed
    # twice and the total is unchanged, so only the numbering can betray it - which is why the
    # ordering and contiguity checks exist.
    doc = json.loads(json.dumps(base))
    doc['parts'] = {int(k): v for k, v in doc['parts'].items()}
    moved = doc['parts'][first]['entries'][2] if len(doc['parts'][first]['entries']) > 2 \
        else doc['parts'][first]['entries'][0]
    doc['parts'][first]['entries'].remove(moved)
    doc['parts'][second]['entries'].insert(0, moved)
    doc['entries'] = [(i, second if i == moved else p) for i, p in base['entries']]
    fails, _ = check(doc)
    print('SELFTEST 0: %s MOVED from part %d to part %d -> %s'
          % (moved, first, second, 'FAIL as required' if fails else 'PASSED - THE GATE IS BLIND'))
    for f in fails:
        print('  FAIL', f)
    ok = ok and bool(fails)

    doc = json.loads(json.dumps(base))
    doc['parts'] = {int(k): v for k, v in doc['parts'].items()}
    dup = doc['parts'][first]['entries'][0]
    doc['parts'][second]['entries'].append(dup)
    doc['entries'] = base['entries'] + [(dup, second)]
    fails, _ = check(doc)
    print('SELFTEST 1: %s listed under part %d and part %d -> %s'
          % (dup, first, second, 'FAIL as required' if fails else 'PASSED - THE GATE IS BLIND'))
    for f in fails:
        print('  FAIL', f)
    ok = ok and bool(fails)

    doc = json.loads(json.dumps(base))
    doc['parts'] = {int(k): v for k, v in doc['parts'].items()}
    emptied = doc['parts'][second]['entries'][:]
    doc['parts'][second]['entries'] = []
    doc['entries'] = [(i, p) for i, p in base['entries'] if p != second]
    fails, _ = check(doc)
    print('SELFTEST 2: part %d emptied of %d entr%s -> %s'
          % (second, len(emptied), 'y' if len(emptied) == 1 else 'ies',
             'FAIL as required' if fails else 'PASSED - THE GATE IS BLIND'))
    for f in fails:
        print('  FAIL', f)
    ok = ok and bool(fails)
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf')
    ap.add_argument('--json')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        if not a.pdf:
            raise SystemExit('--selftest needs --pdf')
        sys.exit(selftest(a.pdf))
    if a.pdf:
        doc = parse_pdf(a.pdf)
        if doc is None:
            print('FAIL %s: no contents page in pages 2-4' % a.pdf)
            sys.exit(2)
        label = a.pdf
    elif a.json:
        doc = parse_json(a.json)
        label = a.json
    else:
        raise SystemExit('give --pdf or --json')
    fails, notes = check(doc)
    print('%s  %s' % ('FAIL' if fails else 'PASS', label))
    print('  cover claims %s | listed %d | parts %d'
          % (doc['cover_total'], len(doc['entries']), len(doc['parts'])))
    for n in notes:
        print(n)
    for f in fails:
        print('  FAIL', f)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
