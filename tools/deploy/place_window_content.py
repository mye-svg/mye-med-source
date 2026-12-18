#!/usr/bin/env python3
"""Place a window's content into the deploy tree: lesson files into packs, chapters into notes/.

Two rules from the owner and from tonight's faults:
  - nothing is deleted: a chapter gets a new file beside the old one and the link moves to it;
  - a number in a file name is a position until the part's own member list says otherwise, so the
    member is resolved by tools/deploy/check_window_placement.py's rule, never by the name.

Every pack is rewritten member by member, byte for byte, with only the target member's bytes changed
and a new member appended where the part does not hold that lesson yet. content-index.json rows are
edited as rows, and notes/books.json rows carry the new file, page count and size.

    tools/deploy/place_window_content.py --doc docs/window-content-20261214.md --tree /tmp/msk22 [--apply]
"""
import argparse, hashlib, json, os, re, shutil, sys, tempfile, zipfile
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from index.guard import require_index_write

SUBJ = {'path': 'pat', 'clin': 'pgclinicalpathology', 'pgclin': 'pgclinicalpathology',
        'chest': 'pgchest', 'fami': 'pgfamilymedicine',
        # the paediatrics lane names its files paed-*, the site's subject key is peds
        'paed': 'peds', 'paeds': 'peds'}
NAME = re.compile(r'([a-z]+)-ch(\d+)-p(\d+)-L(\d+)|([a-z]+)-ch(\d+)-p(\d+)-(\d+)|([a-z]+)-ch(\d+)-L(\d+)', re.I)
BOOK = re.compile(r'^MYE-(pat|pharm)-ch(\d+)', re.I)
HELD = re.compile(r'\|\s*HELD\b')


def lesson_no(n):
    b = n.split('/')[-1]
    for pat in (r'_L(\d{1,3})(?:_|\.|$)', r'-L(\d{1,3})\.pdf$', r'^L(\d{1,3})[_.]'):
        m = re.search(pat, b, re.I)
        if m:
            return int(m.group(1))
    return None


def pack_for(tree, subj, ch, part):
    for cand in ('packs/%s-ch%s-p%s.zip' % (subj, ch, part), 'paid-packs/%s-ch%s-p%s.zip' % (subj, ch, part)):
        p = os.path.join(tree, cand)
        if os.path.exists(p):
            return p
    return None


def members_of(zpath):
    """One member per lesson number, preferring the English file: a part ships EN and AR under the
    same number, and writing the English lesson over the Arabic one would be a silent loss."""
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.pdf')]
    best = {}
    for n in names:
        k = lesson_no(n)
        if not k:
            continue
        rank = 0 if re.search(r'_EN\.pdf$', n, re.I) else (2 if re.search(r'_AR', n, re.I) else 1)
        if k not in best or rank < best[k][0]:
            best[k] = (rank, n)
    return {k: v[1] for k, v in best.items()}


def free_name(zpath, name):
    """Never let an add land on an existing member. A part can hold a chapter-level L1_EN.pdf that no
    row points at; adding lesson 1 over it would destroy the only copy of that overview."""
    with zipfile.ZipFile(zpath) as z:
        present = set(z.namelist())
    if name not in present:
        return name
    for i in range(2, 100):
        cand = re.sub(r'_EN\.pdf$', '_v%d_EN.pdf' % i, name)
        if cand == name:
            cand = re.sub(r'\.pdf$', '_v%d.pdf' % i, name)
        if cand not in present:
            return cand
    raise SystemExit('no free member name for %s' % name)


def new_member_name(zpath, num):
    """Follow the pack's own naming, including its zero padding, so a new member looks like its
    neighbours: a part whose members are L1_EN.pdf must not gain an L04_EN.pdf."""
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.pdf')]
    for n in names:
        m = re.match(r'(.*/)?L(\d{1,3})_EN\.pdf$', n, re.I)
        if m:
            width = len(m.group(2))
            return '%sL%0*d_EN.pdf' % (m.group(1) or '', width, num)
    for n in names:
        m = re.match(r'(.*/)?L(\d{1,3})\.pdf$', n, re.I)
        if m:
            width = len(m.group(2))
            return '%sL%0*d.pdf' % (m.group(1) or '', width, num)
    return 'Lessons/L%d_EN.pdf' % num


def rewrite_pack(zpath, member_path, data, add=False):
    fd, tmp = tempfile.mkstemp(suffix='.zip'); os.close(fd)
    with zipfile.ZipFile(zpath) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for info in zin.infolist():
            payload = data if info.filename == member_path else zin.read(info.filename)
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, payload)
        if add:
            zi = zipfile.ZipInfo(member_path, date_time=(2026, 12, 14, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, data)
    os.replace(tmp, zpath)



def place_book(tree, downloads, op):
    """Put a chapter beside the old one and move the link to the new file. Nothing is deleted.

    books.json is the only place a notes chapter is addressed from: content-index.json carries no
    notes reference at all. A row is {n, t, ar, p, f, s}, and the three fields that must move with a
    new build are f (the file), p (its page count) and s (its size as the reader prints it). A row
    whose page count still describes the file it no longer points at is the fault this exists to
    prevent: the chapter reads as having grown with nothing declaring why.
    """
    src = os.path.join(downloads, op['file'])
    if not os.path.exists(src):
        raise SystemExit('BOOK REFUSED: %s is not on disk' % src)
    dst_dir = os.path.join(tree, 'notes')
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, op['file'])
    if os.path.abspath(src) != os.path.abspath(dst):
        shutil.copy2(src, dst)
    data = open(dst, 'rb').read()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from merge_lessons import pages as count_pages
    n = count_pages(data)
    if n is None or n <= 0:
        raise SystemExit('BOOK REFUSED: cannot count the pages of %s' % dst)
    size = '%.1f MB' % (len(data) / 1e6)
    bpath = os.path.join(tree, 'notes', 'books.json')
    books = json.load(open(bpath, encoding='utf-8'))
    hit = None
    for subj in books.get('subjects', []):
        if subj.get('id') != op['subj']:
            continue
        for ch in subj.get('chapters', []):
            if ch.get('n') == op['ch']:
                hit = ch
    if hit is None:
        raise SystemExit('BOOK REFUSED: books.json has no %s chapter %d' % (op['subj'], op['ch']))
    was = (hit.get('f'), hit.get('p'), hit.get('s'))
    hit['f'] = 'notes/' + op['file']
    hit['p'] = n
    hit['s'] = size
    tmp = bpath + '.tmp'
    json.dump(books, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.load(open(tmp, encoding='utf-8'))          # re-read before it replaces the real file
    os.replace(tmp, bpath)
    print('  BOOK %s -> notes/%s  %d pages  %s  (was %s, %s pages, %s)' % (
        op['file'], op['file'], n, size, was[0], was[1], was[2]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc', required=True)
    ap.add_argument('--tree', required=True)
    ap.add_argument('--downloads', default='/downloads')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    idx_path = os.path.join(a.tree, 'content-index.json')
    idx = json.load(open(idx_path, encoding='utf-8'))
    plan = []
    for line in open(a.doc, encoding='utf-8'):
        if not line.strip().startswith('|') or 'WITHDRAWN' in line or HELD.search(line):
            continue
        first = line.strip().strip('|').split('|')[0]
        m = re.search(r'([A-Za-z0-9._\-]+\.(?:pdf|zip))', first)
        if not m:
            continue
        f = m.group(1)
        if f in [p['file'] for p in plan]:
            continue
        plan.append({'file': f, 'force_add': 'ADD-ONLY' in line})
    # A lesson handed over as a package is placed by the PDF inside it, not by the package.
    expanded = []
    for p in plan:
        f = p['file']
        if f.lower().endswith('.zip'):
            with zipfile.ZipFile(os.path.join(a.downloads, f)) as z:
                inner = [n for n in z.namelist() if n.lower().endswith('.pdf')]
            if inner:
                # A package can carry several lesson folders (5/1 L1 and L2 arrived together), so every
                # PDF inside is placed on its own rather than the package being skipped.
                for name in inner:
                    expanded.append({'file': os.path.basename(name), 'in_zip': os.path.join(a.downloads, f),
                                     'inner': name})
                continue
            expanded.append({'file': f, 'unexpanded': True}); continue
        expanded.append(p)
    plan = expanded
    # The list is the one artefact whose loss costs a night: a truncated file parses to almost nothing
    # and a placer that trusts it would report a successful window with nothing in it.
    if len(plan) < 10:
        print('REFUSING: the list parsed to %d rows, which is not a window list. Nothing written.' % len(plan))
        return 2
    ops = []
    for p in plan:
        f = p['file']
        src = os.path.join(a.downloads, f)
        if p.get('unexpanded'):
            ops.append({'kind': 'unexpanded-zip', 'file': f}); continue
        if p.get('in_zip'):
            pass
        if BOOK.match(f):
            mb = BOOK.match(f)
            ops.append({'kind': 'book', 'file': f, 'subj': mb.group(1).lower(), 'ch': int(mb.group(2))})
            continue
        m = NAME.match(f)
        if not m:
            ops.append({'kind': 'unknown', 'file': f}); continue
        g = m.groups()
        if g[0]:
            subj, ch, part, num = g[0], g[1], g[2], int(g[3])
        elif g[4]:
            subj, ch, part, num = g[4], g[5], g[6], int(g[7])
        else:
            subj, ch, part, num = g[8], g[9], None, int(g[10])
        s = SUBJ.get(subj, subj)
        if part is None:
            holder = None
            for d in ('packs', 'paid-packs'):
                base = os.path.join(a.tree, d)
                if not os.path.isdir(base):
                    continue
                for n in sorted(os.listdir(base)):
                    if not (n.startswith('%s-ch%s-p' % (s, ch)) and n.endswith('.zip')):
                        continue
                    zp = os.path.join(base, n)
                    if num in members_of(zp):
                        holder = (zp, n.split('-p')[-1].split('.')[0])
                        break
                if holder:
                    break
            if not holder:
                ops.append({'kind': 'chapter-level', 'file': f}); continue
            part = holder[1]
            zp = holder[0]
            mem = members_of(zp)
            ops.append({'kind': 'replace', 'file': f, 'pack': zp, 'member': mem[num], 'subj': s,
                        'ch': ch, 'part': part, 'pos': num})
            continue
        zp = pack_for(a.tree, s, ch, part)
        if not zp:
            ops.append({'kind': 'no-pack', 'file': f}); continue
        mem = members_of(zp)
        extra = {'in_zip': p.get('in_zip'), 'inner': p.get('inner')}
        if p.get('force_add'):
            ops.append(dict({'kind': 'add', 'file': f, 'pack': zp,
                             'member': free_name(zp, new_member_name(zp, num)),
                             'subj': s, 'ch': ch, 'part': part, 'pos': num}, **extra))
            continue
        if num in mem:
            ops.append(dict({'kind': 'replace', 'file': f, 'pack': zp, 'member': mem[num], 'subj': s,
                             'ch': ch, 'part': part, 'pos': num}, **extra))
        elif mem and 1 <= num <= len(mem):
            target = sorted(mem)[num - 1]
            ops.append(dict({'kind': 'replace-position', 'file': f, 'pack': zp, 'member': mem[target],
                             'subj': s, 'ch': ch, 'part': part, 'pos': num}, **extra))
        else:
            ops.append(dict({'kind': 'add', 'file': f, 'pack': zp, 'member': new_member_name(zp, num),
                             'subj': s, 'ch': ch, 'part': part, 'pos': num}, **extra))
    # Two packages can carry the same lesson (5/1 arrived as L1-L2 and then as L1-L3), so the same
    # member would be written twice. Keep the first op per pack+member.
    seen_ops = set(); unique = []
    for o in ops:
        key = (o.get('pack'), o.get('member'))
        if key[0] and key in seen_ops:
            continue
        seen_ops.add(key); unique.append(o)
    if len(unique) != len(ops):
        print('dropped %d duplicate operation(s)' % (len(ops) - len(unique)))
    ops = unique
    for o in ops:
        print('%-16s %-46s %s' % (o['kind'], o['file'][:46], o.get('member', '')))
    if not a.apply:
        print('\nDRY RUN: nothing written. %d operations.' % len(ops))
        return 0
    placed_books = 0
    for o in ops:
        if o['kind'] == 'book':
            place_book(a.tree, a.downloads, o)
            placed_books += 1
            continue
        if o['kind'] in ('replace', 'replace-position', 'add'):
            if o.get('in_zip'):
                with zipfile.ZipFile(o['in_zip']) as z:
                    data = z.read(o['inner'])
            else:
                data = open(os.path.join(a.downloads, o['file']), 'rb').read()
            rewrite_pack(o['pack'], o['member'], data, add=(o['kind'] == 'add'))
            part = idx['subjects'][o['subj']]['chapters'][o['ch']]['parts'][o['part']]
            for row in part.get('lessons', []):
                if row.get('n') == o['pos']:
                    row['en'] = o['member']
    require_index_write('place_window_content.py', idx_path)
    json.dump(idx, open(idx_path, 'w', encoding='utf-8'), ensure_ascii=False)
    print('applied %d operations (%d book chapter(s) copied and linked)' % (len(ops), placed_books))
    return 0


if __name__ == '__main__':
    sys.exit(main())
