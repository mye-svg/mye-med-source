#!/usr/bin/env python3
"""Refuse a deploy when a part's merged_EN.pdf is not a merge of its own lessons.

Two faults this catches, both seen on 13-14 Dec 2026:

  1. merged_EN.pdf is missing while the part holds real lessons. The pack then serves
     nothing for the part document.
  2. merged_EN.pdf is a byte copy of 1_Explanation_EN.pdf and smaller than the sum of the
     part's lessons. The part a student opens is the table of contents, and the eighteen
     lessons it holds are unreachable. phys ch3 p3 was reported this way from a lane's copy;
     the tree was clean, but nothing in the tree would have said so.

It WARNS, and does not block, on the two shapes that are not student-facing faults yet:
  * a stub part (every English member 2 pages or fewer) whose merge is the contents page -
    there is no content to hide until the lessons are built;
  * a merge that is correct but whose explanation slot is a byte copy of the whole merge.

Reads every zip in packs/ and paid-packs/. Prints what it measured on this run, so a pass
says what it compared.
"""
import argparse, hashlib, io, json, os, re, sys, zipfile

DUPSUF = re.compile(r'-[0-9a-f]{8}\.zip$')


def pages(data):
    try:
        from pypdf import PdfReader
        return len(PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--known', default='', help='tracked known-issues.json; a matched FAIL prints KNOWN and does not refuse')
    ap.add_argument('--json-out', default='')
    a = ap.parse_args()

    zips = []
    for base in ('packs', 'paid-packs'):
        d = os.path.join(a.tree, base)
        if os.path.isdir(d):
            zips.extend(sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith('.zip')))
    canonical = [z for z in zips if not DUPSUF.search(os.path.basename(z))]

    # 16 Dec 2026: a part may ship with no merged document at all when its index accounts for
    # every lesson - each row resolves to a member this pack carries or to a /dl/ name. That is
    # the per-lesson shape a paid part too big to merge publishes in, and the /pf/ door answers
    # with a contents page listing the pack's lessons instead of a document. The rule is about
    # the index accounting for every lesson, not about the document being optional: a pack that
    # simply loses its merged_EN.pdf with rows pointing at nothing still fails below.
    idx = {}
    idxdir = os.path.join(a.tree, 'packs', 'index')
    if os.path.isdir(idxdir):
        for fn in sorted(os.listdir(idxdir)):
            if not fn.endswith('.json'):
                continue
            sid = fn[:-5]
            try:
                j = json.load(open(os.path.join(idxdir, fn), encoding='utf-8'))
            except Exception:
                continue
            for ck, cv in ((j.get('chapters') or {}).items()):
                for pk, pv in ((cv or {}).get('parts') or {}).items():
                    rows = [r for r in (pv or {}).get('lessons') or [] if isinstance(r, dict)]
                    idx[(sid, str(ck), str(pk))] = [str(r.get('en') or '') for r in rows]

    fails, warns, checked = [], [], 0
    for zp in canonical:
        name = os.path.relpath(zp, a.tree)
        try:
            with open(zp, 'rb') as fh:
                raw = fh.read()
            z = zipfile.ZipFile(io.BytesIO(raw))
            names = [n for n in z.namelist() if n.lower().endswith('.pdf')]
            en = {}
            for n in names:
                if n.startswith('Lessons/') and '_AR' not in n.upper():
                    p = pages(z.read(n))
                    if p:
                        en[n] = p
            if not en:
                continue
            checked += 1
            # The part document may be named merged_EN.pdf or <Subject>_ChN_PartM_Merged_EN.pdf.
            # anat-ch1-p1 and anat-ch1-p2 ship only the long form, and requiring the short one
            # refused two sound parts (545 pages served, measured 14 Dec 2026) on a filename.
            # Exact name first, then the long form; a pack with neither is still a refusal.
            # The route serves the extracted directory when a part ships both ways: /pf picks
            # the directory's merged_EN.pdf, so grading the zip grades a file no student gets.
            # anat-ch1-p1 was refused on 14 Dec 2026 for having "no merged_EN.pdf" while a
            # 545-page merged sat in the directory the site serves at 11,652,588 bytes.
            # Directory first, zip second - the same precedence check_served.py's merged_source
            # uses. A part with a merged in neither place is still refused.
            m = re.match(r'^(.*)-ch(\d+)-p(\d+)\.zip$', os.path.basename(zp))
            dir_merged = None
            if m:
                cand = os.path.join(os.path.dirname(zp), m.group(1), 'ch%s' % m.group(2),
                                    'p%s' % m.group(3), 'merged_EN.pdf')
                if os.path.isfile(cand):
                    dir_merged = cand
            if dir_merged:
                merged_raw = open(dir_merged, 'rb').read()
                merged_pages = pages(merged_raw)
                total = sum(en.values())
                if merged_pages is not None and merged_pages != total:
                    warns.append('%s: merge %d pp against %d pages of lessons (directory copy)'
                                 % (name, merged_pages, total))
                continue
            merged_raw = z.read('merged_EN.pdf') if 'merged_EN.pdf' in names else None
            merged_pages = pages(merged_raw) if merged_raw is not None else None
            total = sum(en.values())
            real = max(en.values()) > 2
            exp = z.read('1_Explanation_EN.pdf') if '1_Explanation_EN.pdf' in names else None

            if merged_raw is None:
                served = None
                if m:
                    rows = idx.get((m.group(1), str(int(m.group(2))), str(int(m.group(3)))))
                    if rows:
                        if all(r.startswith('/dl/') or r in names for r in rows):
                            served = len(rows)
                if served is not None:
                    warns.append('%s: no merged_EN.pdf; index accounts for all %d lessons, served one file at a time'
                                 % (name, served))
                elif real:
                    fails.append('%s: %d real lessons (%d pages) and no merged_EN.pdf' % (name, len(en), total))
                else:
                    warns.append('%s: stub part, no merged_EN.pdf' % name)
                continue
            if exp is not None and hashlib.md5(merged_raw).hexdigest() == hashlib.md5(exp).hexdigest():
                if merged_pages is not None and merged_pages < total:
                    if real:
                        fails.append('%s: merged_EN.pdf IS the explanation file (%d pp) while the part holds %d lessons of %d pages'
                                     % (name, merged_pages, len(en), total))
                    else:
                        warns.append('%s: stub part, merge is the contents page (%d pp over %d pages of stubs)'
                                     % (name, merged_pages, total))
                elif merged_pages == total:
                    warns.append('%s: merge equals its lessons exactly (%d pp) but 1_Explanation_EN.pdf is a byte copy of it'
                                 % (name, merged_pages))
                else:
                    warns.append('%s: merge is %d pp against %d pages of lessons and is a byte copy of 1_Explanation_EN.pdf'
                                 % (name, merged_pages, total))
                continue
            if merged_pages is not None and merged_pages != total:
                warns.append('%s: merge %d pp against %d pages of lessons' % (name, merged_pages, total))

        except Exception as e:
            fails.append('%s: unreadable (%s)' % (name, e))

    known=[]
    if a.known:
        try:
            known=json.load(open(a.known, encoding='utf-8'))
        except Exception as e:
            print('KNOWN ISSUES: %s unreadable (%s) - every problem counts as blocking' % (a.known, e))
            known=[]
    def known_for(rel, msg):
        for k in known:
            if k.get('part') and k['part'] not in rel:
                continue
            if any(m.lower() in msg.lower() for m in (k.get('match') or [])):
                return k.get('todo') or 'untracked'
        return None
    still=[]
    for f in fails:
        todo=known_for(f, f)
        if todo:
            print('  KNOWN (tracked, not blocking): %s [%s]' % (f, todo))
        else:
            still.append(f)
    fails=still
    print('merged identity: %d canonical packs checked, %d refusals, %d warnings'
          % (checked, len(fails), len(warns)))
    for w in warns[:20]:
        print('  WARN  ' + w)
    if len(warns) > 20:
        print('  WARN  ... %d more' % (len(warns) - 20))
    for f in fails:
        print('  FAIL  ' + f)
    if a.json_out:
        json.dump({'checked': checked, 'fails': fails, 'warns': warns}, open(a.json_out, 'w'))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
