#!/usr/bin/env python3
"""ship_part 1.0 - one command a lane runs after building a part.

  pack_part.py  ->  merge_lessons.py  ->  finish_part.py

It stops at the first refusal and never continues past one: a half-shipped part is
worse than an unshipped one. It does NOT deploy. A lane ships a pack; the deploy is
an operation on the site, and a lane that can deploy is a lane that can take the
site down at 3am.

The refusal rules live in pack_part.py. This tool only calls it and obeys it.
"""
import argparse, json, os, re, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable or 'python3'


def run(script, args):
    cmd = [PY, os.path.join(HERE, script)] + args
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or '') + (p.stderr or '')
    return p.returncode, out


def say(text, indent='  '):
    for line in text.rstrip().splitlines():
        print(indent + line)


def pages_of(path, member):
    import fitz
    with zipfile.ZipFile(path) as z:
        d = z.read(member)
    doc = fitz.open(stream=d, filetype='pdf')
    n = doc.page_count
    doc.close()
    return n


def find_pack(tree, subj, ch, part):
    for root in ('packs', 'paid-packs'):
        for pat in ('%s-ch%s-p%s.zip', '%s_ch%s_p%s.zip'):
            p = os.path.join(tree, root, pat % (subj, ch, part))
            if os.path.isfile(p):
                return p
    return None


def main():
    ap = argparse.ArgumentParser(description='pack, merge and finish one part, stopping at the first refusal')
    ap.add_argument('--tree', required=True, help='site tree (holds packs/)')
    ap.add_argument('--src', help='build tree holding the built Lessons/*.pdf')
    ap.add_argument('--delivery', help='the delivery zip a lane sent; checked for its kit line and '
                                       'extracted, so the cut travels with the file it describes')
    ap.add_argument('--part', required=True, help='subject/chapter/part, e.g. micro/1/2')
    ap.add_argument('--apply', action='store_true', help='write; without it every stage is a rehearsal')
    ap.add_argument('--replace', default='', help='the lessons this build replaces, e.g. 1-7')
    ap.add_argument('--keep', default='', help='the live lessons left as they are, e.g. 8,9,10')
    ap.add_argument('--map', default='',
                    help='build lesson = live member it replaces, e.g. 1=13,2=14, for a part whose '
                         'member files are numbered differently from its catalogue rows')
    ap.add_argument('--accept-rows-diff', action='store_true',
                    help='proceed even though the pack holds a different number of lessons than the shard '
                         'lists rows for - only when you have added or removed the rows deliberately')
    a = ap.parse_args()

    if bool(a.src) == bool(a.delivery):
        print('STOPPED: give exactly one of --src (an unpacked build tree) or --delivery (the zip a lane sent)')
        return 2
    cut = None
    if a.delivery:
        sys.path.insert(0, HERE)
        from check_delivery import check as _check
        cut, why = _check(a.delivery)
        if not cut:
            print('STOPPED: %s - %s' % (os.path.basename(a.delivery), why))
            print('A delivery without its cut cannot be re-checked against a regression later. Ask the '
                  'lane for one line in its MANIFEST: "kit: 6.814 sha256 c4c54a9006624019".')
            return 10
        tmp = tempfile.mkdtemp(prefix='delivery-')
        zipfile.ZipFile(a.delivery).extractall(tmp)
        a.src = tmp
        print('DELIVERY %s  kit %s  (extracted to %s)' % (os.path.basename(a.delivery), cut, tmp))

    bits = a.part.split('/')
    if len(bits) != 3:
        print('STOPPED: --part must be subject/chapter/part, got %r' % a.part)
        return 2
    subj, ch, part = bits
    tree = os.path.abspath(a.tree)
    apply_flag = ['--apply'] if a.apply else []

    print('SHIP %s   tree %s   build %s%s' % (a.part, tree, a.src, '' if a.apply else '   [REHEARSAL]'))

    # 1. the pack - and every refusal it makes is final
    print('\n[1/3] pack_part')
    extra = []
    if a.replace:
        extra += ['--replace', a.replace]
    if a.keep:
        extra += ['--keep', a.keep]
    if a.map:
        extra += ['--map', a.map]
    rc, pack_out = run('pack_part.py', ['--tree', tree, '--src', a.src, '--part', a.part] + extra + apply_flag)
    say(pack_out)
    if rc != 0:
        print('\nSTOPPED at pack_part (exit %d). The merge and the finish did not run: a part whose pack '
              'was refused must not have its catalogue rows touched.' % rc)
        return rc

    pack = find_pack(tree, subj, ch, part)
    if not pack:
        print('\nSTOPPED: pack_part returned success but no pack for %s is under %s - refusing to merge '
              'against a file I cannot see' % (a.part, tree))
        return 6
    packed = re.findall(r'^PACKED (\S+)\s+(\d+) bytes\s+sha256 (\w+)', pack_out, re.M)
    zip_size, zip_sha = (packed[0][1], packed[0][2]) if packed else ('?', '?')
    if not packed and a.apply:
        print('\nSTOPPED: pack_part wrote nothing it named (no PACKED line) - refusing to treat that as a ship')
        return 7

    ident = re.search(r'identical to live: (\d+) of (\d+)', pack_out)
    ident_line = ('%s of %s identical to live' % (ident.group(1), ident.group(2))) if ident else 'not reported'

    # the shard is what the catalogue reads: a pack with more lessons than the shard has rows is a part
    # whose lessons exist and cannot be seen. That has now happened three times, so it is a stop.
    shard_p = os.path.join(tree, 'packs', 'index', '%s.json' % subj)
    pack_rows = len([n for n in zipfile.ZipFile(pack).namelist()
                     if n.startswith('Lessons/') and n.lower().endswith('_en.pdf')])
    shard_rows = None
    if os.path.isfile(shard_p):
        try:
            sh = json.load(open(shard_p, encoding='utf-8'))
            shard_rows = len(sh['chapters'][str(ch)]['parts'][str(part)].get('lessons') or [])
        except (KeyError, ValueError):
            shard_rows = None
    if shard_rows is not None and shard_rows != pack_rows and not a.accept_rows_diff:
        print('\nSTOPPED: the pack holds %d lesson(s) and %s lists %d row(s) for %s/%s/%s. The difference '
              'would be invisible in the catalogue. Add or remove the rows deliberately, then re-run with '
              '--accept-rows-diff.' % (pack_rows, os.path.basename(shard_p), shard_rows, subj, ch, part))
        return 9

    # 2. the merged document a student opens
    print('\n[2/3] merge_lessons')
    rc, out = run('merge_lessons.py', ['--tree', tree, '--parts', a.part] + ([] if a.apply else ['--dry']))
    say(out)
    if rc != 0:
        # merge_lessons refuses to write content-index.json itself: that file is generated at publish
        # time from the packs/index shards, and a tool that writes it fights the generator. The refusal
        # comes after the part document has been rebuilt, so it is the publish path's turn, not a stop.
        benign = (rc == 3 and 'content-index.json is generated at publish time' in out and 'MERGED:' in out)
        if benign:
            print('  note: the part document was rebuilt; content-index.json is the publish path\'s to '
                  'regenerate from the shards, so its guard refusal is expected here and is not a stop')
        else:
            print('\nSTOPPED at merge_lessons (exit %d). The finish did not run, so no catalogue row claims a '
                  'part document that was not rebuilt.' % rc)
            return rc

    merged = next((n for n in zipfile.ZipFile(pack).namelist() if n.lower() == 'merged_en.pdf'), None)
    if not merged:
        print('\nSTOPPED: %s carries no merged_EN.pdf' % os.path.basename(pack))
        return 8
    merged_pages = pages_of(pack, merged)

    # 3. the rows and the counts
    print('\n[3/3] finish_part')
    finish_benign = False
    fin_extra = (['--map', a.map] if getattr(a, 'map', '') else [])
    rc, out = run('finish_part.py', ['--tree', tree, '--subject', subj, '--chapter', ch, '--part', part] + fin_extra + apply_flag)
    say(out)
    if rc != 0:
        # Same guard, same reason: the shard is the source and content-index.json is generated from it at
        # publish time. It is harmless only when the shard already agrees - zero rows to change - because
        # finish_part writes the shard after the index step it refused.
        benign = (rc == 3 and 'content-index.json is generated at publish time' in out
                  and re.search(r'shard\s+:\s+0 row\(s\) updated', out))
        if benign:
            finish_benign = True
            print('  note: the shard already agrees with the pack (0 rows to change); content-index.json is '
                  'regenerated from the shards at publish time, so nothing is owed here')
        else:
            print('\nSTOPPED at finish_part (exit %d). The pack and the merge are written; the catalogue rows are '
                  'not, so this part is not shippable until that stage passes.' % rc)
            return rc

    refused = re.findall(r'REFUSED: (.+)', pack_out)
    print('\n--- summary ---')
    print('part           : %s' % a.part)
    print('pack           : %s  %s bytes  sha256 %s' % (os.path.basename(pack), zip_size, zip_sha))
    print('merged_EN.pdf  : %d pages' % merged_pages)
    print('kit            : %s' % (cut or 'not declared by the delivery'))
    print('packaging      : %s  (member bytes against the live pack - a PACKAGING check, never a proof)'
          % ident_line)
    print('lessons refused: %d%s' % (len(refused), (' - ' + '; '.join(refused)) if refused else ''))
    if not a.apply:
        rows_line = 'rehearsal, nothing written'
    elif finish_benign:
        rows_line = 'shard already agreed (0 rows to change); content-index regenerated at publish'
    else:
        rows_line = 'written by finish_part'
    print('rows + counts  : %s' % rows_line)
    print('deploy         : not done here, and not yours to do - hand the pack back')
    print('proof          : NOT PROVEN until the served bytes are fetched from the public URL and their')
    print('                 sha256 equals the source hash the manifest recorded. A member that matches')
    print('                 its own source inside the zip has proved only that it was packaged.')
    if not a.apply:
        print('\nREHEARSAL: nothing written. Re-run with --apply.')
        print('SHIPPED-REHEARSAL %s' % a.part)
        return 0
    print('SHIPPED %s' % a.part)
    return 0


if __name__ == '__main__':
    sys.exit(main())
