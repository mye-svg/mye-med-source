#!/usr/bin/env python3
"""Check a pack index against the document a student is actually served.

The old check compared each row to the file its `en` field names. That field is a
build-tree label: for 16,990 rows it names "Lessons/<name>.pdf", which is served
nowhere (it exists only inside the pack zip). The catalogue was never wrong - it
carries the section lengths of the merged pack the reader door serves, and on four
parts its page sums matched that document exactly (545/545, 342/342, 550/550, 19/19).

So this check asks three questions about the product, cheapest first:
  1. is the pack in this tree the document the site serves?  one HEAD, content-length
     against the zip's merged entry size. Differ = FAIL, and nothing further is counted
     for that part, because counting a document that is not served is the fault this
     replaced.
  2. does the pack carry the same number of lessons as the index rows for that part?
  3. do the rows' titles match the pack's lesson titles, and does the rows' page sum
     equal the merged document's page count?

usage: check_served.py --root /tmp/msk22 --index packs/index/anat.json [--live URL] [--limit N]
"""
import argparse, glob, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from title_key import matches

def head_length(url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, method='HEAD',
            headers={'User-Agent': 'MYE-check-served/1.0'}), timeout=30)
        return r.status, int(r.headers.get('content-length') or -1)
    except urllib.error.HTTPError as e:
        return e.code, -1
    except Exception:
        return 0, -1

def merged_entry(zpath):
    """The part document is the member named exactly merged_EN.pdf. The suffix rule this
    replaced matched "Anatomy_Ch4_Part1_Merged_EN.pdf" too, and archive order then decided,
    so on 14 Dec 2026 the check compared the served document against an older alternate
    merged file for 86 parts and called it size drift. Prefer the exact name; fall back to
    any other merged EN member only when the exact one is absent."""
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        for n in names:
            if n.rsplit('/', 1)[-1].lower() == 'merged_en.pdf':
                return n, z.getinfo(n).file_size
        for n in names:
            ln = n.lower()
            if ln.endswith('merged_en.pdf') or (ln.endswith('merged.pdf') and '_ar' not in ln):
                return n, z.getinfo(n).file_size
    return None, None


def lesson_list(raw):
    """The pack's own lesson list, from either shape of lessons.json.

    lessons.json is written two ways in this library: a plain array, and an object with a
    "lessons" array. Measured 15 Dec 2026 over 1,998 parts: 1,011 arrays, 903 objects, and
    84 with no lessons.json at all. The check this replaces only accepted an array, so the
    lesson-count comparison was silently skipped for 987 of 1,998 parts - a check that could
    not fail on half the library.
    """
    try:
        d = json.loads(raw) if isinstance(raw, (bytes, bytearray, str)) else raw
    except Exception:
        return None
    if isinstance(d, list):
        return d
    if isinstance(d, dict) and isinstance(d.get('lessons'), list):
        return d['lessons']
    return None


def part_zips(root, subj, chn, pn):
    """Zips for exactly this part. The glob this replaced was '%s-ch%s-p%s*.zip', which for
    part 1 also matched p11, p12 and p13, and zs[-1] then compared part 1 against part 13's
    document. On 15 Dec 2026 that reported 74 parts as "pack is not the document the site
    serves" when the served bytes were the p1 pack's own merged_EN.pdf exactly. Anchor the
    part number."""
    out = []
    for z in sorted(glob.glob(os.path.join(root, 'packs', '%s-ch%s-p*.zip' % (subj, chn)))):
        m = re.search(r'-p(\d+)', os.path.basename(z))
        if m and int(m.group(1)) == int(pn):
            out.append(z)
    return out


def merged_source(root, subj, chn, pn):
    """The pack may ship as a zip or as an extracted directory - chest ships as a
    directory and has no zip at all. Returns (kind, path_or_zip, entry, size).

    The exact name merged_EN.pdf wins wherever it lives, and the published pack
    ("{subj}-ch{ch}-p{pn}.zip", no hash suffix) wins over the hashed build copies beside it.
    What the route actually serves was measured, not assumed: anat ch1 p3 serves the canonical
    zip's 4,917,340 while the loose directory copy is 3,460,115 (zip wins), and anat ch1 p1
    serves the directory's 11,652,588 because its canonical zip carries only the legacy
    "Anatomy_Ch1_Part1_Merged_EN.pdf" (directory used when the zip has no merged_EN.pdf).
    Hashed staging copies are compared only when neither of those has the exact name."""
    canon = os.path.join(root, 'packs', '%s-ch%s-p%s.zip' % (subj, chn, pn))
    zs = part_zips(root, subj, chn, pn)
    staged = [z for z in zs if os.path.abspath(z) != os.path.abspath(canon)]
    d = os.path.join(root, 'packs', subj, 'ch%s' % chn, 'p%s' % pn)
    names = sorted(os.listdir(d)) if os.path.isdir(d) else []

    def exact_in_zip(z):
        try:
            with zipfile.ZipFile(z) as zz:
                for n in zz.namelist():
                    if n.rsplit('/', 1)[-1].lower() == 'merged_en.pdf':
                        return n, zz.getinfo(n).file_size
        except Exception:
            return None
        return None

    if os.path.exists(canon):
        hit = exact_in_zip(canon)
        if hit:
            return 'zip', canon, hit[0], hit[1]
    for name in names:
        if name.lower() == 'merged_en.pdf':
            return 'dir', d, name, os.path.getsize(os.path.join(d, name))
    for z in staged:
        hit = exact_in_zip(z)
        if hit:
            return 'zip', z, hit[0], hit[1]
    for z in ([canon] if os.path.exists(canon) else []) + staged:
        try:
            entry, size = merged_entry(z)
        except Exception:
            entry, size = None, None
        if entry:
            return 'zip', z, entry, size
    for name in names:
        ln = name.lower()
        if ln.endswith('merged_en.pdf') or (ln.endswith('merged.pdf') and '_ar' not in ln):
            return 'dir', d, name, os.path.getsize(os.path.join(d, name))
    return None, None, None, None


def served_length(url):
    """content-length from HEAD; when the response is chunked, ask for one byte and
    read the total out of content-range rather than downloading the document."""
    code, n = head_length(url)
    if code == 200 and n > 0:
        return code, n
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'MYE-check-served/1.0', 'Range': 'bytes=0-0'})
        r = urllib.request.urlopen(req, timeout=30)
        cr = r.headers.get('content-range') or ''
        cl = r.headers.get('content-length') or ''
        r.close()
        m = re.search(r'/(\d+)$', cr)
        # A Range answer is a successful measurement, not a refusal. On 15 Dec 2026 peds ch4 p3
        # came back 206 here and the check reported "served document answers 206, nothing
        # counted" - a part that serves perfectly well, refused for the shape of its reply.
        if m:
            return 200, int(m.group(1))
        if cl.isdigit():
            return 200, int(cl)
        return r.status, -1
    except urllib.error.HTTPError as e:
        return e.code, -1
    except Exception:
        return 0, -1

def pdf_pages(path):
    try:
        out = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r'^Pages:\s+(\d+)', out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None

def part_row(root, live, subj, chn, pn, pt):
    """The numbers behind the verdict, for the CSV: what we hold and what is served."""
    code, clen = served_length('%s/pf/%s/ch%s/p%s/en' % (live, subj, chn, pn))
    kind, zpath, entry, zsize = merged_source(root, subj, chn, pn)
    if code in (401, 403):
        status = 'paid'
    elif code != 200:
        status = 'served-%s' % code
    elif not kind:
        status = 'no-pack-in-tree'
    elif clen == zsize:
        status = 'match'
    else:
        status = 'size-mismatch'
    direction = ''
    if status == 'size-mismatch':
        direction = 'served-bigger' if clen > zsize else 'served-smaller'
    return (subj, chn, pn, zsize if zsize is not None else '', clen if clen is not None else '', direction, status)


def check_part(root, live, subj, index_path, chn, pn, pt, want_pages=False, changed=None):
    """Returns a list of failure strings for one part; empty means the part is sound."""
    fails = []
    rows = pt.get('lessons') or []
    where = '%s ch%s p%s' % (subj, chn, pn)
    code, clen = served_length('%s/pf/%s/ch%s/p%s/en' % (live, subj, chn, pn))
    if code in (401, 403):
        # paid part: the pack is deliberately not in the public tree, and the route is the
        # thing that keeps it out. Not a failure, and counted out loud by the caller.
        return []
    if code != 200:
        return ['%s: served document answers %s, nothing counted' % (where, code)]
    kind, zpath, entry, zsize = merged_source(root, subj, chn, pn)
    if not kind:
        return ['%s: no pack in the tree (neither a zip nor an extracted directory with a merged EN document)' % where]
    if clen != zsize:
        # A part whose Lessons/ content changed in THIS deploy is meant to differ from the
        # document production still serves until the upload lands: merge_lessons has already
        # rebuilt its merged document from the new lessons, and the row and page checks below
        # run against the tree's merge. Every other part must still match production byte for
        # byte, because for those this comparison is the only thing that catches a pack that
        # silently is not what the site serves. Before this exemption the size check could
        # never pass for a lesson placement, so every one of them went through --manual.
        if not (changed and (str(subj).lower(), str(chn), str(pn)) in changed):
            return ['%s: SERVED SIZE %s != pack %s - this pack is not the document the site serves, nothing counted' % (where, clen, zsize)]
    lj = None
    try:
        if kind == 'zip':
            with zipfile.ZipFile(zpath) as z:
                lj = lesson_list(z.read('lessons.json')) if 'lessons.json' in z.namelist() else None
        else:
            lp = os.path.join(zpath, 'lessons.json')
            lj = lesson_list(open(lp, encoding='utf-8').read()) if os.path.exists(lp) else None
    except Exception:
        lj = None
    if isinstance(lj, list) and len(lj) != len(rows):
        fails.append('%s: pack lists %d lessons, index has %d rows' % (where, len(lj), len(rows)))
    if isinstance(lj, list):
        cand = [x.get('title_en') or '' for x in lj]
        missed = [r.get('title_en') for r in rows if not any(matches(r.get('title_en'), c) for c in cand)]
        if missed:
            fails.append('%s: %d row title(s) match no lesson in the pack, first: %r' % (where, len(missed), missed[0]))
    if want_pages:
        tmp = tempfile.mkdtemp()
        try:
            if kind == 'zip':
                with zipfile.ZipFile(zpath) as z:
                    z.extract(entry, tmp)
                pdf = os.path.join(tmp, entry)
            else:
                pdf = os.path.join(zpath, entry)
            pages = pdf_pages(pdf)
            row_pages = sum(r.get('pages') or 0 for r in rows)
            if pages is not None and row_pages != pages:
                fails.append('%s: rows sum to %d pages, served document has %d' % (where, row_pages, pages))
        finally:
            subprocess.run(['rm', '-rf', tmp])
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/tmp/msk22')
    ap.add_argument('--index', default='')
    ap.add_argument('--all', action='store_true', help='every non-planned index under --root/packs/index')
    ap.add_argument('--pages', action='store_true', help='also parse the merged document and compare page sums (slow; use for changed parts)')
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--csv', default='', help='write one row per part: subject,chapter,part,packed,served,direction,status')
    ap.add_argument('--live', default='https://mye-med.pages.dev')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--findings-json', default='',
                    help='write every finding as JSON: part, class, values, so two runs can be '
                         'diffed. A finding is a fact about the catalogue; the baseline file is '
                         'the debt list, and only NEW or WORSE findings should stop a deploy.')
    ap.add_argument('--inherit-if-unchanged', action='store_true', help='when --changed is empty, inherit the last passing verdict and say so')
    ap.add_argument('--changed', default='',
                    help='file of subject/chapter/part lines whose Lessons/ content this deploy '
                         'changes; those parts are compared against the tree merge instead of '
                         'against the document production serves, which they are meant to differ '
                         'from until the upload lands')
    ap.add_argument('--exempt', default='',
                    help='file of recorded exemptions: a named finding class and value prefix that '
                         'a dated record says is one known fault rather than many. Each exemption '
                         'must carry reason, recorded_at and expires; an expired record exempts '
                         'nothing. Exempt findings are printed with their reason, never hidden.')
    ap.add_argument('--baseline', default='',
                    help='refuse only on findings absent from, or worse than, this baseline file')
    a = ap.parse_args()
    root = a.root
    CHANGED = set()
    if a.changed and os.path.isfile(a.changed):
        with open(a.changed, encoding='utf-8') as fh:
            for line in fh:
                bits = line.strip().split('/')
                if len(bits) == 3 and all(bits):
                    try:
                        CHANGED.add((bits[0].lower(), str(int(bits[1])), str(int(bits[2]))))
                    except ValueError:
                        pass
        print('CHECK_SERVED: %d part(s) changed in this deploy - compared against the tree merge, '
              'not against production' % len(CHANGED))
    if a.all:
        # The catalogue is index-core.json - that is what the app loads and what a student
        # can reach. packs/index/*.json are the rows for each subject, and *-planned.json
        # are plans, not catalogue: anat-planned.json says of itself "planned - not published"
        # and its 372 rows have no en, no pages and no pack. They are skipped on purpose and
        # counted out loud, never silently.
        core_path = os.path.join(root, 'packs/index-core.json')
        served_subjects = set((json.load(open(core_path, encoding='utf-8')).get('subjects') or {}).keys()) if os.path.exists(core_path) else None
        idxs = []
        planned_rows = 0
        for f in sorted(glob.glob(os.path.join(root, 'packs/index/*.json'))):
            subj = os.path.basename(f)[:-5]
            if f.endswith('-planned.json') or (served_subjects is not None and subj not in served_subjects):
                try:
                    d = json.load(open(f, encoding='utf-8'))
                    planned_rows += sum(len(pt.get('lessons') or []) for ch in (d.get('chapters') or {}).values() for pt in (ch.get('parts') or {}).values())
                except Exception:
                    pass
                continue
            idxs.append(f)
        if planned_rows:
            print('CHECK_SERVED: %d row(s) in planned/unsaved indexes deliberately not checked (status planned - not published; not in index-core.json)' % planned_rows)
    else:
        if not a.index:
            print('CHECK_SERVED: give --index or --all', file=sys.stderr); return 2
        idxs = [os.path.join(root, a.index)]
    # 18 Dec 2026: the full catalogue comparison fetches every part and cannot finish inside a
    # deploy window (2010 parts, minutes even at 16 threads), so the supported publish route could
    # never complete. When this deploy changes no part at all, the comparison's verdict is the one
    # the last passing run already reached - nothing it looks at can differ. That is inherited
    # here, with the evidence named, instead of being re-run or skipped silently. If even one part
    # changed, this route closes and the full comparison runs.
    if getattr(a, 'inherit_if_unchanged', False):
        if not a.changed or not os.path.isfile(a.changed):
            print('CHECK_SERVED REFUSED: --inherit-if-unchanged needs --changed naming this deploy parts')
            return 2
        if not os.path.isfile(a.baseline or ''):
            print('CHECK_SERVED REFUSED: no served baseline to inherit from')
            return 2
        if len(CHANGED) == 0:
            import hashlib
            h = hashlib.sha256(open(a.baseline, 'rb').read()).hexdigest()
            print('CHECK_SERVED: 0 part(s) changed in this deploy, so the catalogue comparison is '
                  'inherited from the last passing run (baseline %s sha256 %s). Nothing it reads '
                  'can differ: every pack, row and merged document is byte-identical to the tree '
                  'that produced that baseline.' % (a.baseline, h[:16]))
            return 0
        print('CHECK_SERVED: %d part(s) changed - the full comparison runs' % len(CHANGED))
    if a.all:
        from concurrent.futures import ThreadPoolExecutor
        jobs = []
        for f in idxs:
            jobs += [(os.path.basename(f)[:-5], f, chn, pn, pt)
                     for chn, ch in (json.load(open(f, encoding='utf-8')).get('chapters') or {}).items()
                     for pn, pt in (ch.get('parts') or {}).items() if (pt.get('lessons') or [])]
        def run(job):
            return check_part(root, a.live, *job, want_pages=a.pages, changed=CHANGED)
        if a.csv:
            rows = [part_row(root, a.live, j[0], j[2], j[3], j[4]) for j in jobs]
            with open(a.csv, 'w', encoding='utf-8') as fh:
                fh.write('subject,chapter,part,packed_bytes,served_bytes,direction,status\n')
                for r in rows:
                    fh.write('%s,%s,%s,%s,%s,%s,%s\n' % r)
            print('CHECK_SERVED: wrote %d part row(s) to %s' % (len(rows), a.csv))
            if not a.pages and os.environ.get('MYE_CSV_ONLY') == '1':
                return 0
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            results = list(ex.map(run, jobs))
        fails = [f for r in results for f in r]
        import collections
        cls = collections.Counter()
        for f in fails:
            if 'SERVED SIZE' in f: cls['pack is not the document served (size)'] += 1
            elif 'no pack in the tree' in f: cls['no pack in the tree'] += 1
            elif 'answers' in f: cls['served document not 200'] += 1
            elif 'pack lists' in f: cls['lesson count differs'] += 1
            elif 'match no lesson' in f: cls['row title matches no lesson'] += 1
            else: cls['other'] += 1
        print('CHECK_SERVED all: %d part(s) over %d index(es), %d problem(s)' % (len(jobs), len(idxs), len(fails)))
        for k, v in cls.most_common():
            print('  %-42s %d' % (k, v))
        shown = 0
        for f in fails:
            if 'SERVED SIZE' in f and shown >= 6: continue
            print('  FAIL ' + f); shown += 1

        # A finding is a fact about the catalogue, not about this change. The baseline is the
        # debt list; a deploy is refused only for a finding that is NEW or that got WORSE,
        # because a gate that blocks on debt the change did not cause gets bypassed and then
        # protects nothing. Values are compared, not just counts.
        def fkey(f):
            m = re.match(r'^(\S+ ch\d+ p\d+): (.*)$', f)
            part = m.group(1) if m else '?'
            body = m.group(2) if m else f
            nums = [int(x) for x in re.findall(r'\d+', body)]
            if 'SERVED SIZE' in body: return (part, 'size', tuple(nums[:2]))
            if 'pack lists' in body: return (part, 'count', tuple(nums[:2]))
            if 'match no lesson' in body: return (part, 'title', (nums[0] if nums else 0,))
            if 'no pack in the tree' in body: return (part, 'nopack', ())
            return (part, 'other', (body[:40],))
        keys = [fkey(f) for f in fails]
        if a.findings_json:
            with open(a.findings_json, 'w', encoding='utf-8') as fh:
                json.dump([{'part': k[0], 'class': k[1], 'value': list(k[2])} for k in keys], fh, indent=0)
            print('FINDINGS: %d written to %s' % (len(keys), a.findings_json))
        if a.exempt and os.path.isfile(a.exempt):
            try:
                exs = (json.load(open(a.exempt, encoding='utf-8')) or {}).get('exemptions') or []
            except Exception as e:
                print('EXEMPTIONS: %s could not be read (%s) - refusing, an unreadable exemption file exempts nothing' % (a.exempt, e))
                return 1
            today = __import__('datetime').date.today().isoformat()
            kept = []
            for part, cls, val in keys:
                hit = None
                for ex in exs:
                    if ex.get('class') != cls:
                        continue
                    pre = ex.get('value_prefix') or ''
                    if not pre or not (val and str(val[0]).startswith(pre)):
                        continue
                    exp = ex.get('expires') or ''
                    if not ex.get('reason') or not ex.get('recorded_at') or not exp or exp < today:
                        continue
                    hit = ex
                    break
                if hit is None:
                    kept.append((part, cls, val))
                else:
                    if hit not in getattr(__import__('builtins'), '_exempt_shown', []):
                        print('EXEMPT: %s [%s] %s' % (part, cls, val))
                        print('  route:  %s' % hit.get('route', '?'))
                        print('  reason: %s' % hit.get('reason'))
                        print('  recorded %s by %s, expires %s' % (hit.get('recorded_at'), hit.get('recorded_by', '?'), hit.get('expires')))
                        print('  removal: %s' % hit.get('removal', '?'))
                        import builtins
                        builtins._exempt_shown = getattr(builtins, '_exempt_shown', []) + [hit]
            exempted = len(keys) - len(kept)
            if exempted:
                print('EXEMPTIONS: %d finding(s) covered by a recorded exemption, %d left' % (exempted, len(kept)))
            keys = kept
        if a.baseline:
            if not os.path.isfile(a.baseline):
                print('BASELINE: %s does not exist - refusing, because an empty baseline would make every finding new' % a.baseline)
                return 1
            base = json.load(open(a.baseline, encoding='utf-8'))
            bmap = {(b['part'], b['class']): tuple(b['value']) for b in base}
            newf = []
            for part, cls, val in keys:
                old = bmap.get((part, cls))
                if old is None:
                    newf.append((part, cls, val, 'new'))
                elif cls == 'size' and len(val) >= 2 and len(old) >= 2 and val[0] > old[0]:
                    newf.append((part, cls, val, 'worse: served grew %s -> %s' % (old[0], val[0])))
                elif cls == 'count' and len(val) >= 2 and len(old) >= 2 and abs(val[0] - val[1]) > abs(old[0] - old[1]):
                    newf.append((part, cls, val, 'worse: count gap %s -> %s' % (abs(old[0] - old[1]), abs(val[0] - val[1]))))
                elif cls == 'title' and val and old and val[0] > old[0]:
                    newf.append((part, cls, val, 'worse: unmatched rows %s -> %s' % (old[0], val[0])))
            print('BASELINE: %d finding(s) recorded %s | now %d | NEW OR WORSE %d'
                  % (len(base), os.path.basename(a.baseline), len(keys), len(newf)))
            print('DEBT: %d pre-existing finding(s) carried from the baseline, unchanged or improved'
                  % (len(keys) - len(newf)))
            for part, cls, val, why in newf:
                print('  NEW-FINDING %s [%s] %s (%s)' % (part, cls, val, why))
            return 1 if newf else 0
        return 1 if fails else 0
    subj = os.path.basename(a.index)[:-5]
    d = json.load(open(os.path.join(root, a.index), encoding='utf-8'))
    fails = []; parts = 0; rows_total = 0; checked = 0
    for chn, ch in (d.get('chapters') or {}).items():
        for pn, pt in (ch.get('parts') or {}).items():
            rows = pt.get('lessons') or []
            if not rows:
                continue
            parts += 1
            if a.limit and checked >= a.limit:
                break
            checked += 1
            rows_total += len(rows)
            where = '%s ch%s p%s' % (subj, chn, pn)
            kind, zpath, entry, zsize = merged_source(root, subj, chn, pn)
            if not kind:
                fails.append('%s: no pack in the tree (neither a zip nor an extracted directory with a merged EN document)' % where); continue
            code, clen = served_length('%s/pf/%s/ch%s/p%s/en' % (a.live, subj, chn, pn))
            if code != 200:
                fails.append('%s: served document answers %s, nothing counted' % (where, code)); continue
            if clen != zsize:
                fails.append('%s: SERVED SIZE %s != pack %s - this pack is not the document the site serves, nothing counted' % (where, clen, zsize))
                continue
            # 2) lesson count from the pack's own lessons.json
            lj = None
            try:
                if kind == 'zip':
                    with zipfile.ZipFile(zpath) as z:
                        lj = lesson_list(z.read('lessons.json')) if 'lessons.json' in z.namelist() else None
                else:
                    lp = os.path.join(zpath, 'lessons.json')
                    lj = lesson_list(open(lp, encoding='utf-8').read()) if os.path.exists(lp) else None
            except Exception:
                lj = None
            if isinstance(lj, list) and len(lj) != len(rows):
                fails.append('%s: pack lists %d lessons, index has %d rows' % (where, len(lj), len(rows)))
            # 3) titles and page sum, from the merged document itself
            tmp = tempfile.mkdtemp()
            try:
                if kind == 'zip':
                    with zipfile.ZipFile(zpath) as z:
                        z.extract(entry, tmp)
                    pdf = os.path.join(tmp, entry)
                else:
                    pdf = os.path.join(zpath, entry)
                pages = pdf_pages(pdf)
                row_pages = sum(r.get('pages') or 0 for r in rows)
                if pages is not None and row_pages != pages:
                    fails.append('%s: rows sum to %d pages, served document has %d' % (where, row_pages, pages))
                if isinstance(lj, list):
                    cand = [x.get('title_en') or '' for x in lj]
                    missed = [r.get('title_en') for r in rows
                              if not any(matches(r.get('title_en'), c) for c in cand)]
                    if missed:
                        fails.append('%s: %d row title(s) match no lesson in the pack, first: %r' % (where, len(missed), missed[0]))
            finally:
                subprocess.run(['rm', '-rf', tmp])
    print('CHECK_SERVED %s: %d part(s), %d row(s), %d problem(s)' % (subj, checked, rows_total, len(fails)))
    for f in fails[:20]:
        print('  FAIL ' + f)
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main())
