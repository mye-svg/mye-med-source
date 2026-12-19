#!/usr/bin/env python3
"""Sync the CORE index from the per-subject indexes - the file the app actually reads.

19 Dec 2026. A title batch wrote 164 new part titles into packs/index/<subject>.json and every
one of them was invisible: the app reads packs/index-core.json, which still said "Part 3". The
work went to the copy nobody reads. The same happened to a row removal, which stayed present in
the core after it was gone from its shard.

What this does, and only this:
  * for every part the shard has and the core has too, copy part_en (and l / f when the shard
    carries them) into the core;
  * report every core part the shard no longer has, and remove it only with --drop-missing;
  * never adds a part the core does not have, and never touches cards, images, banks or the
    subject list - the core carries practical cards the shards do not, so it is not derivable
    from them and must be merged, not regenerated.

    tools/index/sync_core_index.py --tree DIR [--apply] [--drop-missing]

Without --apply it prints what it would change and writes nothing.
"""
import argparse, glob, json, os, re, shutil, sys, zipfile

CORE = os.path.join('packs', 'index-core.json')
SHARDS = os.path.join('packs', 'index')
SKIP = {'flags', 'partpdfs', '.counts'}


def pack_lesson_count(tree, sid, c, p):
    """The pack is truth: count its own lesson members. Returns (count, source) or (None, why)."""
    cands = []
    for base in ('paid-packs', 'packs'):
        d = os.path.join(tree, base)
        if not os.path.isdir(d):
            continue
        cands.append(os.path.join(d, '%s-ch%s-p%s.zip' % (sid, c, p)))
        cands += sorted(glob.glob(os.path.join(d, '%s-ch%s-p%s-*.zip' % (sid, c, p))))
    for f in cands:
        if not os.path.exists(f):
            continue
        try:
            z = zipfile.ZipFile(f)
        except Exception as e:
            return None, 'unreadable zip %s (%s)' % (os.path.basename(f), e)
        names = z.namelist()
        if 'lessons.json' in names:
            try:
                lj = json.loads(z.read('lessons.json'))
                if isinstance(lj, list) and lj:
                    return len(lj), 'lessons.json in %s' % os.path.basename(f)
            except Exception:
                pass
        les = [n for n in names if n.startswith('Lessons/') and n.lower().endswith('_en.pdf')]
        if les:
            return len(les), 'Lessons/*_EN.pdf in %s' % os.path.basename(f)
    return None, 'no pack found'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--counts-from-pack', action='store_true',
                    help='set l from the PACK\'s own lesson members, and report a three-way result')
    ap.add_argument('--with-counts', action='store_true',
                    help='also copy l/f from the shard. OFF by default: the shard and the core '
                         'disagree on 180 lesson counts and nothing here knows which side is right.')
    ap.add_argument('--subject', default='',
                    help='only this subject - a row removal in one subject must not drag every '
                         'other subject\'s shard rows into the core in the same run')
    ap.add_argument('--with-lessons', action='store_true',
                    help='also copy each part\'s lessons array from the shard into the core. Needed '
                         'whenever rows were dropped: the app reads the core, so a row removed from '
                         'the shard alone stays visible.')
    ap.add_argument('--drop-missing', action='store_true',
                    help='remove core parts whose shard no longer lists them (reports them either way)')
    a = ap.parse_args()

    corep = os.path.join(a.tree, CORE)
    core = json.load(open(corep, encoding='utf-8'))
    subs = core['subjects']
    shard_dir = os.path.join(a.tree, SHARDS)
    retitled = 0
    moved = 0
    recounted = 0
    count_report = []
    missing = []
    for name in sorted(os.listdir(shard_dir)):
        if not name.endswith('.json'):
            continue
        sid = name[:-5]
        if sid in SKIP or sid not in subs:
            continue
        if getattr(a, 'subject', '') and sid != a.subject:
            continue
        sh = json.load(open(os.path.join(shard_dir, name), encoding='utf-8'))
        for c, cv in (sh.get('chapters') or {}).items():
            for p, pv in (cv.get('parts') or {}).items():
                cparts = (subs[sid].get('chapters', {}).get(c, {}) or {}).get('parts', {}) or {}
                cp = cparts.get(p)
                if cp is None:
                    continue
                new_title = pv.get('part_en')
                if new_title and cp.get('part_en') != new_title:
                    print('  title %s ch%s p%s: %r -> %r' % (sid, c, p, (cp.get('part_en') or '')[:40], new_title[:40]))
                    cp['part_en'] = new_title
                    retitled += 1
                if pv.get('part_ar') and cp.get('part_ar') != pv['part_ar']:
                    cp['part_ar'] = pv['part_ar']
                les = pv.get('lessons')
                if a.counts_from_pack:
                    shard_n = len(les) if isinstance(les, list) else None
                    if shard_n is not None and cp.get('l') != shard_n:
                        pack_n, src = pack_lesson_count(a.tree, sid, c, p)
                        if pack_n is None:
                            count_report.append((sid, c, p, cp.get('l'), shard_n, None, src))
                        else:
                            count_report.append((sid, c, p, cp.get('l'), shard_n, pack_n, src))
                            if cp.get('l') != pack_n:
                                cp['l'] = pack_n
                                recounted += 1
                    continue
                if a.with_counts and isinstance(les, list) and cp.get('l') != len(les):
                    print('  count %s ch%s p%s: l %s -> %s' % (sid, c, p, cp.get('l'), len(les)))
                    cp['l'] = len(les)
                    recounted += 1
                fl = pv.get('files')
                if a.with_counts and isinstance(fl, list) and cp.get('f') != len(fl):
                    cp['f'] = len(fl)
                # 19 Dec 2026: the LESSONS ARRAY itself was never copied, so a row removal stayed
                # present in the core after it was gone from its shard - the app reads the core.
                # Same fault the header describes for titles, one level deeper.
                if getattr(a, 'with_lessons', False) and isinstance(les, list):
                    before = len(cp.get('lessons') or [])
                    if before != len(les):
                        print('  lessons %s ch%s p%s: %d row(s) -> %d' % (sid, c, p, before, len(les)))
                        cp['lessons'] = les
                        moved += 1
                    elif cp.get('lessons') != les:
                        cp['lessons'] = les
                        moved += 1
    # core parts with no shard row at all
    for sid, sv in subs.items():
        shardp = os.path.join(shard_dir, sid + '.json')
        if not os.path.exists(shardp):
            continue
        sh = json.load(open(shardp, encoding='utf-8'))
        for c, cv in (sv.get('chapters') or {}).items():
            sparts = ((sh.get('chapters') or {}).get(c) or {}).get('parts') or {}
            for p in list((cv.get('parts') or {}).keys()):
                if p not in sparts:
                    missing.append((sid, c, p, (cv['parts'][p].get('part_en') or '')[:50]))
    print('TITLES CHANGED: %d | lesson counts changed: %d%s' % (retitled, recounted, '' if a.with_counts else ' (counts not synced; --with-counts to include them)'))
    if a.counts_from_pack:
        core_right = sum(1 for r in count_report if r[5] == r[3])
        shard_right = sum(1 for r in count_report if r[5] == r[4])
        both_wrong = sum(1 for r in count_report if r[5] is not None and r[5] != r[3] and r[5] != r[4])
        unknown = sum(1 for r in count_report if r[5] is None)
        print('LESSON COUNTS: %d disagree between core and shard | core right %d | shard right %d | BOTH WRONG %d | pack unreadable %d'
              % (len(count_report), core_right, shard_right, both_wrong, unknown))
        for r in count_report[:40]:
            print('   %s ch%s p%s  core %s | shard %s | pack %s  (%s)' % r)
    print('CORE PARTS WITH NO SHARD ROW: %d' % len(missing))
    for m in missing:
        print('   %s ch%s p%s  %r' % m)
    if a.drop_missing:
        for sid, c, p, _ in missing:
            del subs[sid]['chapters'][c]['parts'][p]
        print('REMOVED: %d core part row(s)' % len(missing))
    if not a.apply:
        print('DRY RUN: nothing written')
        return 0
    if not retitled and not recounted and not (a.drop_missing and missing):
        print('NOTHING TO WRITE')
        return 0
    bak = corep + '.before-sync'
    shutil.copy2(corep, bak)
    tmp = corep + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(core, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, corep)
    print('WROTE %s (%d bytes); backup at %s' % (corep, os.path.getsize(corep), bak))
    return 0


if __name__ == '__main__':
    sys.exit(main())
