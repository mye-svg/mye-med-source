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

Exit 0 = every file fits. Exit 1 = at least one file is over the cap. Warnings do not fail.
"""
import argparse, os, sys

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


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--cap-mb', type=float, default=25.0)
    ap.add_argument('--warn-mb', type=float, default=20.0)
    a = ap.parse_args(argv[1:])

    cap = int(a.cap_mb * 1024 * 1024)
    warn = int(a.warn_mb * 1024 * 1024)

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

    print('OK: no file over the %.0f MiB cap' % a.cap_mb)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
