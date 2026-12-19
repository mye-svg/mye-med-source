#!/usr/bin/env python3
"""Publish gate for one part pack.

A. FAIL if the part document (merged_EN.pdf) is a byte-identical copy of one of its own members.
   A part document that is a copy is not a concatenation of the lessons - it is one lesson wearing
   the part's name. This is the door that keeps the existing 1,366 from growing.

B. REPORT (does not fail) any member whose page count is under a third of the part's median, where the
   part is otherwise consistent (at least 60% of its members sit within 3x the median, median >= 10 pages).
   That is an abridged member sitting beside full ones - the shape that looks fine in a list.

C. A member under 10 KB is already refused by the app lane's stub gate; this script does not duplicate it.

Usage: publish_gate.py <part>.zip [more.zip ...] [--json]
Exit 0 = publishable, 1 = FAIL.
"""
import hashlib, json, os, re, statistics, sys, zipfile


def pdf_pages(b):
    m = re.findall(rb'/Count\s+(\d+)', b)
    if m:
        try:
            c = max(int(x) for x in m)
            if c > 0:
                return c
        except Exception:
            pass
    return b.count(b'/Type /Page') + b.count(b'/Type/Page') - b.count(b'/Type /Pages') - b.count(b'/Type/Pages')


def gate(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    blobs = {n: z.read(n) for n in names}
    sha = {n: hashlib.sha256(b).hexdigest() for n, b in blobs.items()}
    out = {'pack': path, 'fail': [], 'report': []}

    doc = next((n for n in names if n.rstrip('/').endswith('merged_EN.pdf')), None)
    looks_like_part = ('lessons.json' in names) or any(n.startswith('Lessons/') for n in names)
    if doc is None:
        if looks_like_part:
            out['fail'].append({'check': 'A', 'why': 'part pack has no part document merged_EN.pdf'})
        else:
            out['skipped'] = 'not a part pack (no lessons.json, no Lessons/)'
            out['verdict'] = 'skipped'
            return out
    else:
        dupes = [n for n in names if n != doc and n.lower().endswith('.pdf') and sha[n] == sha[doc]]
        if dupes:
            out['fail'].append({'check': 'A', 'why': 'part document is a byte-identical copy of a member',
                                'part_document': doc, 'copied_from': dupes})

    lessons = [n for n in names if n.startswith('Lessons/') and n.lower().endswith('_en.pdf')]
    pages = {n: pdf_pages(blobs[n]) for n in lessons}
    if len(lessons) >= 3:
        vals = list(pages.values())
        med = statistics.median(vals)
        if med >= 10:
            within = sum(1 for p in vals if p >= med / 3)
            if within >= 0.6 * len(vals):
                for n, p in pages.items():
                    if p < med / 3:
                        out['report'].append({'check': 'B', 'member': n, 'pages': p, 'part_median_pages': med})
    out['lessons'] = len(lessons)
    out['part_document_pages'] = pdf_pages(blobs[doc]) if doc else None
    out['verdict'] = 'FAIL' if out['fail'] else 'publishable'
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    targets = []
    for a in args:
        if os.path.isdir(a):
            for root, _, files in os.walk(a):
                targets += [os.path.join(root, f) for f in sorted(files) if f.endswith('.zip')]
        else:
            targets.append(a)
    res = [gate(p) for p in targets]
    fails = [r for r in res if r['fail']]
    reports = [r for r in res if r['report'] and not r['fail']]
    skipped = [r for r in res if r.get('verdict') == 'skipped']
    summary = {'packs_checked': len(res), 'failed': len(fails), 'publishable_with_report': len(reports),
               'publishable': len(res) - len(fails) - len(reports) - len(skipped),
               'skipped_not_a_part_pack': len(skipped),
               'failed_packs': [{'pack': r['pack'], 'why': r['fail']} for r in fails],
               'verdict': 'REFUSE TREE' if fails else 'tree publishable'}
    print(json.dumps({'summary': summary, 'packs': res if len(res) <= 3 else None}, indent=1))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
