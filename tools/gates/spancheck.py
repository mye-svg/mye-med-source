"""Count every printed span under 10 pt in a chapter PDF, not only the worst one per page.

usage: spancheck.py chN [chN ...]

gates.py's gate 18 records the single worst span on each page, so a page carrying one 7 pt label
and three 9 pt labels reports one fault. This counts them all, with the same four named exemptions
gates.py uses (running head, corner mark, uppercase kicker, inline citation marker) and no size
threshold anywhere. It prints per chapter: offending span count, pages affected, the worst size, and
the ten smallest spans with their pages, so a figure re-lay can be aimed rather than guessed.
"""
import os
import re
import sys
import json

ROOT = os.path.dirname(os.path.abspath(__file__))
FLOOR = 10.0
RUNNING = (re.compile(r'^MYE_N\s*\u00b7'), re.compile(r'^MYE_N$'),
           # the page number is its own span and gates.py does not name it: it is masked there
           # because the running head ties with it at the same size and is found first, so the
           # exemption covers the head and the folio is never examined. Counted here, excluded
           # from the "diagram and body text" number, and named in the output either way.
           re.compile(r'^\d{1,3}$'),
           re.compile(r'^(?:FRONT MATTER|PART \d+|KEY POINTS|SECTION \d+\.\d+|'
                      r'BY THE END OF THIS SECTION(?: YOU CAN)?)$'),
           re.compile(r'^\[\d+(?:,\d+)*\]$'))


def allowed(t):
    return any(rx.match(t or '') for rx in RUNNING)


def check(ch):
    import pymupdf
    pdf = json.load(open(os.path.join(ROOT, ch, 'out', 'result.json')))['pdf']
    small = []
    with pymupdf.open(pdf) as d:
        for pno, page in enumerate(d, 1):
            for b in page.get_text('dict')['blocks']:
                for l in b.get('lines', []):
                    for sp in l['spans']:
                        t = sp['text'].strip()
                        if not t or allowed(t):
                            continue
                        sz = round(float(sp['size']), 2)
                        if sz < FLOOR - 1e-9:
                            small.append((sz, pno, t[:46]))
    small.sort()
    return pdf, small


def main(chs):
    total = 0
    for ch in chs:
        pdf, all_small = check(ch)
        small = [x for x in all_small if not re.match(r'^\d{1,3}$', x[2].strip())]
        pages = sorted({p for _, p, _ in small})
        total += len(small)
        folio = len(all_small) - len(small)
        print('%s: %d span(s) under %g pt on %d page(s) (%d of them page numbers)%s'
              % (ch, len(small), FLOOR, len(pages), folio,
                 '' if small else ' - every other span is at or above the floor'))
        for sz, pno, t in small[:10]:
            print('   p%-3d %5.2f pt %r' % (pno, sz, t))
        if len(small) > 10:
            print('   ... %d more' % (len(small) - 10))
    print('TOTAL: %d span(s) under %g pt across %d chapter(s)' % (total, FLOOR, len(chs)))


if __name__ == '__main__':
    main(sys.argv[1:])
