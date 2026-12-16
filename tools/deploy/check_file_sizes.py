#!/usr/bin/env python3
"""Refuse a deploy that would cross the Pages per-file size cap, and name the file.

Cloudflare Pages rejects the WHOLE deploy when one file is over the cap, with a message that
names nothing. On 16 Dec 2026 data/bot-content.json was at 24.45 MiB against a 25 MiB cap -
0.55 MiB of headroom - and the lesson batch Mohammed ordered was the thing most likely to
cross it. A refused deploy at that moment reads to a user as the app breaking again.

So this measures the bytes on disk (what Pages measures), not the size of any object that was
serialised somewhere else, and it says which file, by how much, and what headroom is left.

  check_file_sizes.py --tree /tmp/msk22
  check_file_sizes.py --tree /tmp/msk22 --cap-mb 25 --warn-mb 20

Swaps, for the publish path: a lesson publish replaces a member inside a pack zip, so the file that
grows is the zip, not the lesson. Before placement, ask what the swap would make the zip:

  check_file_sizes.py --tree /tmp/msk22 --swap 'packs/anat-ch2-p2.zip|Lessons/L03_EN.pdf|/tmp/new-L3.pdf'

The estimate re-compresses the new PDF with deflate and swaps it for the member's stored compressed
size, so it measures the bytes Pages would see. A zip that would cross the cap is SPLIT OR HOLD:
the lesson is held and named rather than the whole deploy refused.

Exit 0 = every file fits. Exit 1 = at least one file is over the cap. Warnings do not fail.
"""
import argparse, os, sys, zipfile, zlib

SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.wrangler'}


def walk_sizes(tree):
    for dirpath, dirnames, filenames in os.walk(tree):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            if not os.path.isfile(path):
                continue
            yield path, st.st_size


def mb(n):
    return n / (1024 * 1024)


def compressed_len(path):
    with open(path, 'rb') as fh:
        return len(zlib.compress(fh.read(), 6))


def check_swap(spec, tree, cap, warn):
    """spec is 'pack_zip|member|new_pdf'. Returns (verdict, lines)."""
    parts = spec.split('|')
    if len(parts) != 3:
        return 'BAD', ['BAD SWAP SPEC (want pack.zip|member|new.pdf): %s' % spec]
    pack, member, newpdf = [x.strip() for x in parts]
    if not os.path.isabs(pack):
        pack = os.path.join(tree, pack)
    out = []
    try:
        current = os.path.getsize(pack)
    except OSError as exc:
        return 'BAD', ['BAD SWAP: cannot read %s (%s)' % (pack, exc)]
    if not os.path.exists(newpdf):
        return 'BAD', ['BAD SWAP: new PDF missing: %s' % newpdf]
    try:
        with zipfile.ZipFile(pack) as z:
            info = z.getinfo(member)
    except KeyError:
        return 'BAD', ['BAD SWAP: %s is not a member of %s (a new member would ADD size, not replace)'
                       % (member, os.path.basename(pack))]
    except (OSError, zipfile.BadZipFile) as exc:
        return 'BAD', ['BAD SWAP: cannot read %s (%s)' % (pack, exc)]
    new_c = compressed_len(newpdf)
    predicted = current - info.compress_size + new_c
    out.append('%s :: %s' % (os.path.basename(pack), member))
    out.append('   zip now %.2f MiB, member stored %.2f MiB, new PDF compresses to %.2f MiB'
               % (mb(current), mb(info.compress_size), mb(new_c)))
    out.append('   predicted zip %.2f MiB, headroom after swap %.2f MiB'
               % (mb(predicted), mb(cap - predicted)))
    if predicted > cap:
        out.append('   VERDICT: OVER - split this pack or hold this lesson (over by %.2f MiB)'
                   % mb(predicted - cap))
        return 'OVER', out
    if predicted >= warn:
        out.append('   VERDICT: TIGHT - fits with only %.2f MiB of headroom left; split or hold if the '
                   'next batch also lands here' % mb(cap - predicted))
        return 'TIGHT', out
    out.append('   VERDICT: OK')
    return 'OK', out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--cap-mb', type=float, default=25.0)
    ap.add_argument('--warn-mb', type=float, default=20.0)
    ap.add_argument('--swap', action='append', default=[],
                    help="pack.zip|member|new.pdf - what a lesson swap would make the pack zip")
    a = ap.parse_args(argv[1:])

    cap = int(a.cap_mb * 1024 * 1024)
    warn = int(a.warn_mb * 1024 * 1024)

    verdicts = {}
    if a.swap:
        print('== swaps: what the publish would make each pack zip')
        for spec in a.swap:
            verdict, lines = check_swap(spec, a.tree, cap, warn)
            verdicts.setdefault(verdict, []).append(spec)
            for line in lines:
                print(line)
        print()

    over, near, biggest = [], [], (None, 0)
    total = 0
    count = 0
    for path, size in walk_sizes(a.tree):
        count += 1
        total += size
        if size > biggest[1]:
            biggest = (path, size)
        if size > cap:
            over.append((path, size))
        elif size >= warn:
            near.append((path, size))

    print('checked %d file(s), %.1f MiB total, under %s' % (count, mb(total), a.tree))
    if biggest[0]:
        print('largest single file: %s  %.2f MiB  (headroom to the %.0f MiB cap: %.2f MiB)'
              % (biggest[0], mb(biggest[1]), a.cap_mb, mb(cap - biggest[1])))

    for path, size in sorted(near, key=lambda x: -x[1]):
        print('WARNING near the cap: %s  %.2f MiB  (%.2f MiB of headroom)'
              % (path, mb(size), mb(cap - size)))

    if over:
        for path, size in sorted(over, key=lambda x: -x[1]):
            print('OVER THE CAP: %s  %.2f MiB  over by %.2f MiB  (cap %.0f MiB)'
                  % (path, mb(size), mb(size - cap), a.cap_mb))
        print('REFUSED: %d file(s) over the %.0f MiB Pages per-file cap. Pages would reject the whole '
              'deploy, not just these files.' % (len(over), a.cap_mb))
        return 1

    if verdicts.get('BAD'):
        print('REFUSED: %d swap spec(s) could not be evaluated - a swap that cannot be measured is not '
              'a swap that is safe' % len(verdicts['BAD']))
        return 1
    if verdicts.get('OVER'):
        print('HELD: %d swap(s) would take a pack zip over the cap - split the pack or hold the lesson, '
              'do not refuse the whole deploy' % len(verdicts['OVER']))
        return 1

    print('OK: no file over the %.0f MiB cap' % a.cap_mb)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
