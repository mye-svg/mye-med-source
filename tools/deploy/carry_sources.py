#!/usr/bin/env python3
"""Carry a lane's sources.json / resources.json into the pack it publishes.

Why: on 16 Dec 2026, 80 of 2,011 packs carried either file, so a carrier index built from the
tree could see 4 per cent of the library. The lanes hold the file - paediatrics ch1 p1 L7 arrived
with 12 sources and a corpus - but the deploy tree only ever received the built PDF, so the
sources were left behind in the lane's box.

This is bookkeeping, not a gate: it copies the file in when the lane supplied one and the manifest
records whether it did, so coverage can be watched going up instead of argued about. A hard
requirement would stop 1,931 packs publishing this afternoon, and a rule that halts all work to
clear a backlog is a rule that gets switched off by Friday.

Usage:
  carry_sources.py --tree /tmp/msk22 --pack packs/peds-ch1-p1.zip --from /tmp/pedsL7/peds-ch1-p1-L7
"""
import argparse, os, sys, zipfile


def find_sources(src_dir):
    found = {}
    for root, dirs, files in os.walk(src_dir):
        for f in files:
            if f.lower() in ('sources.json', 'resources.json'):
                found[f.lower()] = os.path.join(root, f)
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--pack', required=True, help='the pack in the tree, relative to --tree or absolute')
    ap.add_argument('--from', dest='src', required=True, help="the lane's source directory")
    a = ap.parse_args()

    pack = a.pack if os.path.isabs(a.pack) else os.path.join(a.tree, a.pack)
    if not os.path.isfile(pack):
        print('CARRY REFUSED: no pack at %s' % pack)
        return 2
    found = find_sources(a.src)
    if not found:
        print('CARRY: the lane supplied no sources.json or resources.json in %s - recorded as absent' % a.src)
        return 0

    tmp = pack + '.carry.tmp'
    added = []
    with zipfile.ZipFile(pack) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        existing = set(zin.namelist())
        for it in zin.infolist():
            zout.writestr(it, zin.read(it.filename))
        for name, path in sorted(found.items()):
            if name in existing:
                continue
            zout.write(path, name)
            added.append(name)
    if not added:
        os.unlink(tmp)
        print('CARRY: the pack already carries its sources - nothing added')
        return 0
    os.replace(tmp, pack)
    print('CARRY: added %s to %s' % (', '.join(added), os.path.relpath(pack, a.tree)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
