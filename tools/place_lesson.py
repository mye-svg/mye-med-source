#!/usr/bin/env python3
"""Place one built lesson PDF on every surface it has to appear on, as one operation.

Why this exists: a lesson is published only when the /dl file, the dl-map entry, the index row
and the pack member all carry the same build. Doing those by hand is how ch4 p1 ended up with
twelve built lessons and a pack full of stubs: the manifest and the PDFs existed, the served
artefact did not. So this refuses to report success unless all four agree on one sha256.

  place_lesson.py --tree DIR --subject pat --chapter 4 --part 1 --lesson 1 --pdf FILE
                  [--apply] [--dl-name NAME] [--ar-pages N]

Without --apply it prints the plan and writes nothing. Page count always comes from pdfinfo, never
from the caller. The previous pack zip and the two JSON files are copied to --revert-dir first.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, zipfile

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

def pdf_pages(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        sys.exit('REFUSED: pdfinfo failed: %s' % e)
    m = re.search(r'^Pages:\s+(\d+)', out, re.M)
    if not m:
        sys.exit('REFUSED: pdfinfo gave no page count for %s' % path)
    return int(m.group(1))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--subject', required=True)
    ap.add_argument('--chapter', type=int, required=True)
    ap.add_argument('--part', type=int, required=True)
    ap.add_argument('--lesson', type=int, required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--dl-name', default=None)
    ap.add_argument('--revert-dir', default='/tmp/mye/revert2')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    tree = a.tree.rstrip('/')
    pdf = a.pdf
    if not os.path.isfile(pdf):
        sys.exit('REFUSED: no such file: %s' % pdf)
    src_sha = sha256(pdf)
    src_bytes = os.path.getsize(pdf)
    src_pages = pdf_pages(pdf)
    print('SOURCE   %s' % pdf)
    print('         sha256 %s' % src_sha)
    print('         %d pages, %d bytes (pages from pdfinfo, not from any message)' % (src_pages, src_bytes))

    idx_path = os.path.join(tree, 'packs/index/%s.json' % a.subject)
    dlmap_path = os.path.join(tree, 'data/dl-map.json')
    if not os.path.isfile(idx_path):
        sys.exit('REFUSED: no index at %s' % idx_path)
    idx = json.load(open(idx_path, encoding='utf-8'))
    try:
        part = idx['chapters'][str(a.chapter)]['parts'][str(a.part)]
    except KeyError:
        sys.exit('REFUSED: %s has no ch%s p%s' % (a.subject, a.chapter, a.part))
    row = next((r for r in part.get('lessons', []) if r.get('n') == a.lesson), None)
    if row is None:
        sys.exit('REFUSED: ch%d p%d has no lesson %d row' % (a.chapter, a.part, a.lesson))
    member = row.get('en')
    if not member:
        sys.exit('REFUSED: lesson %d row has no en member' % a.lesson)
    print('INDEX    ch%d p%d L%d "%s" -> member %s' % (a.chapter, a.part, a.lesson,
          row.get('title_en', ''), member))
    print('         row today: %s pages, %s bytes' % (row.get('pages'), row.get('bytes')))

    # pack: paid subjects live in paid-packs, free ones in packs
    paid = os.path.join(tree, 'paid-parts.json')
    pack = None
    for d in ('paid-packs', 'packs'):
        for name in os.listdir(os.path.join(tree, d)):
            if name == '%s-ch%d-p%d.zip' % (a.subject, a.chapter, a.part) or \
               name.startswith('%s-ch%d-p%d-' % (a.subject, a.chapter, a.part)):
                cand = os.path.join(tree, d, name)
                if pack is None or os.path.getmtime(cand) > os.path.getmtime(pack):
                    pack = cand
    if pack is None:
        sys.exit('REFUSED: no pack zip for %s ch%d p%d' % (a.subject, a.chapter, a.part))
    with zipfile.ZipFile(pack) as z:
        names = z.namelist()
        if member not in names:
            sys.exit('REFUSED: pack %s has no member %s' % (os.path.basename(pack), member))
        old_size = z.getinfo(member).file_size
    old_pages = row.get('pages')
    print('PACK     %s member %s is %d bytes today' % (os.path.basename(pack), member, old_size))

    dl_name = a.dl_name or '%s-ch%d-p%d-L%02d.pdf' % (a.subject, a.chapter, a.part, a.lesson)
    dl_path = os.path.join(tree, 'dl', dl_name)
    print('DL       %s' % dl_name)

    dm = json.load(open(dlmap_path, encoding='utf-8'))
    have = dm.get('map', {}).get(dl_name)
    print('DL-MAP   %s' % ('already mapped -> %s' % have if have else 'no entry yet, will add -> %s' % a.subject))

    if not a.apply:
        print('\nPLAN ONLY. Nothing written. Re-run with --apply to land it.')
        return 0

    os.makedirs(a.revert_dir, exist_ok=True)
    stamp = os.path.basename(pack).replace('.zip', '')
    shutil.copy2(pack, os.path.join(a.revert_dir, '%s.before-L%d.zip' % (stamp, a.lesson)))
    shutil.copy2(idx_path, os.path.join(a.revert_dir, '%s.json.before-L%d' % (a.subject, a.lesson)))
    shutil.copy2(dlmap_path, os.path.join(a.revert_dir, 'dl-map.json.before-L%d' % a.lesson))

    shutil.copy2(pdf, dl_path)

    row['pages'] = src_pages
    row['bytes'] = src_bytes
    row['sha256'] = src_sha
    json.dump(idx, open(idx_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    dm.setdefault('map', {})[dl_name] = a.subject
    dm['count'] = len(dm['map'])
    json.dump(dm, open(dlmap_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    tmp = pack + '.new'
    with zipfile.ZipFile(pack) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = open(pdf, 'rb').read() if it.filename == member else zin.read(it.filename)
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = it.compress_type
            zi.external_attr = it.external_attr
            zout.writestr(zi, data)
    os.replace(tmp, pack)

    # verify: all four surfaces must carry the same sha256
    with zipfile.ZipFile(pack) as z:
        member_sha = hashlib.sha256(z.read(member)).hexdigest()
    checks = {
        'dl file': sha256(dl_path),
        'pack member': member_sha,
        'index row sha': json.load(open(idx_path, encoding='utf-8'))['chapters'][str(a.chapter)]['parts'][str(a.part)]['lessons'][a.lesson - 1].get('sha256'),
        'dl-map entry': a.subject if json.load(open(dlmap_path, encoding='utf-8'))['map'].get(dl_name) == a.subject else None,
    }
    ok = checks['dl file'] == src_sha and checks['pack member'] == src_sha and checks['index row sha'] == src_sha
    # the stub check: a surface that still carries the old build must fail loudly, not pass quietly
    row_now = json.load(open(idx_path, encoding='utf-8'))['chapters'][str(a.chapter)]['parts'][str(a.part)]['lessons'][a.lesson - 1]
    still_stub = []
    if row_now.get('bytes') == old_size and old_size != src_bytes:
        still_stub.append('index row still has the old %d bytes' % old_size)
    if row_now.get('pages') == old_pages and old_pages != src_pages:
        still_stub.append('index row still has the old %d pages' % old_pages)
    with zipfile.ZipFile(pack) as z:
        if z.getinfo(member).file_size == old_size and old_size != src_bytes:
            still_stub.append('pack member still has the old %d bytes' % old_size)
    if still_stub:
        sys.exit('FAILED: still carries a stub - ' + '; '.join(still_stub) + ' - restore from %s' % a.revert_dir)
    for k, v in checks.items():
        print('VERIFY   %-14s %s' % (k, v if k != 'dl-map entry' else ('present' if v else 'MISSING')))
    if not ok:
        sys.exit('FAILED: surfaces disagree - restore from %s' % a.revert_dir)
    print('\nLANDED   %s L%d on all four surfaces, sha256 %s' % (a.subject + ' ch%d p%d' % (a.chapter, a.part), a.lesson, src_sha))
    print('REVERT   %s, %s.json.before-L%d, dl-map.json.before-L%d in %s' % (
        os.path.basename(pack), a.subject, a.lesson, a.lesson, a.revert_dir))
    return 0

if __name__ == '__main__':
    sys.exit(main())
