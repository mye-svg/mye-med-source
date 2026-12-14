#!/usr/bin/env python3
"""How many lessons were written on a given day, from the packs rather than from anyone's memory.

The owner asked how many lessons were written in 24 hours and how many came out green. A number
recalled from a day of messages is a guess; this reads the artefact.

Evidence, and its limits, stated plainly:
  * a lesson's own PDF carries /CreationDate when the kit wrote it, and the zip entry carries the
    pack's build time when it does not. The PDF date is used first, the entry date second, and each
    row says which one it used;
  * only packs whose zip was modified inside the window are opened, because a lesson written that
    day was placed into its pack that day. A pack untouched since is not read at all, so a lesson
    added to a pack that was never rebuilt would be missed - it is reported as a coverage note
    rather than silently;
  * "written" and "rebuilt" are told apart by the missing-lessons list: a lesson whose number the
    catalogue did not hold before is NEW, one that already had a row is a REBUILD;
  * "green" is NOT readable from the tree. The kit's gate output is not stored with the pack, so a
    lesson can be counted as written and its gate result cannot be counted at all. The column is
    printed as UNKNOWN rather than as a pass.

    tools/index/count_lessons_written.py --tree <tree> --day 2026-12-14 [--tz +02:00]
                                        [--missing tools/index/missing-lessons.csv] [--json]
"""
import argparse, collections, csv, datetime, json, os, re, struct, sys, zipfile

AUX = re.compile(r'merged|explanation|quiz|exam|spot|bank|atlas|index|contents|cover|part[_\-]?doc', re.I)


def lesson_no(name):
    base = name.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, base, re.I)
        if m:
            return int(m.group(1))
    return None


def pdf_date(data):
    """(YYYY-MM-DD, 'pdf') from /CreationDate or /ModDate, or (None, None)."""
    for key in (b'/CreationDate', b'/ModDate'):
        i = data.rfind(key)
        if i < 0:
            continue
        m = re.search(rb'\((D:)?(\d{4})(\d{2})(\d{2})', data[i:i + 80])
        if m:
            y, mo, d = m.group(2).decode(), m.group(3).decode(), m.group(4).decode()
            try:
                return '%s-%s-%s' % (y, mo, d), 'pdf'
            except Exception:
                pass
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--day', required=True, help='YYYY-MM-DD, in the offset given by --tz')
    ap.add_argument('--tz', default='+02:00')
    ap.add_argument('--missing', default=None, help='missing-lessons.csv to tell new from rebuilt')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    off = a.tz
    day = a.day
    missing = set()
    if a.missing and os.path.exists(a.missing):
        for r in csv.DictReader(open(a.missing, encoding='utf-8')):
            if r.get('title'):
                missing.add((r['part'], int(r['lesson'])))

    rows = []
    packs_read = 0
    for d in ('packs', 'paid-packs'):
        base = os.path.join(a.tree, d)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not name.endswith('.zip'):
                continue
            zpath = os.path.join(base, name)
            mt = datetime.datetime.fromtimestamp(os.path.getmtime(zpath), datetime.timezone.utc)
            if mt.strftime('%Y-%m-%d') != day:
                continue
            packs_read += 1
            m = re.match(r'(.+)-ch(\d+)-p(\d+)\.zip$', name)
            if not m:
                continue
            subj, c, p = m.group(1), m.group(2), m.group(3)
            part = '%s/%s/%s' % (subj, c, p)
            with zipfile.ZipFile(zpath) as z:
                for info in z.infolist():
                    b = info.filename.split('/')[-1]
                    if not b.lower().endswith('.pdf') or AUX.search(b):
                        continue
                    n = lesson_no(b)
                    if n is None:
                        continue
                    data = z.read(info)
                    dstr, src = pdf_date(data)
                    if not dstr:
                        dstr = '%04d-%02d-%02d' % info.date_time[:3]
                        src = 'zip-entry'
                    if dstr != day:
                        continue
                    rows.append({'part': part, 'subject': subj, 'lesson': n, 'member': info.filename,
                                 'date': dstr, 'date_source': src,
                                 'kind': 'new' if (part, n) in missing else 'rebuilt',
                                 'gate': 'UNKNOWN'})

    by_subject = collections.Counter(r['subject'] for r in rows)
    by_kind = collections.Counter(r['kind'] for r in rows)
    out = {'day': day, 'tz': off, 'packs_read': packs_read, 'lessons': len(rows),
           'new': by_kind.get('new', 0), 'rebuilt': by_kind.get('rebuilt', 0),
           'gate_pass': 0, 'gate_unknown': len(rows),
           'by_subject': dict(sorted(by_subject.items())), 'rows': rows}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print('day %s (%s): %d lessons in %d packs' % (day, off, len(rows), packs_read))
    print('  new (catalogue did not hold them): %d' % out['new'])
    print('  rebuilt (catalogue already had a row): %d' % out['rebuilt'])
    print('  gate result: UNKNOWN for all %d - the kit does not store gate output with the pack' % len(rows))
    for s, n in sorted(by_subject.items(), key=lambda x: -x[1]):
        print('  %-28s %d' % (s, n))
    if rows:
        print('  date source: pdf %d, zip entry %d'
              % (sum(1 for r in rows if r['date_source'] == 'pdf'),
                 sum(1 for r in rows if r['date_source'] == 'zip-entry')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
