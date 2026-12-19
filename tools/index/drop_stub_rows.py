#!/usr/bin/env python3
"""Stop serving placeholder lessons without deleting anything.

19 Dec 2026. 2,856 lessons in 329 packs are template filler ("The set gene of the brake..."), listed
in the served catalogue as real lessons. The owner's rule is list before deleting, so nothing is
deleted here: the stub PDF stays in its pack, its row stays in the shard, and only the SERVING
changes - the part stops advertising lessons it has not got, and the app shows "this part is being
prepared" instead of a list of nonsense.

The app reads packs/index-core.json, so a shard edit alone is invisible; run sync_core_index.py
--with-lessons afterwards, or --sync here.

    drop_stub_rows.py --tree DIR --subject resp [--apply] [--sync]
    drop_stub_rows.py --tree DIR --subject resp --restore-from /tmp/backup/resp.json --apply

A part is emptied only when EVERY row in it is a stub. A part with one real lesson keeps its rows,
because dropping the stubs there would leave a numbering gap that reads as a bug; those parts are
listed for the mixed pass.
"""
import argparse, json, os, shutil, subprocess, sys, time

FLOOR = 10000


def is_stub(row):
    b = row.get('bytes')
    if isinstance(b, int):
        return b < FLOOR
    return (row.get('pages') or 0) <= 1 and not row.get('words_en')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--sync', action='store_true', help='run sync_core_index --with-lessons after')
    ap.add_argument('--core', action='store_true',
                    help='also set l (and f) in packs/index-core.json for the parts emptied here. The '
                         'core is what the app reads and it carries counts, not arrays: l=0 is what '
                         'makes the part render as "being prepared" instead of listing 18 stubs.')
    ap.add_argument('--backup-dir', default='/tmp/stub-drop-backups')
    a = ap.parse_args()

    shard = os.path.join(a.tree, 'packs', 'index', '%s.json' % a.subject)
    j = json.load(open(shard, encoding='utf-8'))
    emptied = kept = mixed = 0
    rows_dropped = 0
    files_dropped = 0
    detail = []
    for ch, cd in (j.get('chapters') or {}).items():
        for pn, pd in ((cd or {}).get('parts') or {}).items():
            rows = pd.get('lessons') or []
            if not rows:
                continue
            stubs = [r for r in rows if is_stub(r)]
            if not stubs:
                kept += 1
                continue
            if len(stubs) < len(rows):
                mixed += 1
                detail.append((ch, pn, len(stubs), len(rows), 'MIXED - left alone'))
                continue
            emptied += 1
            rows_dropped += len(stubs)
            stub_files = {r.get('en') for r in stubs if r.get('en')}
            files = pd.get('files') or []
            new_files = [f for f in files if f not in stub_files]
            files_dropped += len(files) - len(new_files)
            detail.append((ch, pn, len(stubs), len(rows), 'emptied'))
            if a.apply:
                pd['lessons'] = []
                pd['l'] = 0
                pd['files'] = new_files
    print('SUBJECT %s: %d part(s) emptied, %d mixed left alone, %d part(s) already clean'
          % (a.subject, emptied, mixed, kept))
    print('  rows no longer served: %d   files no longer listed: %d' % (rows_dropped, files_dropped))
    for ch, pn, st, tot, what in detail[:40]:
        print('   ch%-2s p%-2s %2d/%2d stub rows  %s' % (ch, pn, st, tot, what))
    if not a.apply:
        print('REHEARSAL: nothing written. Re-run with --apply.')
        return 0
    if a.core and emptied:
        corep = os.path.join(a.tree, 'packs', 'index-core.json')
        core = json.load(open(corep, encoding='utf-8'))
        cp_sub = ((core.get('subjects') or {}).get(a.subject) or {})
        touched = 0
        for ch, cd in (j.get('chapters') or {}).items():
            for pn, pd in ((cd or {}).get('parts') or {}).items():
                if (pd.get('l') == 0) and not (pd.get('lessons') or []):
                    cp = (((cp_sub.get('chapters') or {}).get(ch) or {}).get('parts') or {}).get(pn)
                    if cp is None:
                        continue
                    if cp.get('l') != 0:
                        cp['l'] = 0
                        touched += 1
        print('CORE: %d part(s) set to l=0 in packs/index-core.json' % touched)
        if a.apply:
            os.makedirs(a.backup_dir, exist_ok=True)
            shutil.copy2(corep, os.path.join(a.backup_dir, 'index-core.%s.json' % time.strftime('%Y%m%d-%H%M%S')))
            json.dump(core, open(corep, 'w', encoding='utf-8'), ensure_ascii=False)
    os.makedirs(a.backup_dir, exist_ok=True)
    bak = os.path.join(a.backup_dir, '%s.%s.json' % (a.subject, time.strftime('%Y%m%d-%H%M%S')))
    shutil.copy2(shard, bak)
    json.dump(j, open(shard, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote %s  (backup %s)' % (shard, bak))
    if a.sync:
        here = os.path.dirname(os.path.abspath(__file__))
        rc = subprocess.call([sys.executable, os.path.join(here, 'sync_core_index.py'),
                              '--tree', a.tree, '--with-lessons', '--apply'])
        print('sync_core_index exit %d' % rc)
        return rc
    return 0


if __name__ == '__main__':
    sys.exit(main())
