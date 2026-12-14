#!/usr/bin/env python3
"""Own data/dl-map.json from the index rows, and never let a file be published unlisted.

Why this exists
---------------
/dl/ serves a named file only when data/dl-map.json names it: the gate reads the map
first and answers 404 for anything else. So a lesson placed in dl/ but missing from the
map is unreachable, while the deploy looks perfectly healthy. That happened on 13 Dec
2026 to eleven files in one deploy. The map was being maintained by hand.

What it does
------------
1. Reads every packs/index/<sid>.json and derives an entry for each lesson row whose
   `en` path is a /dl/ name:  basename -> "<sid>/<chapter>/<part>".
   Only rows are used. Nothing is guessed from a filename.
2. Merges those derived entries into the existing map, keeping entries that are not
   lesson rows (subject-wide documents) exactly as they were.
3. Refuses (exit 1) when a *.pdf in dl/ has no entry: that is a published file nobody
   can reach. Reports, without failing, entries whose file is absent.
4. Writes the names of files that are new or changed since the last snapshot to a probe
   list, so the deploy can read those URLs back after it ships instead of probing all
   of them on every run.

Usage
  gen_dl_map.py --tree /tmp/msk22 [--snapshot /tmp/mye/dl-snapshot.json] [--probe-out /tmp/mye/dl-probe.txt] [--dry]
"""
import argparse
import datetime
import hashlib
import json
import os
import sys


def index_files(tree):
    d = os.path.join(tree, 'packs', 'index')
    if not os.path.isdir(d):
        return []
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith('.json'))


def derive(tree):
    """basename -> part key, from lesson rows only."""
    out = {}
    clashes = []
    for p in index_files(tree):
        sid = os.path.basename(p)[:-5]
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            print('WARN: cannot read %s (%s)' % (p, e))
            continue
        chapters = d.get('chapters') or {}
        for ch, c in chapters.items():
            for pn, part in ((c or {}).get('parts') or {}).items():
                key = '%s/%s/%s' % (sid, ch, pn)
                for row in ((part or {}).get('lessons') or []):
                    en = row.get('en') or ''
                    if not en.startswith('/dl/'):
                        continue
                    name = en[len('/dl/'):]
                    if name in out and out[name] != key:
                        clashes.append((name, out[name], key))
                    out[name] = key
    return out, clashes


def snapshot_of(tree):
    d = os.path.join(tree, 'dl')
    snap = {}
    if not os.path.isdir(d):
        return snap
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if not os.path.isfile(p):
            continue
        st = os.stat(p)
        snap[f] = {'size': st.st_size, 'mtime': int(st.st_mtime)}
    return snap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='/tmp/msk22')
    ap.add_argument('--snapshot', default='/tmp/mye/dl-snapshot.json')
    ap.add_argument('--probe-out', default='/tmp/mye/dl-probe.txt')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--commit-snapshot', action='store_true')
    a = ap.parse_args()
    tree = a.tree
    mp = os.path.join(tree, 'data', 'dl-map.json')
    try:
        doc = json.load(open(mp, encoding='utf-8'))
    except Exception as e:
        print('REFUSED: cannot read %s (%s)' % (mp, e))
        return 2
    current = doc.get('map') or {}

    derived, clashes = derive(tree)
    if clashes:
        try:
            paid = set(json.load(open(os.path.join(tree, 'data', 'paid-parts.json'), encoding='utf-8')).get('parts') or [])
        except Exception:
            paid = set()

        def is_paid(k):
            return k.lower() in {x.lower() for x in paid} or k.split('/')[0].lower() in {x.lower() for x in paid}

        blocked = []
        for name, first, second in clashes:
            if is_paid(first) != is_paid(second):
                blocked.append((name, first, second))
                print('REFUSED: %s is claimed by %s (paid=%s) and %s (paid=%s) - the gate cannot tell which entitlement applies'
                      % (name, first, is_paid(first), second, is_paid(second)))
            else:
                kept = current.get(name)
                print('note: %s is named by two parts (%s and %s); both %s, keeping the existing entry %s'
                      % (name, first, second, 'paid' if is_paid(first) else 'free', kept))
                derived.pop(name, None)
        if blocked:
            return 3

    merged = dict(current)
    merged.update(derived)

    # PRUNE (2026-12-14). This generator only ever added: an entry whose lesson rows were
    # later removed stayed in the map for ever, and /dl answers 401 for any name the map
    # carries, so a paying student tapping a dead name passed the entitlement check and then
    # got a 404 from the missing file. 23 such names had accumulated.
    #
    # Two conditions are required to drop one, and the second is what makes it safe: no row
    # may name it, AND no file may back it. An entry a row still names is never pruned even
    # when its file is missing - that is a broken lesson to report below, not residue to
    # clean, and pruning it would hide the fault instead of showing it.
    _dl = os.path.join(tree, 'dl')
    _backed = set(os.listdir(_dl)) if os.path.isdir(_dl) else set()
    _named = set(derived)
    residue = sorted(n for n in merged if n not in _named and n not in _backed)
    for _n in residue:
        merged.pop(_n, None)
    if residue:
        print('pruned %d map entr%s no row names and no file backs: %s%s'
              % (len(residue), 'y' if len(residue) == 1 else 'ies',
                 ', '.join(residue[:8]), ' ...' if len(residue) > 8 else ''))
        print('   dropped: ' + ', '.join(residue))

    # Files on disk with no entry: a published file nobody can reach.
    dl_dir = os.path.join(tree, 'dl')
    on_disk = [f for f in sorted(os.listdir(dl_dir)) if f.lower().endswith('.pdf')] if os.path.isdir(dl_dir) else []
    unlisted = [f for f in on_disk if f not in merged]
    dangling = [n for n in merged if n.lower().endswith('.pdf') and n not in on_disk]

    added = [n for n in derived if n not in current]
    changed = [n for n in derived if n in current and current[n] != derived[n]]
    print('derived %d entries from rows (%d new, %d re-pointed), map total %d' %
          (len(derived), len(added), len(changed), len(merged)))
    if dangling:
        print('note: %d entries name a file that is not in dl/ (left as they are): %s%s' %
              (len(dangling), ', '.join(dangling[:5]), ' ...' if len(dangling) > 5 else ''))
    if unlisted:
        print('REFUSED: %d file(s) in dl/ have no map entry, so they would answer 404:' % len(unlisted))
        for f in unlisted[:20]:
            print('   ' + f)
        return 1

    # A row that names a /dl/ file which is not there is the same fault seen from the other
    # side: the lesson is broken for the student. The tree already carries debt of this kind,
    # so the rule is that a deploy may not ADD any - the count is compared with the last
    # snapshot and a new one stops the deploy.
    try:
        base = json.load(open(a.snapshot, encoding='utf-8')).get('dangling') or []
    except Exception:
        base = []
    first_run = not os.path.exists(a.snapshot)
    new_dangling = [] if first_run else [n for n in dangling if n not in base]
    if new_dangling:
        print('REFUSED: %d row(s) name a /dl/ file that does not exist (new since the last deploy):' % len(new_dangling))
        for f in new_dangling[:20]:
            print('   ' + f + '  <- ' + str(merged.get(f)))
        return 4

    # Which files are new or changed since the last snapshot: those are the URLs worth probing.
    snap = {}
    try:
        snap = json.load(open(a.snapshot, encoding='utf-8')).get('files') or {}
    except Exception:
        pass
    now = snapshot_of(tree)
    probe = []
    for f, meta in now.items():
        if not f.lower().endswith('.pdf'):
            continue
        old = snap.get(f)
        if not old or old.get('size') != meta['size'] or old.get('mtime') != meta['mtime']:
            probe.append(f)
    print('probe list: %d new or changed file(s)' % len(probe))

    if a.dry:
        return 0

    if a.commit_snapshot:
        os.makedirs(os.path.dirname(a.snapshot), exist_ok=True)
        json.dump({'at': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), 'files': now,
                   'dangling': sorted(dangling)},
                  open(a.snapshot, 'w', encoding='utf-8'))
        print('snapshot committed: %s (%d files)' % (a.snapshot, len(now)))
        return 0

    doc['map'] = merged
    doc['count'] = len(merged)
    doc['generated'] = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    doc['derived_from_rows'] = len(derived)
    open(mp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, separators=(',', ':')))

    os.makedirs(os.path.dirname(a.probe_out), exist_ok=True)
    open(a.probe_out, 'w', encoding='utf-8').write('\n'.join(probe) + ('\n' if probe else ''))
    print('wrote %s (%d entries) and %s' % (mp, len(merged), a.probe_out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
