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

A THREE-HIT THRESHOLD CANNOT TELL THE BODY'S THERMOSTAT FROM A BROKEN TEMPLATE. phys matched this
rule three times on "the set point" - ordinary physiology English - and three real lessons of 21 KB
were cleared by hand because of it. Any future text classifier on this corpus hits the same wall:
the filler slot and legitimate clinical phrasing share their words. Show the weakest matches, not
the strongest, and let a person look.

--mark sets a row's `stub` flag instead of dropping it, for a part that will not be rebuilt soon:
the number stays, the title stays, and the app says "not available yet" where the download was. That
is a visible change and it needs the owner's eye before it ships.

A part is emptied only when EVERY row in it is a stub. A part with one real lesson keeps its rows,
because dropping the stubs there would leave a numbering gap that reads as a bug; those parts are
listed for the mixed pass.
"""
import argparse, json, os, re, shutil, subprocess, sys, time

FLOOR = 10000      # an early warning only: a one-page lesson of 3.7 KB of real prose is below it
PHRASE = 'the set '   # the filler generator's tell: "The set gene of the brake holds the cell..."
HITS = 3


def member_text(tree, subject, chapter, part, member):
    """Page 1 text of one lesson member, read from its pack. None when it cannot be read."""
    import glob
    import zipfile
    import pymupdf
    for pk in glob.glob(os.path.join(tree, 'packs', '%s-*.zip' % subject)):
        try:
            z = zipfile.ZipFile(pk)
        except Exception:
            continue
        if member not in z.namelist():
            continue
        try:
            d = pymupdf.open(stream=z.read(member), filetype='pdf')
            t = d[0].get_text()
            d.close()
            return t
        except Exception:
            return None
    return None


# The generator leaves a header line and then bullets whose subject is a slot: "The word", "The
# sorts", "The two ways", "The set gene...". A real one-pager has "Definition / The picture / The
# plan / The signs" and concrete clinical content. Neither size nor a bare "the set" count separates
# them - physiology says "the set point" and a 3.7 KB summary is real - so the signature is the stub
# header followed by a bullet that starts with "The set".
STUB_HEADER = re.compile(r'(?m)^\s*(The word|The sorts|The two ways)\s*$')
SET_BULLET = re.compile(r'(?m)^\s*[-•]?\s*The set \w+')


def is_stub(row, text=None):
    """FILLER only. Size is not a signature: 19 Dec 2026, 432 respiratory rows of one page of real
    prose were dropped on a byte floor and had to be restored. The phrase is the signature."""
    if text is None:
        b = row.get('bytes')
        return isinstance(b, int) and b < FLOOR   # fallback, warns only
    if STUB_HEADER.search(text) and len(SET_BULLET.findall(text)) >= 2:
        return True
    return text.lower().count(PHRASE) >= HITS and len(SET_BULLET.findall(text)) >= 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--sync', action='store_true', help='run sync_core_index --with-lessons after')
    ap.add_argument('--mark', action='store_true',
                    help='set stub:true on filler rows in MIXED parts instead of dropping them - the '
                         'number and title stay, and the app shows "not available yet"')
    ap.add_argument('--mixed', action='store_true',
                    help='report the parts that hold filler beside real lessons, with the positions '
                         'and whether the filler is a contiguous tail or scattered')
    ap.add_argument('--core', action='store_true',
                    help='also set l (and f) in packs/index-core.json for the parts emptied here. The '
                         'core is what the app reads and it carries counts, not arrays: l=0 is what '
                         'makes the part render as "being prepared" instead of listing 18 stubs.')
    ap.add_argument('--backup-dir', default='/tmp/stub-drop-backups')
    a = ap.parse_args()

    shard = os.path.join(a.tree, 'packs', 'index', '%s.json' % a.subject)
    j = json.load(open(shard, encoding='utf-8'))
    emptied = kept = mixed = marked = 0
    read = 0
    rows_dropped = 0
    files_dropped = 0
    detail = []
    for ch, cd in (j.get('chapters') or {}).items():
        for pn, pd in ((cd or {}).get('parts') or {}).items():
            rows = pd.get('lessons') or []
            if not rows:
                continue
            stubs = []
            for r in rows:
                t = member_text(a.tree, a.subject, ch, pn, r.get('en') or '')
                if t is None:
                    continue
                read += 1
                if is_stub(r, t):
                    stubs.append(r)
            if not stubs:
                kept += 1
                continue
            if len(stubs) < len(rows):
                mixed += 1
                detail.append((ch, pn, len(stubs), len(rows), 'MIXED - left alone'))
                if a.mark:
                    for r in stubs:
                        r['stub'] = True
                    marked += len(stubs)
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
    if marked:
        print('  rows MARKED stub (number and title kept, download withdrawn): %d' % marked)
    print('  members READ: %d   (a run that read nothing cannot look like a run that found nothing)' % read)
    for ch, pn, st, tot, what in detail[:40]:
        print('   ch%-2s p%-2s %2d/%2d stub rows  %s' % (ch, pn, st, tot, what))
    # 19 Dec 2026: the mixed case, reported rather than guessed. A part with filler rows beside
    # real ones cannot be emptied without leaving a numbering gap, and the three shapes want
    # different edits: a contiguous tail is a part still being written, scattered filler is a part
    # built badly. Say which one it is and let a person choose.
    if getattr(a, 'mixed', False):
        print('MIXED PARTS in %s:' % a.subject)
        for ch, cd in (j.get('chapters') or {}).items():
            for pn, pd in ((cd or {}).get('parts') or {}).items():
                rows = pd.get('lessons') or []
                if not rows:
                    continue
                marks = []
                for r in rows:
                    t = member_text(a.tree, a.subject, ch, pn, r.get('en') or '')
                    marks.append(bool(t) and is_stub(r, t))
                if not any(marks) or all(marks):
                    continue
                pos = [i + 1 for i, m in enumerate(marks) if m]
                tail = pos == list(range(len(rows) - len(pos) + 1, len(rows) + 1))
                print('  ch%-2s p%-2s %2d filler of %2d  at %s  %s' % (
                    ch, pn, len(pos), len(rows), pos,
                    'CONTIGUOUS TAIL - a part still being written' if tail else 'SCATTERED - built badly'))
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
