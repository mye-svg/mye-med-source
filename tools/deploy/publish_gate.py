#!/usr/bin/env python3
"""Publish gate for one part pack, or a whole tree of them.

The question it answers: does the part document actually contain the lessons?

A. FAIL  the part document (merged_EN.pdf) is byte-identical to a LESSON member (a file under Lessons/ or
         named L<digits>...). A part document that is one lesson is not a part document.
         An alias is NOT a failure: merged_EN.pdf and 1_Explanation_EN.pdf being the same bytes under two
         names says nothing about whether the part document is a concatenation, and must not be counted.

B. FAIL  the part document's page count is below two-thirds of the sum of its lesson members' pages.
         That is abridgement: a part document that is materially shorter than the lessons it should contain.

C. REPORT (does not fail) anything between two-thirds and the full sum, and any lesson member under a third
         of the part's median pages where the part is otherwise consistent - a short member beside full ones.

D. A member under 10 KB is already refused by the app lane's stub gate; this script does not duplicate it.

Usage: publish_gate.py <pack.zip|dir> [more...] [--json]
Exit 0 = publishable, 1 = FAIL.
"""
import hashlib, json, os, re, statistics, sys, zipfile

ALIASES = {'merged_en.pdf', 'merged_ar_en.pdf', '1_explanation_en.pdf', '2_explanation_en.pdf',
           '2_explanation_ar.pdf', '1_explanation_ar.pdf'}
LESSON_RE = re.compile(r'(^|/)l\d+', re.I)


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


def is_lesson(name):
    base = name.rsplit('/', 1)[-1].lower()
    if base in ALIASES:
        return False
    if not base.endswith('.pdf'):
        return False
    if re.search(r'(^|/)(lessons|perlesson)/', name, re.I):
        return True
    return bool(LESSON_RE.match(base))


def lesson_set(names):
    """Lesson members the EN part document is built from: every lesson that is not the AR counterpart."""
    lessons = [n for n in names if is_lesson(n)]
    non_ar = [n for n in lessons if not re.search(r'(_ar|[-_ ]ar)\.pdf$', n, re.I)]
    return non_ar or lessons


def gate(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    blobs = {n: z.read(n) for n in names}
    sha = {n: hashlib.sha256(b).hexdigest() for n, b in blobs.items()}
    out = {'pack': path, 'fail': [], 'report': []}

    doc = next((n for n in names if n.rstrip('/').endswith('merged_EN.pdf')), None)
    if doc is None:
        if ('lessons.json' in names) or any(n.startswith('Lessons/') for n in names):
            out['fail'].append({'check': 'A', 'why': 'part pack has no part document merged_EN.pdf'})
            out['verdict'] = 'FAIL'
            return out
        else:
            out['skipped'] = 'not a part pack (no lessons.json, no Lessons/)'
            out['verdict'] = 'skipped'
            return out

    lessons = lesson_set(names)
    doc_pages = pdf_pages(blobs[doc])
    lesson_pages = {n: pdf_pages(blobs[n]) for n in lessons}
    out['lessons'] = len(lessons)
    out['part_document_pages'] = doc_pages
    out['lesson_pages_total'] = sum(lesson_pages.values())

    # A: part document is a lesson wearing the part's name (aliases excluded by is_lesson)
    copies = [n for n in lessons if sha[n] == sha[doc]]
    # a single-lesson part's document IS that lesson by construction; that is not a copy, it is arithmetic
    if copies and len(lessons) > 1:
        out['fail'].append({'check': 'A', 'why': 'part document is byte-identical to a lesson member',
                            'part_document': doc, 'copied_from': copies})

    # B: abridgement
    if lesson_pages and doc_pages < (2.0 / 3.0) * sum(lesson_pages.values()):
        out['fail'].append({'check': 'B', 'why': 'part document is abridged',
                            'part_document_pages': doc_pages,
                            'lesson_pages_total': sum(lesson_pages.values()),
                            'ratio': round(doc_pages / sum(lesson_pages.values()), 3)})
    elif lesson_pages and doc_pages < sum(lesson_pages.values()):
        out['report'].append({'check': 'B', 'why': 'part document slightly shorter than its lessons',
                              'part_document_pages': doc_pages,
                              'lesson_pages_total': sum(lesson_pages.values()),
                              'ratio': round(doc_pages / sum(lesson_pages.values()), 3)})

    # C: a short lesson beside consistent ones
    vals = list(lesson_pages.values())
    if len(vals) >= 3:
        med = statistics.median(vals)
        if med >= 10 and sum(1 for p in vals if p >= med / 3) >= 0.6 * len(vals):
            for n, p in lesson_pages.items():
                if p < med / 3:
                    out['report'].append({'check': 'C', 'member': n, 'pages': p, 'part_median_pages': med})

    out['verdict'] = 'FAIL' if out['fail'] else ('publishable with report' if out['report'] else 'publishable')
    return out


def main():
    # 19 Dec 2026, app lane: tonight's tree is the reference. The packs that already carry an
    # abridged part document or none at all are known debt and are on the rebuild queue; a door that
    # refuses them refuses every deploy for work already scheduled, which is how a gate teaches a
    # lane to work around it. --baseline names them by pack filename: a baseline failure is reported
    # and does not refuse, a pack outside the baseline that fails does. Growth is still stopped.
    baseline = None
    for i, a in enumerate(sys.argv[1:]):
        if a == '--baseline':
            try:
                _b = json.load(open(sys.argv[i + 2]))
                baseline = set(_b)
            except Exception as e:
                print('publish_gate: --baseline could not be read (%s); refusing rather than guessing' % e)
                return 2
    args = [a for a in sys.argv[1:] if not a.startswith('--') and not a.endswith('.json')]
    targets = []
    prev_skipped = False
    for a in args:
        if os.path.isdir(a):
            for root, _, files in os.walk(a):
                # 19 Dec 2026: packs/_prev-<date>/ holds a PREVIOUS deployment's copies. They are not
                # live packs, and keying the baseline by filename made an old copy of int-med ch1 p1
                # trip the ratchet for the live one that passes. They are skipped and counted, not
                # judged - whether they belong in a deploy tree at all is a separate question.
                if os.sep + '_prev' in root:
                    prev_skipped = True
                    continue
                targets += [os.path.join(root, f) for f in sorted(files) if f.endswith('.zip')]
        else:
            targets.append(a)
    res = [gate(p) for p in targets]
    known = []
    ratchet = []
    if baseline is not None:
        def bkey(path):
            q = path.replace('\\', '/')
            i = q.find('packs/')
            return q[i + 6:] if i >= 0 else q
        known = [r for r in res if r['fail'] and bkey(r['pack']) in baseline]
        # THE RATCHET (19 Dec, from main): the baseline may only shrink. A baselined pack that now
        # PASSES refuses the deploy until its name is removed - otherwise the list becomes a standing
        # permission nobody revisits, and in three months nobody knows which entries are still true.
        ratchet = [{'pack': r['pack'],
                    'fail': [{'check': 'RATCHET',
                              'why': 'baselined pack now PASSES - remove it from publish_gate_baseline.json'}]}
                   for r in res if not r['fail'] and r.get('verdict') != 'skipped'
                   and bkey(r['pack']) in baseline]
        res = [r for r in res if r not in known]
    fails = [r for r in res if r['fail']] + ratchet
    reports = [r for r in res if r['report'] and not r['fail']]
    skipped = [r for r in res if r.get('verdict') == 'skipped']
    summary = {
        'known_from_baseline': len(known),
        'prev_dirs_skipped': prev_skipped,
        'packs_checked': len(res),
        'refused_lesson_copy': sum(1 for r in fails if any(f['check'] == 'A' for f in r['fail'])),
        'refused_abridged': sum(1 for r in fails if any(f['check'] == 'B' for f in r['fail'])),
        'refused_total': len(fails),
        'publishable_with_report': len(reports),
        'publishable': len(res) - len(fails) - len(reports) - len(skipped),
        'skipped_not_a_part_pack': len(skipped),
        'failed_packs': [{'pack': r['pack'], 'why': r['fail']} for r in fails],
        'baseline_entries_now_passing': len(ratchet),
        'verdict': 'REFUSE TREE' if fails else 'tree publishable',
    }
    print(json.dumps({'summary': summary, 'packs': res if len(res) <= 3 else None}, indent=1))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
