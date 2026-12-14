#!/usr/bin/env python3
"""Put a credits row on practical/credits for every card that has an image and none.

The page is organised as one <h2> per subject and one table under it, so a row belongs to the
section named by the card's part prefix. Rows are kept in part then card-id order, and the
header row stays first.

usage: add_credit_rows.py --tree /tmp/msk22 --rows tools/index/practical-credit-gap-20261215.json
                          [--apply] [--backup DIR]
"""
import argparse, html, json, os, re, shutil, sys

ROW = ('<tr><td class="ltr">{id}<div style="font-size:11px;color:#64748b">{title}</div></td>'
       '<td class="ltr">{part}</td><td>{author}</td><td>{licence}</td><td>{src}</td></tr>')

def row_html(r):
    src = r.get('source') or ''
    cell = ('<a class="ltr" href="%s" target="_blank" rel="noopener">المصدر</a>' % html.escape(src, quote=True)) \
        if src else '—'
    return ROW.format(id=html.escape(r['id']), title=html.escape((r.get('title') or '')[:90]),
                      part=html.escape(r['part']), author=html.escape(r.get('author') or ''),
                      licence=html.escape(r.get('licence') or ''), src=cell)

def sort_rows(body):
    rows = re.findall(r'<tr>.*?</tr>', body, re.S)
    if not rows:
        return body
    head = [x for x in rows if '<th>' in x]
    data = [x for x in rows if '<th>' not in x]
    def key(tr):
        m = re.search(r'<td class="ltr">([^/<]+)/', tr)
        i = re.search(r'<td class="ltr">([a-z0-9][a-z0-9-]*)', tr)
        return (m.group(1) if m else '', i.group(1) if i else '')
    data.sort(key=key)
    return ''.join(head + data)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--rows', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--backup', default=None)
    a = ap.parse_args()
    path = os.path.join(a.tree, 'practical', 'credits.html')
    s = open(path, encoding='utf-8').read()
    rec = json.load(open(a.rows, encoding='utf-8'))
    # A row exists only if a cell STARTS with the id; a substring test would call
    # 'pgimed-c1-m006' a hit for 'imed-c1-m006' and skip a real gap.
    have = set(re.findall(r'<td class="ltr">([a-z0-9][a-z0-9-]*?)(?=[<A-Z\u0600-\u06FF\s]|</td>|$)', s))
    want = {r['id']: r for r in rec['rows'] if r['id'] not in have}
    print('rows to add: %d of %d' % (len(want), len(rec['rows'])))
    by_subj = {}
    for r in want.values():
        by_subj.setdefault(r['part'].split('/')[0], []).append(r)
    added, missing_section = 0, []
    for subj, rows in sorted(by_subj.items()):
        pat = re.compile(r'(<h2>%s <span class="ltr">\(%s\)</span></h2><table>)(.*?)(</table>)'
                         % (re.escape(subj), re.escape(subj)), re.S)
        m = pat.search(s)
        if not m:
            missing_section.append((subj, len(rows)))
            continue
        body = m.group(2) + ''.join(row_html(r) for r in rows)
        s = s[:m.start()] + m.group(1) + sort_rows(body) + m.group(3) + s[m.end():]
        added += len(rows)
        print('  %-14s +%d' % (subj, len(rows)))
    if missing_section:
        # a subject with no section gets one, in the same shape as the others, before </main>
        for subj, rows in missing_section:
            rows_list = by_subj[subj]
            block = ('<h2>%s <span class="ltr">(%s)</span></h2><table><tr><th>الكارت</th><th>الجزء</th>'
                     '<th>المؤلف</th><th>الرخصة</th><th>المصدر</th></tr>%s</table>'
                     % (subj, subj, ''.join(row_html(r) for r in rows_list)))
            s = s.replace('</main>', block + '</main>', 1)
            added += len(rows_list)
            print('  %-14s +%d (new section)' % (subj, len(rows_list)))
    print('added %d row(s); rows now %d' % (added, s.count('<tr>')))
    if a.apply and added:
        if a.backup:
            os.makedirs(a.backup, exist_ok=True)
            shutil.copy2(path, os.path.join(a.backup, 'credits.html'))
            print('backup: %s' % a.backup)
        open(path, 'w', encoding='utf-8').write(s)
        print('WROTE %s' % path)
    return 0

if __name__ == '__main__':
    sys.exit(main())
