#!/usr/bin/env python3
"""Finish a part publish: the catalogue surfaces the pack alone does not update.

A pack can be perfect and still leave a student with a catalogue that describes the part it
replaced. On 19 Dec 2026 pat ch3 p3 was published with 526 pages and the app's own shard still
said the part was 19 pages, with every lesson row at 1 page and 2,841 bytes - the stub's numbers.

What this writes, from the pack and nothing else (the pack is truth):
  - packs/index/<subj>.json: each lesson row's `pages` and `bytes`, and the part's `pages`,
    read from the members that actually carry the lessons;
  - content-index partpdfs: the merged document's page count, and `file` naming the merged
    document INSIDE the pack (<pack path>::merged_EN.pdf) - the shape msk ch1 p1 and phys ch1 p1
    already use, because the merged document lives inside the zip rather than beside it;
  - both copies of content-index.json when both exist, identically, so the app's fallback and
    the generator's output cannot disagree. It never deletes either file.

It does NOT write /dl lesson copies. The app builds a lesson URL from the row's `en`: a value
starting with "/" is used as it is, anything else is prefixed with /pf/<subj>/ch<N>/p<M>/. A row
naming a pack member therefore opens through /pf, which is how pat ch3 p3's lessons resolve
(/pf/pat/ch3/p3/Lessons/L01_..._EN.pdf answered 200, 1,720,768 B). A /dl copy per lesson would
double the library's bytes on disk for a link nothing builds.

    tools/deploy/finish_part.py --tree /tmp/d_drama --subject pat --chapter 3 --part 3 [--apply]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from index.guard import require_index_write  # noqa: E402


def pack_path(tree, subj, ch, part):
    for root in ('packs', 'paid-packs'):
        p = os.path.join(tree, root, '%s-ch%d-p%d.zip' % (subj, ch, part))
        if os.path.isfile(p):
            return p
    return None


def pages_of_bytes(data):
    fd, tmp = tempfile.mkstemp(suffix='.pdf')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        out = subprocess.run(['pdfinfo', tmp], capture_output=True, text=True).stdout
        m = re.search(r'^Pages:\s+(\d+)', out, re.M)
        return int(m.group(1)) if m else 0
    finally:
        os.unlink(tmp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', required=True)
    ap.add_argument('--chapter', type=int, required=True)
    ap.add_argument('--map', default='',
                    help='shard row = pack member it reads, e.g. 1=13,2=14, for a part whose pack '
                         'members are numbered differently from its catalogue rows')
    ap.add_argument('--part', type=int, required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    zp = pack_path(a.tree, a.subject, a.chapter, a.part)
    if not zp:
        print('REFUSED: no pack for %s ch%d p%d under packs/ or paid-packs/' % (a.subject, a.chapter, a.part))
        return 1
    rel = os.path.relpath(zp, a.tree)

    with zipfile.ZipFile(zp) as z:
        names = z.namelist()
        lessons = {}
        for n in names:
            m = re.match(r'Lessons/L(\d+)', n, re.I)
            if m and n.lower().endswith('.pdf'):
                info = z.getinfo(n)
                lessons[int(m.group(1))] = {'member': n, 'bytes': info.file_size,
                                            'pages': pages_of_bytes(z.read(n))}
        merged = next((n for n in names if n.lower() == 'merged_en.pdf'), None)
        if not merged:
            print('REFUSED: %s carries no merged_EN.pdf - the part document a student opens' % rel)
            return 1
        merged_pages = pages_of_bytes(z.read(merged))

    if not lessons:
        print('REFUSED: %s carries no lesson members' % rel)
        return 1
    print('pack       : %s, %d lesson members, merged %d pages' % (rel, len(lessons), merged_pages))

    # 1. the app's shard
    shard_path = os.path.join(a.tree, 'packs/index', '%s.json' % a.subject)
    shard = json.load(open(shard_path, encoding='utf-8'))
    try:
        part_row = shard['chapters'][str(a.chapter)]['parts'][str(a.part)]
    except KeyError:
        print('REFUSED: %s has no row for %s/%d/%d - a catalogue row is not this tool\'s to invent'
              % (os.path.basename(shard_path), a.subject, a.chapter, a.part))
        return 1
    mapping = {}
    for bit in (getattr(a, 'map', '') or '').replace(' ', '').split(','):
        if not bit:
            continue
        if '=' not in bit:
            print('REFUSED: --map takes pairs like 1=13, got %r' % bit)
            return 1
        l_, r_ = bit.split('=', 1)
        mapping[int(l_)] = int(r_)
    if mapping:
        print('map        : shard row -> pack member  %s'
              % ', '.join('L%d->L%d' % (k, v) for k, v in sorted(mapping.items())))
    rows = part_row.get('lessons') or []
    if not rows:
        print('REFUSED: the shard row for %s/%d/%d lists no lessons' % (a.subject, a.chapter, a.part))
        return 1
    changed = 0
    for r in rows:
        n = int(r.get('n') or 0)
        got = lessons.get(mapping.get(n, n))
        if not got:
            print('REFUSED: shard row L%d names a lesson the pack does not carry' % n)
            return 1
        if r.get('pages') != got['pages'] or r.get('bytes') != got['bytes']:
            print('  L%-2d pages %-4s -> %-4d  bytes %-9s -> %d'
                  % (n, r.get('pages'), got['pages'], r.get('bytes'), got['bytes']))
            r['pages'] = got['pages']
            r['bytes'] = got['bytes']
            changed += 1
    old_pages = part_row.get('pages')
    if old_pages != merged_pages:
        print('  part pages %s -> %d' % (old_pages, merged_pages))
        part_row['pages'] = merged_pages
        changed += 1
    print('shard      : %d row(s) updated in %s' % (changed, os.path.basename(shard_path)))

    # 2. content-index, both copies, identically
    key = '%s/%d/%d/EN' % (a.subject, a.chapter, a.part)
    targets = [os.path.join(a.tree, 'content-index.json'),
               os.path.join(a.tree, 'packs', 'content-index.json')]
    targets = [t for t in targets if os.path.isfile(t)]
    for t in targets:
        j = json.load(open(t, encoding='utf-8'))
        e = j.setdefault('partpdfs', {}).setdefault(key, {})
        e['file'] = '%s::%s' % (rel, merged)
        e['pages'] = merged_pages
        e.pop('reason', None)
        e.pop('pages_source', None)
        print('index      : %s %s -> %s::%s, %d pages'
              % (os.path.relpath(t, a.tree), key, rel, merged, merged_pages))
        if a.apply:
            # content-index.json is generated from the shards at publish time; the guard refuses a direct
            # write outside that path, and it is right to. The shard is the source and is written first
            # below, so a refusal here costs nothing and the publish run regenerates this file.
            try:
                require_index_write("finish_part", t)
                json.dump(j, open(t, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            except SystemExit:
                print('index      : %s left to the publish run, which regenerates it from the shards'
                      % os.path.relpath(t, a.tree))

    if not a.apply:
        print('REHEARSAL: nothing written (pass --apply)')
        return 0
    json.dump(shard, open(shard_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('written    : shard + content-index where the guard allowed it')
    return 0


if __name__ == '__main__':
    sys.exit(main())
