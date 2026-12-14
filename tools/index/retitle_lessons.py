"""Write the 207 rows titled "lessons" from the heading of the lesson file each row names.

The title of a row must come from the lesson. A build wrote these rows from the pack manifest's key,
which is the string "lessons", so a student has been reading a lesson called "lessons" in 207 parts.

Every change is recorded with the file that was read and the heading taken from it, so the pass is
auditable row by row. Nothing else in the row changes: same number, same path, same measured numbers.
"""
import json
import os

ROOT = os.environ.get('MYE_MIRROR', '/tmp/prodF')
HERE = os.path.dirname(os.path.abspath(__file__))
verdicts = json.load(open(os.path.join(HERE, 'index-vs-pack-verdicts.json'), encoding='utf-8'))
junk = verdicts['row_title_is_junk']

# part -> {row number: (file, heading)}
wanted = {}
for rec in junk:
    subj, ch, pn = rec['part'].split()[0], rec['part'].split()[1][2:], rec['part'].split()[2][1:]
    wanted.setdefault(subj, {}).setdefault((ch, pn), {})[str(rec['row_n'])] = (rec['file'], rec['file_heading'])

audit = {'recorded_on': '2026-12-14',
         'rule': 'the title comes from the lesson file\'s own heading, never from a manifest key',
         'rows': []}
changed = 0
for subject, parts in wanted.items():
    path = os.path.join(ROOT, 'packs', 'index', '%s.json' % subject)
    data = json.load(open(path, encoding='utf-8'))
    touched = False
    for ch, cv in (data.get('chapters') or {}).items():
        for pn, pv in (cv.get('parts') or {}).items():
            rows = pv.get('lessons') or []
            for r in rows:
                key = str(r.get('n'))
                if (ch, pn) in parts and key in parts[(ch, pn)]:
                    f, heading = parts[(ch, pn)][key]
                    if not heading:
                        continue
                    audit['rows'].append({'part': '%s ch%s p%s' % (subject, ch, pn), 'n': r.get('n'),
                                          'file': f, 'old_title': r.get('title_en'), 'new_title': heading})
                    r['title_en'] = heading
                    changed += 1
                    touched = True
    if touched:
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.write('\n')

# content-index carries its own copy of some of these rows: same rule, same source
ci_path = os.path.join(ROOT, 'packs', 'content-index.json')
ci = json.load(open(ci_path, encoding='utf-8'))
by_file = {rec['file']: rec['file_heading'] for rec in junk if rec['file_heading']}
ci_changed = 0
for subject, sv in (ci.get('subjects') or {}).items():
    for ch, cv in (sv.get('chapters') or {}).items():
        for pn, pv in (cv.get('parts') or {}).items():
            for l in (pv.get('lessons') or []):
                f = l.get('en')
                if f in by_file and (l.get('title_en') or '').strip().lower() in ('lessons', 'lesson', ''):
                    l['title_en'] = by_file[f]
                    ci_changed += 1
if ci_changed:
    with open(ci_path, 'w', encoding='utf-8') as fh:
        json.dump(ci, fh, ensure_ascii=False, separators=(',', ':'))
        fh.write('\n')

audit['count'] = len(audit['rows'])
audit['content_index_rows_retitled'] = ci_changed
with open(os.path.join(HERE, 'retitled-lessons.json'), 'w', encoding='utf-8') as fh:
    json.dump(audit, fh, ensure_ascii=False, indent=1)
    fh.write('\n')
print('subject index rows retitled:', changed)
print('content-index rows retitled:', ci_changed)
print('audit rows:', len(audit['rows']))
