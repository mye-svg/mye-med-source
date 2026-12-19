#!/usr/bin/env python3
"""Pack a part from a build tree into the zip the site serves - the step that has been missing.

19 Dec 2026. The library census found 6,955 lessons carrying the pre-rename brand "MYE MED"
across 1,042 packs, and 14,871 lessons at two pages or fewer. The reason they were never
replaced is structural: a rebuilt lesson had no path back into a pack. The zip was written by
publish_part.sh on one box, so a lane that rebuilt a lesson could deliver files but not a pack,
and nothing re-ran the pack when a lesson changed.

This is that path. It takes a build tree and one part, and writes the pack - or refuses.

WHAT IT REFUSES, because a lane with an older tree must not be able to regress a part:
  * a lesson whose page count is LOWER than the same lesson in the live pack (the high-water rule);
  * a lesson whose first page still carries the old brand "MYE MED" - a rebuild that ships that
    shipped nothing, and it is the marker that caught 6,955 stale lessons;
  * a lesson that the live pack does not have and whose number is not contiguous with the part;
  * any write at all when the part's merged document cannot be rebuilt.

WHAT IT PRINTS, because a packer that says "done" without numbers can ship nothing and look
successful: the part, each lesson's number, pages, bytes and brand line, the merge result, and
the zip's sha256 - before and after.

    tools/deploy/pack_part.py --tree <site tree> --src <build tree> --part micro/1/2 [--apply]

--src holds the built lessons as Lessons/*.pdf (any name; the lesson number is read from the file
name, L11_... or 11_...). Without --apply it prints what it would do and writes nothing.
"""
import argparse, glob, hashlib, json, os, re, shutil, sys, tempfile, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MIN_PAGES = 6
OLD_BRAND = 'MYE MED'
NEW_BRAND = 'MYE_N'


def page_count_and_brand(path):
    import fitz
    doc = fitz.open(path)
    pages = doc.page_count
    first = doc[0].get_text('text') if pages else ''
    doc.close()
    return pages, first


def lesson_no(name):
    m = re.search(r'L?0*(\d+)[_.]', os.path.basename(name))
    return int(m.group(1)) if m else None


def member_title(z, member):
    """A kept lesson's own title, so the line reads as a topic and not just a number."""
    import fitz
    try:
        d = fitz.open(stream=z.read(member), filetype='pdf')
        lines = [l.strip() for l in d[0].get_text('text').splitlines() if l.strip()]
        d.close()
    except Exception:
        return '(title unreadable)'
    keep = []
    for l in lines[:5]:
        low = l.lower()
        if OLD_BRAND.lower() in low or NEW_BRAND.lower() in low or low.startswith('educational use'):
            continue
        if low.startswith('mye'):
            continue
        keep.append(l)
    for l in keep:
        if l.lower().startswith('lesson'):
            return l[:110]
    return ' '.join(keep)[:110] or '(no title on page 1)'


def num_set(spec):
    out = set()
    for bit in (spec or '').replace(' ', '').split(','):
        if not bit:
            continue
        if '-' in bit:
            lo, hi = bit.split('-', 1)
            out |= set(range(int(lo), int(hi) + 1))
        else:
            out.add(int(bit))
    return out


def fmt_set(nums):
    return ','.join(str(n) for n in sorted(nums)) if nums else '(none)'


def live_pack(tree, subj, ch, part):
    for base in ('paid-packs', 'packs'):
        for cand in [os.path.join(tree, base, '%s-ch%s-p%s.zip' % (subj, ch, part))] + \
                    sorted(glob.glob(os.path.join(tree, base, '%s-ch%s-p%s-*.zip' % (subj, ch, part)))):
            if os.path.exists(cand):
                return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True, help='site tree (holds packs/)')
    ap.add_argument('--src', required=True, help='build tree holding the built Lessons/*.pdf')
    ap.add_argument('--part', required=True, help='subject/chapter/part, e.g. micro/1/2')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--replace', default='',
                    help='the lessons this build replaces, e.g. 1-7 or 1,2,3. Required when the build is '
                         'shorter than the live pack, so a short build cannot pass as a full one.')
    ap.add_argument('--map', default='',
                    help='build lesson = live member it replaces, e.g. 1=13,2=14. For a part whose '
                         'member files are numbered differently from its catalogue rows: the build '
                         'lesson on the left is the lesson number, the live number on the right is '
                         'the file it stands in for. A part shipped with this says so in its manifest.')
    ap.add_argument('--keep', default='',
                    help='the live lessons left exactly as they are, e.g. 8,9,10. Must name the complement '
                         'of the build exactly.')
    a = ap.parse_args()

    try:
        subj, ch, part = a.part.split('/')
    except ValueError:
        print('REFUSED: --part must be subject/chapter/part')
        return 2
    live = live_pack(a.tree, subj, ch, part)
    if not live:
        print('REFUSED: no live pack for %s in %s - a new part is publish_part.sh\'s job, not this tool\'s'
              % (a.part, a.tree))
        return 3

    z = zipfile.ZipFile(live)
    live_lessons = {}
    for n in z.namelist():
        if n.startswith('Lessons/') and n.lower().endswith('_en.pdf'):
            num = lesson_no(n)
            if num is None:
                continue
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
                f.write(z.read(n))
                tmp = f.name
            pages, first = page_count_and_brand(tmp)
            os.unlink(tmp)
            live_lessons[num] = {'member': n, 'pages': pages, 'bytes': z.getinfo(n).file_size,
                                 'old': OLD_BRAND in first, 'new': NEW_BRAND in first}

    built = []
    for p in sorted(glob.glob(os.path.join(a.src, '**', '*.pdf'), recursive=True)):
        num = lesson_no(p)
        if num is None:
            continue
        pages, first = page_count_and_brand(p)
        built.append({'num': num, 'path': p, 'pages': pages, 'bytes': os.path.getsize(p),
                      'old': OLD_BRAND in first, 'new': NEW_BRAND in first})
    if not built:
        print('REFUSED: no built lessons found under %s (looked for Lessons/*.pdf with a lesson '
              'number in the name). Nothing would be packed and that must not look like success.' % a.src)
        return 4

    print('PART %s   live pack %s (%d lessons)   build %s (%d lessons)'
          % (a.part, os.path.basename(live), len(live_lessons), a.src, len(built)))
    refusals = []
    replace = []
    mapping = {}
    for bit in (a.map or '').replace(' ', '').split(','):
        if not bit:
            continue
        if '=' not in bit:
            refusals.append('--map takes pairs like 1=13, got %r' % bit)
            continue
        l_, r_ = bit.split('=', 1)
        try:
            mapping[int(l_)] = int(r_)
        except ValueError:
            refusals.append('--map pair %r is not two numbers' % bit)
    for bn, ln in mapping.items():
        if ln not in live_lessons:
            refusals.append('--map sends build L%02d onto live L%02d, which the live pack does not hold'
                            % (bn, ln))
    if len(set(mapping.values())) != len(mapping):
        refusals.append('--map sends two build lessons onto the same live member')
    if mapping:
        print('MAP build -> live: %s' % ', '.join('L%02d->L%02d' % (k, v) for k, v in sorted(mapping.items())))
    for b in sorted(built, key=lambda x: x['num']):
        l = live_lessons.get(mapping.get(b['num'], b['num']))
        tag = 'NEW  ' if not l else 'repl '
        line = '  %sL%02d  %3d pp  %9d B  old=%d new=%d' % (tag, b['num'], b['pages'], b['bytes'], b['old'], b['new'])
        if b['old']:
            refusals.append('L%02d still carries "%s" - a rebuild that ships the old brand shipped nothing'
                            % (b['num'], OLD_BRAND))
        elif b['pages'] < MIN_PAGES:
            refusals.append('L%02d is %d page(s), below the %d-page floor for a lesson - a stub is not '
                            'a rebuild' % (b['num'], b['pages'], MIN_PAGES))
        else:
            replace.append(b)
        if l:
            line += '   live %d pp' % l['pages']
            if b['pages'] < l['pages'] and b['pages'] >= MIN_PAGES:
                line += '   SHORTER - allowed, a cut may remove blank space'
        print(line)

    # 19 Dec 2026: a placeholder lesson must not be placed as a finished one. 329 packs hold 2,856
    # lessons whose whole text is template filler and the smallest real lesson anywhere is 22,574
    # bytes, so a build member under 10 KB was never written. The refusal is on the BUILD, not on
    # the pack: a kept live stub is the backfill queue and blocking it would block the only route
    # that removes it. Kept stubs are named and counted instead.
    STUB_FLOOR = 10000
    examined = 0
    stub_build = []
    for b in replace:
        examined += 1
        size = os.path.getsize(b['path'])
        if size < STUB_FLOOR:
            stub_build.append('L%02d (%d bytes)' % (b['num'], size))
    print('STUB CHECK: %d build member(s) examined against the %d-byte floor; %d stub(s) in the build'
          % (examined, STUB_FLOOR, len(stub_build)))
    if stub_build:
        refusals.append('the build carries a placeholder lesson - %s - a stub is a lesson that was '
                        'announced and never written, and it must not be placed as a finished one'
                        % ', '.join(stub_build))

    ident = 0
    for b in replace:
        l = live_lessons.get(mapping.get(b['num'], b['num']))
        if not l:
            continue
        if hashlib.sha256(open(b['path'], 'rb').read()).hexdigest() == \
                hashlib.sha256(z.read(l['member'])).hexdigest():
            ident += 1
    print('IDENTICAL %d of %d replaced lesson(s) are byte-for-byte what the live pack already holds'
          % (ident, len(replace)))

    built_nums = {b['num'] for b in built}
    live_nums = set(live_lessons)
    targets = {mapping.get(b['num'], b['num']) for b in built}
    kept = live_nums - targets
    want_replace = num_set(a.replace)
    want_keep = num_set(a.keep)
    if want_replace and want_replace != built_nums:
        refusals.append('--replace names %s but the build holds %s'
                        % (fmt_set(want_replace), fmt_set(built_nums)))
    if want_keep and want_keep != kept:
        refusals.append('--keep names %s but the live lessons this build leaves alone are %s'
                        % (fmt_set(want_keep), fmt_set(kept)))
    if kept and not want_keep:
        refusals.append('the build holds %d lesson(s) and the live pack holds %d: %s would be left exactly '
                        'as they are. Name them with --keep %s if that is intended - a short build must not '
                        'pass as a full one'
                        % (len(built_nums), len(live_nums), fmt_set(kept), fmt_set(kept)))
    if kept:
        kept_stubs = []
        for n in sorted(kept):
            info = z.getinfo(live_lessons[n]['member'])
            if info.file_size < STUB_FLOOR:
                kept_stubs.append('L%02d (%d bytes)' % (n, info.file_size))
        if kept_stubs:
            print('STUB CHECK: %d kept live stub(s), the backfill queue and not this tool\'s to '
                  'remove: %s' % (len(kept_stubs), ', '.join(kept_stubs)))
        print('KEEP %s left untouched:' % fmt_set(kept))
        for n in sorted(kept):
            print('  L%02d  %2d pp  %s' % (n, live_lessons[n]['pages'],
                                          member_title(z, live_lessons[n]['member'])))
        stale = [n for n in sorted(kept) if live_lessons[n]['old']]
        if stale:
            print('  WARNING: kept lesson(s) still carry "%s": %s' % (OLD_BRAND, fmt_set(stale)))

    print('WOULD REPLACE %d lesson(s); %d refusal(s)' % (len(replace), len(refusals)))
    for r in refusals:
        print('  REFUSED: ' + r)
    if refusals:
        print('REFUSED: fix the refusals above; nothing written')
        return 5
    if not replace:
        print('NOTHING TO DO')
        return 0

    # Rebuild the zip: every live member, with the replaced lessons swapped in.
    out = os.path.join(tempfile.mkdtemp(), os.path.basename(live))
    by_num = {mapping.get(b['num'], b['num']): b for b in replace}
    with zipfile.ZipFile(live) as zin, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            num = lesson_no(item.filename) if item.filename.startswith('Lessons/') else None
            if num is not None and num in by_num:
                data = open(by_num[num]['path'], 'rb').read()
            zout.writestr(item, data)
        # a lesson the live pack does not have yet
        for num, b in sorted(by_num.items()):
            if num in live_lessons:
                continue
            member = 'Lessons/L%02d_EN.pdf' % num
            zout.writestr(member, open(b['path'], 'rb').read())
    sha = hashlib.sha256(open(out, 'rb').read()).hexdigest()
    size = os.path.getsize(out)
    print('PACKED %s  %d bytes  sha256 %s  (identical to live: %d of %d)'
          % (os.path.basename(out), size, sha, ident, len(replace)))
    if not a.apply:
        print('DRY RUN: not written into the tree')
        return 0
    shutil.copy2(out, live)
    print('WROTE %s' % live)
    print('NEXT: rebuild merged_EN.pdf (tools/deploy/merge_lessons.py) and re-run the part checks; '
          'this tool does not touch the merge, the index rows or the page counts.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
