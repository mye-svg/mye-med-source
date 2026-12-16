#!/usr/bin/env python3
"""Print the parts whose Lessons/ content differs from what the published manifest records.

check_served refuses a part whose pack is not the document production serves. For a part
whose lessons this deploy changed, that difference is the point: merge_lessons has already
rebuilt the merged document from the new lessons, and production will not match it until the
upload lands. Without a list of exactly those parts the gate could never pass a lesson
placement, and every placement went through --manual instead - a gate that always fails is
not a gate, it is a formality that trains the hatch into being the normal path.

So this prints the exemption, and nothing wider: a part is listed only when its Lessons/
signature differs from the manifest, or the publisher declared it, or the pack is new. Every
other part stays subject to the byte-for-byte comparison against production.

    tools/deploy/changed_parts.py --tree /tmp/msk22 \
        --manifest /tmp/mye/published-manifest.json > /tmp/mye/changed-parts.txt
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from merge_lessons import changed_packs, part_of  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='/tmp/msk22')
    ap.add_argument('--manifest', default='/tmp/mye/published-manifest.json')
    ap.add_argument('--declared', default='', help='comma separated subject/ch/part, the publisher named them')
    ap.add_argument('--explain', action='store_true', help='print the reason after each part')
    a = ap.parse_args()
    declared = [d for d in a.declared.split(',') if d.strip()]
    changed = changed_packs(a.tree, a.manifest, declared)
    n = 0
    for z, why in sorted(changed.items()):
        pt = part_of(z)
        if not pt:
            continue
        n += 1
        print('%s/%s/%s%s' % (pt[0], pt[1], pt[2], ('  # ' + why) if a.explain else ''))
    print('CHANGED_PARTS: %d part(s)' % n, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
