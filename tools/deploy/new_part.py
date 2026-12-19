#!/usr/bin/env python3
"""Create a part that does not exist yet, from a build tree of lesson PDFs.

19 Dec 2026. chest ch3 p2 was the first part this pipeline built from nothing, and it was built
by hand: a loose directory holding merged_EN.pdf, two files in dl/, one shard row. Four pieces,
and any one of them missing leaves a part that looks shipped and is not - no merged document,
lesson links that 404, or a part the catalogue cannot list. The next lane would not remember
all four, so the machine does.

    tools/deploy/new_part.py --tree <site tree> --part chest/3/2 --src <build dir> \
        --part-en "Interstitial Lung Disease and Systemic Disease" [--apply]

WHAT IT WRITES, and prints one line each so a reviewer can check them against the tree:
  1. packs/<subj>/ch<ch>/p<part>/merged_EN.pdf   the part document, the lessons in order
  2. dl/<subj>-ch<ch>-p<part>-L<n>.pdf            one file per lesson, named for its row
  3. the shard row in packs/index/<subj>.json     source_zip null, pages_note "no pack in the tree"
  4. data/dl-map.json is NOT written here: the deploy derives it from the rows (pages_deploy.sh
     runs gen_dl_map.py in the gates stage), and a map written by hand is a map that drifts.

WHAT IT REFUSES:
  * a part that already exists - in the shard, as a pack zip, or as a loose directory. A create
    path that can overwrite a served part is worse than no create path;
  * a subject whose shard does not exist: a new SUBJECT is a different job, not this one;
  * a build directory with no numbered lesson PDFs, or with two files claiming the same number;
  * a lesson whose first page still carries the old brand "MYE MED";
  * --part-en missing: the part's own title is a decision, and guessing it from the first
    lesson's heading makes a part named after one of its lessons.

Without --apply every step is rehearsed and nothing is written.
"""
import argparse, glob, hashlib, json, os, re, shutil, sys

OLD_BRAND = 'MYE MED'
NEW_BRAND = 'MYE_N'


def lesson_no(path):
    m = re.search(r'L?0*(\d+)[_.]', os.path.basename(path))
    return int(m.group(1)) if m else None


def read_pdf(path):
    import fitz
    doc = fitz.open(path)
    pages = doc.page_count
    lines = [l.strip() for l in doc[0].get_text('text').splitlines() if l.strip()] if pages else []
    words = sum(len(p.get_text('text').split()) for p in doc)
    doc.close()
    return pages, lines, words


def title_from(lines):
    """A lesson's title from its own page 1: the block above the '12 parts · ...' strapline."""
    out = []
    for l in lines[2:]:
        if re.match(r'^\d+\s+(parts|sections)\b', l):
            break
        if OLD_BRAND in l or NEW_BRAND in l or l.lower().startswith('educational use'):
            continue
        out.append(l)
    t = ' '.join(out).strip()
    # a title that wrapped mid-word comes back as "disease- associated"; join it, the way the
    # catalogue reads it. Only across a hyphen - never across a plain space.
    t = t.replace('- ', '-')
    return ' '.join(t.split())


def main():
    ap = argparse.ArgumentParser(description='create a new part from a build tree')
    ap.add_argument('--tree', required=True, help='site tree (holds packs/, dl/)')
    ap.add_argument('--part', required=True, help='subject/chapter/part, e.g. chest/3/2')
    ap.add_argument('--src', required=True, help='build dir holding the lesson PDFs')
    ap.add_argument('--part-en', required=True, help="the part's own title, as the catalogue shows it")
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    bits = a.part.split('/')
    if len(bits) != 3 or not all(bits):
        print('REFUSED: --part must be subject/chapter/part, got %r' % a.part)
        return 2
    subj, ch, part = bits
    tree = os.path.abspath(a.tree)
    shard_p = os.path.join(tree, 'packs', 'index', '%s.json' % subj)
    loose = os.path.join(tree, 'packs', subj, 'ch%s' % ch, 'p%s' % part)
    zips = [os.path.join(tree, b, '%s-ch%s-p%s%s' % (subj, ch, part, s))
            for b in ('packs', 'paid-packs') for s in ('.zip',)]

    # 1. refuse to touch a part that exists in any of the three shapes it can exist in
    if not os.path.isfile(shard_p):
        print('REFUSED: no shard at %s - a new SUBJECT is not this tool\'s job' % shard_p)
        return 3
    shard = json.load(open(shard_p, encoding='utf-8'))
    existing_row = (shard.get('chapters', {}).get(str(ch), {}).get('parts', {}).get(str(part)))
    if existing_row:
        print('REFUSED: %s/%s/%s already has a shard row (%d lesson row(s), %s pages). '
              'Replacing a part is ship_part.py\'s job, not creating one.'
              % (subj, ch, part, len(existing_row.get('lessons') or []), existing_row.get('pages')))
        return 4
    if os.path.isdir(loose):
        print('REFUSED: %s already exists on disk. A create path that can overwrite a served part is '
              'worse than no create path.' % loose)
        return 4
    for z in zips:
        if os.path.exists(z):
            print('REFUSED: a pack already exists at %s' % z)
            return 4

    # 2. the lessons, numbered from their own names, never from their order
    built = []
    seen = {}
    for p in sorted(glob.glob(os.path.join(a.src, '**', '*.pdf'), recursive=True)):
        n = lesson_no(p)
        if n is None:
            continue
        if n in seen:
            print('REFUSED: L%d appears twice: %s and %s' % (n, seen[n], p))
            return 5
        seen[n] = p
        pages, lines, words = read_pdf(p)
        if OLD_BRAND in ' '.join(lines):
            print('REFUSED: L%d still carries "%s" - a rebuild that ships the old brand shipped nothing'
                  % (n, OLD_BRAND))
            return 6
        built.append({'n': n, 'path': p, 'pages': pages, 'bytes': os.path.getsize(p),
                      'words': words, 'title': title_from(lines)})
    if not built:
        print('REFUSED: no numbered lesson PDFs under %s. A part with no lessons must not look created.'
              % a.src)
        return 7
    built.sort(key=lambda x: x['n'])
    nums = [b['n'] for b in built]
    if nums != list(range(1, len(nums) + 1)):
        print('REFUSED: lesson numbers are %s - a part numbers its lessons from 1 with no gaps, and a '
              'gap here means a lesson is missing rather than absent.' % ','.join(map(str, nums)))
        return 8

    total_pages = sum(b['pages'] for b in built)
    print('NEW PART %s   %s' % (a.part, a.part_en))
    print('  lessons : %d  (%d pages total)' % (len(built), total_pages))
    for b in built:
        print('    L%-2d %3d pp  %9d B  %s' % (b['n'], b['pages'], b['bytes'], b['title'][:78]))

    # 3. the four pieces
    dl_names = {}
    for b in built:
        dl_names[b['n']] = '%s-ch%s-p%s-L%d.pdf' % (subj, ch, part, b['n'])
    merged_name = os.path.join(loose, 'merged_EN.pdf')
    print('  writes :')
    print('    dl      %s' % ', '.join(os.path.join('dl', v) for v in dl_names.values()))
    print('    merged  %s' % os.path.relpath(merged_name, tree))
    print('    shard   packs/index/%s.json  chapters.%s.parts.%s  (source_zip null)' % (subj, ch, part))
    print('    map     derived from this row by gen_dl_map.py in the deploy gates stage, not written here')

    if not a.apply:
        print('\nREHEARSAL: nothing written. Re-run with --apply.')
        return 0

    os.makedirs(loose, exist_ok=True)
    import fitz
    out = fitz.open()
    rows = []
    for b in built:
        dst = os.path.join(tree, 'dl', dl_names[b['n']])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(b['path'], dst)
        d = fitz.open(dst)
        out.insert_pdf(d)
        rows.append({'n': b['n'], 'title_en': b['title'], 'title_ar': '',
                     'en': '/dl/' + dl_names[b['n']], 'ar': '',
                     'words_en': b['words'], 'pages': b['pages'], 'bytes': os.path.getsize(dst)})
    out.save(merged_name)
    merged_pages = out.page_count
    out.close()

    shard.setdefault('chapters', {}).setdefault(str(ch), {}).setdefault('parts', {})[str(part)] = {
        'part_en': a.part_en,
        'source_zip': None,
        'lessons': rows,
        'title_provenance': 'new_part',
        'pages': merged_pages,
        'pages_note': 'no pack in the tree',
    }
    json.dump(shard, open(shard_p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    print('\nWRITTEN:')
    for b in built:
        dst = os.path.join(tree, 'dl', dl_names[b['n']])
        print('  %-46s %9d B  sha256 %s' % (os.path.relpath(dst, tree), os.path.getsize(dst),
                                            hashlib.sha256(open(dst, 'rb').read()).hexdigest()[:16]))
    print('  %-46s %9d B  %d pages' % (os.path.relpath(merged_name, tree),
                                       os.path.getsize(merged_name), merged_pages))
    print('  %-46s %d row(s), part pages %d' % ('packs/index/%s.json' % subj, len(rows), merged_pages))
    print('\nNEXT: deploy through publish.sh. The gates stage derives data/dl-map.json from these rows, '
          'so the part is unreachable until that runs - probe the lesson URLs, not the merged document.')
    print('CREATED %s' % a.part)
    return 0


if __name__ == '__main__':
    sys.exit(main())
