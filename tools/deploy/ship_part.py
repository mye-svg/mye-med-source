#!/usr/bin/env python3
"""ship_part 1.0 - one command a lane runs after building a part.

  pack_part.py  ->  merge_lessons.py  ->  finish_part.py

It stops at the first refusal and never continues past one: a half-shipped part is
worse than an unshipped one. It does NOT deploy. A lane ships a pack; the deploy is
an operation on the site, and a lane that can deploy is a lane that can take the
site down at 3am.

The refusal rules live in pack_part.py. This tool only calls it and obeys it.
"""
import argparse, os, re, subprocess, sys, zipfile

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
    ap.add_argument('--src', required=True, help='build tree holding the built Lessons/*.pdf')
    ap.add_argument('--part', required=True, help='subject/chapter/part, e.g. micro/1/2')
    ap.add_argument('--apply', action='store_true', help='write; without it every stage is a rehearsal')
    a = ap.parse_args()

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
    rc, pack_out = run('pack_part.py', ['--tree', tree, '--src', a.src, '--part', a.part] + apply_flag)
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

    # 2. the merged document a student opens
    print('\n[2/3] merge_lessons')
    rc, out = run('merge_lessons.py', ['--tree', tree, '--parts', a.part] + ([] if a.apply else ['--dry']))
    say(out)
    if rc != 0:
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
    rc, out = run('finish_part.py', ['--tree', tree, '--subject', subj, '--chapter', ch, '--part', part] + apply_flag)
    say(out)
    if rc != 0:
        print('\nSTOPPED at finish_part (exit %d). The pack and the merge are written; the catalogue rows are '
              'not, so this part is not shippable until that stage passes.' % rc)
        return rc

    refused = re.findall(r'REFUSED: (.+)', pack_out)
    print('\n--- summary ---')
    print('part           : %s' % a.part)
    print('pack           : %s  %s bytes  sha256 %s' % (os.path.basename(pack), zip_size, zip_sha))
    print('merged_EN.pdf  : %d pages' % merged_pages)
    print('lessons refused: %d%s' % (len(refused), (' - ' + '; '.join(refused)) if refused else ''))
    print('rows + counts  : %s' % ('written by finish_part' if a.apply else 'rehearsal, nothing written'))
    print('deploy         : not done here, and not yours to do - hand the pack back')
    if not a.apply:
        print('\nREHEARSAL: nothing written. Re-run with --apply.')
        print('SHIPPED-REHEARSAL %s' % a.part)
        return 0
    print('SHIPPED %s' % a.part)
    return 0


if __name__ == '__main__':
    sys.exit(main())
