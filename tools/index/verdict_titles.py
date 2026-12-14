"""For every index row whose title the pack does not confirm, ask the lesson file itself.

A row's title is right or wrong independently of what the pack manifest says: the PDF carries its own
heading. This opens the file the row names, takes the first lines of page 1, and compares them with the
row title. Three answers:

  * the file's heading agrees with the row title -> the row is right and the pack's manifest is the
    one that has no title (anat ch7 p2 is the pattern);
  * the row title is junk, e.g. the literal string "lessons" -> the row title is broken and the file
    supplies the title it should carry;
  * the file's heading disagrees with the row title -> the row describes a different lesson, which is
    the case that puts a lesson in front of a student under the wrong name.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_index import Resolver  # noqa: E402


def norm(t):
    t = (t or '').lower()
    t = re.sub(r'^lesson\s*\d+\s*[:\-\.]?\s*', '', t)
    t = re.sub(r'[^a-z0-9 ]', ' ', t)
    t = re.sub(r'\b(\w{4,})s\b', r'\1', t)
    return re.sub(r'\s+', ' ', t).strip()


def tokens(t):
    return set(w for w in norm(t).split() if len(w) > 3)


def heading(path):
    """The lesson title: the largest text on page 1, which is the heading, not the running head."""
    import pymupdf
    doc = pymupdf.open(path)
    try:
        if not doc.page_count:
            return ''
        spans = []
        for block in doc[0].get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                text = "".join(sp.get("text", "") for sp in line.get("spans", [])).strip()
                size = max((sp.get("size", 0) for sp in line.get("spans", [])), default=0)
                if text and 8 <= len(text) <= 160:
                    spans.append((size, line.get("bbox", [0, 0, 0, 0])[1], text))
    finally:
        doc.close()
    if not spans:
        return ''
    spans.sort(key=lambda s: (-s[0], s[1]))
    return spans[0][2]


def main(root, source):
    rep = json.load(open(source, encoding='utf-8'))
    out = {'row_is_right_manifest_has_no_title': [], 'row_title_is_junk': [], 'row_describes_another_lesson': []}
    for part in rep:
        if part['kind'] != 'titles':
            continue
        subject, ch, pn = part['part'].split()[0], part['part'].split()[1][2:], part['part'].split()[2][1:]
        for u in part['unmatched']:
            r = Resolver(root, subject)
            try:
                path, tmp = r.find(u['file'], ch, pn)
                if not path:
                    out['row_describes_another_lesson'].append({**u, 'part': part['part'], 'why': 'file does not resolve'})
                    continue
                head = heading(path)
                if tmp:
                    os.unlink(path)
            finally:
                r.close()
            tt, th = tokens(u['title']), tokens(head)
            overlap = len(tt & th) / float(max(1, min(len(tt), len(th)))) if tt and th else 0
            rec = {**u, 'part': part['part'], 'file_heading': head, 'overlap': round(overlap, 2)}
            if (u['title'] or '').strip().lower() in ('lessons', '', 'lesson'):
                out['row_title_is_junk'].append(rec)
            elif overlap >= 0.5 or th <= tt or tt <= th:
                out['row_is_right_manifest_has_no_title'].append(rec)
            else:
                out['row_describes_another_lesson'].append(rec)
    print('rows checked:', sum(len(v) for v in out.values()))
    for k, v in out.items():
        print('%-38s %d' % (k, len(v)))
    for rec in out['row_title_is_junk'][:8]:
        print('  JUNK  %-16s n=%-3s title=%r file heading=%r' % (rec['part'], rec['row_n'], rec['title'], rec['file_heading'][:60]))
    for rec in out['row_describes_another_lesson'][:20]:
        print('  WRONG %-16s n=%-3s title=%r file heading=%r (overlap %s)' % (rec['part'], rec['row_n'], (rec['title'] or '')[:50], rec['file_heading'][:50], rec['overlap']))
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index-vs-pack-verdicts.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(os.environ.get('MYE_MIRROR', '/tmp/prodF'),
         os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index-vs-pack.json'))
