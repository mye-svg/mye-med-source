#!/usr/bin/env python3
"""Check every numbered file in a window list against the part it will land in.

A file name carries numbers that look like identities: chest-ch5-p3-05 is position 5 of a part whose
members are numbered L13 to L18, so "05" is an index and not a member. Writing it to member 5 would
put a lesson beside the numbering or over the wrong file.

For each file this reports one of:
  REPLACE member N     the number is a member of that pack, so the bytes replace it in place
  ADD member N         the number is not a member, and it is outside the pack's member range
  POSITION -> member N the number is not a member but it is a position inside the pack's range, so
                       the file is named by index and the real member is different - check before writing
  NO PACK              no pack for that subject/chapter/part

    tools/deploy/check_window_placement.py --doc docs/window-content-20261214.md --tree /tmp/msk22
"""
import argparse, os, re, sys, zipfile

SUBJ = {'path': 'pat', 'clin': 'pgclinicalpathology', 'pgclin': 'pgclinicalpathology',
        'chest': 'pgchest', 'fami': 'pgfamilymedicine',
        # the paediatrics lane names its files paed-*, the site's subject key is peds
        'paed': 'peds', 'paeds': 'peds'}
NAME = re.compile(r'([a-z]+)-ch(\d+)-p(\d+)-L(\d+)|([a-z]+)-ch(\d+)-p(\d+)-(\d+)|([a-z]+)-ch(\d+)-L(\d+)', re.I)


def lesson_no(n):
    b = n.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, b, re.I)
        if m:
            return int(m.group(1))
    return None


def pack_for(tree, subj, ch, part):
    for cand in ('packs/%s-ch%s-p%s.zip' % (subj, ch, part),
                 'paid-packs/%s-ch%s-p%s.zip' % (subj, ch, part)):
        p = os.path.join(tree, cand)
        if os.path.exists(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc', required=True)
    ap.add_argument('--tree', required=True)
    a = ap.parse_args()
    seen = []
    for line in open(a.doc, encoding='utf-8'):
        if not line.strip().startswith('|') or 'WITHDRAWN' in line:
            continue
        first = line.strip().strip('|').split('|')[0]
        m = re.search(r'([A-Za-z0-9._\-]+\.pdf)', first)
        if not m:
            continue
        f = m.group(1)
        if f.startswith('MYE-'):      # a book chapter or a notes file, not a pack member
            continue
        if f not in seen:
            seen.append(f)
    rows = []
    for f in seen:
        m = NAME.match(f)
        if not m:
            rows.append((f, 'UNPARSED', '', '')); continue
        g = m.groups()
        if g[0]:
            subj, ch, part, num = g[0], g[1], g[2], int(g[3])
        elif g[4]:
            subj, ch, part, num = g[4], g[5], g[6], int(g[7])
        else:
            subj, ch, part, num = g[8], g[9], None, int(g[10])
        s = SUBJ.get(subj, subj)
        if part is None:
            # A chapter-level name carries no part. The part is the pack that already holds that lesson
            # number, which is how the placer resolves it: pgsurg-ch1-L3 lands on the pack whose members
            # include 3. Reporting CHAPTER-LEVEL as a fault when the resolution is deterministic made the
            # gate red on a list the placer could place.
            found = None
            for d in ('packs', 'paid-packs'):
                base = os.path.join(a.tree, d)
                if not os.path.isdir(base):
                    continue
                for n in sorted(os.listdir(base)):
                    if not (n.startswith('%s-ch%s-p' % (s, ch)) and n.endswith('.zip')):
                        continue
                    zp = os.path.join(base, n)
                    with zipfile.ZipFile(zp) as z:
                        nums = sorted({x for x in (lesson_no(m) for m in z.namelist()
                                                   if m.lower().endswith('.pdf')) if x})
                    if num in nums:
                        found = (zp, nums)
                        break
                if found:
                    break
            if found:
                rows.append((f, 'RESOLVED member %d' % num, os.path.basename(found[0]),
                             'members %s' % found[1]))
            else:
                rows.append((f, 'CHAPTER-LEVEL', s, 'no pack in this chapter holds L%d' % num))
            continue
        zp = pack_for(a.tree, s, ch, part)
        if not zp:
            rows.append((f, 'NO PACK', s, '%s/%s/%s' % (s, ch, part))); continue
        with zipfile.ZipFile(zp) as z:
            nums = sorted({n for n in (lesson_no(x) for x in z.namelist() if x.lower().endswith('.pdf')) if n})
        if num in nums:
            rows.append((f, 'REPLACE member %d' % num, os.path.basename(zp), 'members %s' % nums))
        elif nums and 1 <= num <= len(nums):
            # Not a member, but a valid position in this part: the name is an index, and the member
            # that position points at is a different number. pguro ch1 p11 holds L3 to L8 for its six
            # rows, so a file called L1 is position 1 and belongs on member L3.
            rows.append((f, 'POSITION -> member %d' % nums[num - 1], os.path.basename(zp),
                         'members %s' % nums))
        else:
            rows.append((f, 'ADD member %d' % num, os.path.basename(zp), 'members %s' % nums))
    print('%-52s %-26s %-34s %s' % ('file', 'verdict', 'pack', 'members'))
    for f, verdict, pack, note in rows:
        print('%-52s %-26s %-34s %s' % (f[:52], verdict, pack, note[:60]))
    if len(rows) < 10:
        print('REFUSING: the list parsed to %d row(s), which is not a window list.' % len(rows))
        print('  A checker that examines nothing and reports nothing to decide is a checker that passes.')
        return 2
    # POSITION is expected, not a fault: the window doc names the three (pguro ch1 p11 L1/L2 -> members
    # L3/L4, chest ch5 p3 "05" -> member 17) and the placer applies them by position. Only a verdict that
    # cannot be resolved at all is a fault.
    bad = [r for r in rows if r[1].startswith(('UNPARSED', 'NO PACK', 'CHAPTER-LEVEL'))]
    print('\nfiles: %d   needing a decision before writing: %d' % (len(rows), len(bad)))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
