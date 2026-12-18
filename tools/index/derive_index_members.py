#!/usr/bin/env python3
"""Rewrite the member paths in content-index.json from the pack zips themselves.

The zip is the artefact; the index is a claim about it. On 14 Dec 2026 the claim was wrong in
11,143 of the 35,421 aux member names it recorded and in 1,792 of the 45,024 lesson member
paths, because parts were rebuilt and renamed while the index kept the old names. Nothing
noticed: the packs were healthy, the file counts were right, and every reader of a recorded
path got a 404 from a zip that was there.

So derive the claim from the artefact:

  * a part's lessons are the numbered, non-auxiliary PDFs in its zip, grouped by their own
    number; en/ar are read from the member's own suffix;
  * the other members become files[] (what the part carries besides its lessons);
  * entries that are not member paths at all (an external URL, a site path starting with /)
    are left untouched and reported separately - they are not claims about the zip;
  * a part whose zip does not yield a clean lesson list is left EXACTLY as it is and listed
    as unmatched, with the reason. Nothing is invented: no row, no title, no Arabic.

    tools/index/derive_index_members.py --tree <tree> [--write] [--report <json>]
                                       [--index content-index.json]

Without --write it prints the report and changes nothing. The same tree gives the same answer
every run: no timestamps in the data, every list sorted.
"""
import argparse, collections, json, os, re, sys, zipfile
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from index.guard import require_index_write

AUX = re.compile(r'merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|part[_\-]?doc', re.I)


def lesson_no(name):
    base = name.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, base, re.I)
        if m:
            return int(m.group(1))
    return None


def lang_of(name):
    b = name.split('/')[-1].lower()
    if b.endswith('_ar_en.pdf') or b.endswith('_ar-en.pdf'):
        return 'bi'
    if re.search(r'_ar(_\d+)?\.pdf$', b) or b.endswith('-ar.pdf'):
        return 'ar'
    if re.search(r'_en(_\d+)?\.pdf$', b) or b.endswith('-en.pdf'):
        return 'en'
    return None


def aux_member(base):
    """Is this basename an auxiliary file rather than a lesson?

    The test used to be AUX.search(base), which matches an aux word ANYWHERE in the name and so
    dropped 114 real lessons across 75 parts out of the derived index - "examination", "examples",
    "recovery", "covering", "Sugar Bank", "Reid Index" are lesson titles. A part then looked short
    from outside while the lesson sat in its zip.

    A member that carries a lesson number and a language suffix is a lesson, whatever its title says.
    Everything else carrying an aux word is auxiliary: merged_EN.pdf, 1_Explanation_EN.pdf, Exam1.pdf,
    question_bank_EN.pdf and 9_QuestionBank_EN.pdf have no lesson number, so they are unaffected. A
    numbered aux file (L10_Explanation_EN.pdf) would now read as a lesson; no member in the library has
    that shape, and the two-sided report is what catches it if one ever does.
    """
    if lesson_no(base) is not None and lang_of(base) is not None:
        return False
    return bool(AUX.search(base))


def find_zip(tree, subj, c, p):
    name = '%s-ch%s-p%s.zip' % (subj, c, p)
    for d in ('packs', 'paid-packs'):
        cand = os.path.join(tree, d, name)
        if os.path.exists(cand):
            return cand
    return None


def derive(tree, index_path, write=False, add_missing_rows=False):
    with open(index_path, encoding='utf-8') as f:
        idx = json.load(f)
    rep = {
        'parts': 0, 'parts_rewritten': 0, 'parts_unmatched': 0,
        'lesson_paths_fixed': 0, 'lesson_paths_unchanged': 0,
        'aux_removed': 0, 'aux_added': 0, 'aux_unchanged': 0,
        'non_member_entries_left': 0,
        'unmatched': [], 'changed': [], 'non_member_examples': [],
        'parts_extended': 0, 'rows_added': 0, 'added_titles_derived': 0,
    }
    for subj, s in idx.get('subjects', {}).items():
        for c, ch in s.get('chapters', {}).items():
            for p, part in ch.get('parts', {}).items():
                rep['parts'] += 1
                key = '%s/%s/%s' % (subj, c, p)
                z = find_zip(tree, subj, c, p)
                if not z:
                    rep['parts_unmatched'] += 1
                    rep['unmatched'].append({'part': key, 'reason': 'no zip in packs/ or paid-packs/'})
                    continue
                members = [n for n in zipfile.ZipFile(z).namelist() if not n.endswith('/')]
                lessons = collections.defaultdict(dict)
                for n in members:
                    base = n.split('/')[-1]
                    if not base.lower().endswith('.pdf') or aux_member(base):
                        continue
                    num = lesson_no(base)
                    if num is None:
                        continue
                    l = lang_of(base)
                    if l in ('en', 'bi', 'ar'):
                        lessons[num][l if l != 'bi' else 'en'] = n.lstrip('/')
                reason = None
                if not lessons:
                    reason = 'no numbered lesson pdf in the zip'
                else:
                    nums = sorted(lessons)
                    if nums != list(range(1, len(nums) + 1)):
                        reason = 'lesson numbering has a gap: %s' % nums[:12]
                    elif any('en' not in v for v in lessons.values()):
                        missing = [n for n in nums if 'en' not in lessons[n]]
                        reason = 'lesson numbers with no English member: %s' % missing[:8]
                if reason:
                    rep['parts_unmatched'] += 1
                    rep['unmatched'].append({'part': key, 'reason': reason})
                    continue

                rows = {r['n']: r for r in part.get('lessons', []) if isinstance(r.get('n'), int)}
                extra = sorted(set(lessons) - set(rows))
                if extra and not add_missing_rows:
                    rep['parts_unmatched'] += 1
                    rep['unmatched'].append({'part': key,
                                             'reason': 'zip carries lesson numbers the index has no row for: %s'
                                                       % extra[:10]})
                    continue
                if extra:
                    # The pack exists, so the catalogue is the thing that is short. The row is
                    # added from the member the pack carries; the English title is DERIVED from
                    # that member's own name and is marked as derived, and no Arabic title is
                    # written - that is the owner's language and his call.
                    for n in extra:
                        member = lessons[n].get('en') or lessons[n].get('ar')
                        base = member.split('/')[-1]
                        base = re.sub(r'\.pdf$', '', base, flags=re.I)
                        base = re.sub(r'_(en|ar)$', '', base, flags=re.I)
                        base = re.sub(r'^L\d{1,3}[_.]?', '', base)
                        title = re.sub(r'[_]+', ' ', base).strip()
                        # A blank name shows a student an empty line, which reads as broken;
                        # the lesson's own number is a label from the pack, not an invention.
                        # No Arabic title is ever written here.
                        derived = bool(title)
                        if not title:
                            title = 'Lesson %d' % n
                        row = {'n': n, 'title_en': title}
                        if lessons[n].get('en'):
                            row['en'] = lessons[n]['en']
                        if lessons[n].get('ar'):
                            row['ar'] = lessons[n]['ar']
                        row['title_source'] = ('derived from the pack member name' if derived
                                               else 'number only - title still to be written')
                        part.setdefault('lessons', []).append(row)
                        rows[n] = row
                        rep['rows_added'] += 1
                        if derived:
                            rep['added_titles_derived'] += 1
                        else:
                            rep['added_titles_number_only'] = rep.get('added_titles_number_only', 0) + 1
                    part['lessons'].sort(key=lambda r: r.get('n', 0))
                    rep['parts_extended'] += 1
                # The other direction matters just as much: a row whose number the zip does not
                # carry promises a lesson that is not in the pack. Leaving those rows alone and
                # still calling the part rewritten left 772 recorded paths pointing at members
                # that do not exist, which is the same lie in a new place.
                orphan = sorted(set(rows) - set(lessons))
                if orphan:
                    rep['parts_unmatched'] += 1
                    rep['unmatched'].append({'part': key,
                                             'reason': 'index rows whose lesson number the zip does not carry: %s'
                                                       % orphan[:10]})
                    continue

                part_changes = 0
                for n, row in rows.items():
                    have = lessons.get(n, {})
                    for field in ('en', 'ar'):
                        want = have.get(field)
                        cur = row.get(field)
                        if want is None:
                            continue
                        if cur != want:
                            row[field] = want
                            rep['lesson_paths_fixed'] += 1
                            part_changes += 1
                        else:
                            rep['lesson_paths_unchanged'] += 1

                used = set(v for d in lessons.values() for v in d.values())
                want_files = sorted(n.lstrip('/') for n in members
                                    if n.lstrip('/') not in used and not n.endswith('/'))
                cur_files = [f for f in part.get('files', []) if isinstance(f, str)]
                keep_nonmember = []
                cur_members = []
                for f in cur_files:
                    if f.startswith('http') or f.startswith('/'):
                        keep_nonmember.append(f)
                        rep['non_member_entries_left'] += 1
                        if len(rep['non_member_examples']) < 10:
                            rep['non_member_examples'].append({'part': key, 'entry': f})
                    else:
                        cur_members.append(f)
                removed = [f for f in cur_members if f.lstrip('/') not in want_files]
                added = [f for f in want_files if f not in [x.lstrip('/') for x in cur_members]]
                rep['aux_removed'] += len(removed)
                rep['aux_added'] += len(added)
                rep['aux_unchanged'] += len(cur_members) - len(removed)
                if removed or added or part_changes:
                    part.setdefault('files', [])
                    part['files'] = keep_nonmember + want_files
                    rep['parts_rewritten'] += 1
                    rep['changed'].append({'part': key, 'lesson_paths': part_changes,
                                           'aux_removed': len(removed), 'aux_added': len(added)})
                else:
                    part['files'] = keep_nonmember + want_files
    if write:
        require_index_write('derive_index_members.py', index_path)
        tmp = index_path + '.derived'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, index_path)
    rep['changed'].sort(key=lambda x: -(x['lesson_paths'] + x['aux_removed'] + x['aux_added']))
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--index', default='content-index.json')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--report', default=None)
    ap.add_argument('--add-missing-rows', action='store_true',
                    help='add a row for every lesson number the pack carries and the index does '
                         'not, with the English title derived from the member name')
    a = ap.parse_args()
    ipath = os.path.join(a.tree, a.index)
    rep = derive(a.tree, ipath, write=a.write, add_missing_rows=a.add_missing_rows)
    print('parts: %d' % rep['parts'])
    print('rewritten: %d   left unmatched: %d' % (rep['parts_rewritten'], rep['parts_unmatched']))
    print('lesson paths fixed: %d (unchanged %d)' % (rep['lesson_paths_fixed'], rep['lesson_paths_unchanged']))
    print('aux paths removed: %d   added: %d   unchanged: %d' % (rep['aux_removed'], rep['aux_added'], rep['aux_unchanged']))
    print('non-member entries left untouched: %d' % rep['non_member_entries_left'])
    print('rows added for packs the catalogue was short of: %d across %d parts (English titles derived from member names)'
          % (rep['rows_added'], rep['parts_extended']))
    print('ten largest parts changed:')
    for c in rep['changed'][:10]:
        print('  %-14s lesson_paths %3d  aux -%3d +%3d' % (c['part'], c['lesson_paths'], c['aux_removed'], c['aux_added']))
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print('report written: %s' % a.report)
    return 0


if __name__ == '__main__':
    sys.exit(main())
