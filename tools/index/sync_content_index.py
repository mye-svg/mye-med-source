"""Apply the duplicate-row collapse, then keep content-index in step with the subject indexes.

Run after tools/index/collapse_duplicate_rows.py --write. It removes from content-index's subjects tree
any lesson row the subject index no longer has, so the master index and the subject indexes describe the
same set of lessons.
"""
import json
import os
import sys

ROOT = os.environ.get("MYE_MIRROR", "/tmp/prodF")
ci_path = os.path.join(ROOT, 'packs', 'content-index.json')
ci = json.load(open(ci_path, encoding='utf-8'))
removed = 0
for name in sorted(os.listdir(os.path.join(ROOT, 'packs', 'index'))):
    if not name.endswith('.json') or name.endswith('-planned.json'):
        continue
    subject = name[:-5]
    node = ci['subjects'].get(subject)
    if not node:
        continue
    idx = json.load(open(os.path.join(ROOT, 'packs', 'index', name), encoding='utf-8'))
    for ch, cv in (idx.get('chapters') or {}).items():
        for pn, pv in (cv.get('parts') or {}).items():
            tgt = ((node.get('chapters') or {}).get(ch) or {}).get('parts', {}).get(pn)
            if not tgt:
                continue
            live = {str(l.get('n')) for l in (pv.get('lessons') or [])}
            keep = []
            for l in (tgt.get('lessons') or []):
                if str(l.get('n')) in live:
                    keep.append(l)
                else:
                    removed += 1
            tgt['lessons'] = keep
with open(ci_path, 'w', encoding='utf-8') as f:
    json.dump(ci, f, ensure_ascii=False, separators=(',', ':'))
    f.write('\n')
print('content-index: %d lesson entries removed to match the subject indexes' % removed)
