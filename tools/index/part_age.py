#!/usr/bin/env python3
"""Classify every part as OLD or NEW by the fingerprints of the old pipeline.

Markers (any one makes the part OLD):
  1. a lesson title exactly 48 chars long        -> stored-title truncation
  2. a lesson title literally "lessons" or empty -> placeholder row
  3. lessons.json rows != lesson files in the pack (needs --deep; downloads packs)

usage:
  part_age.py --tree DIR                 # markers 1+2, fast (reads packs/index/*.json)
  part_age.py --tree DIR --deep          # adds marker 3 (downloads each pack zip)
  part_age.py --tree DIR --deep --only phys/1/1 phys/5/4
exit 0 always; it is a report, not a gate.
"""
import argparse, glob, json, os, re, subprocess, sys, tempfile, zipfile

CAP = 48
EN = re.compile(r'(?:^|/)L(\d+)[^/]*_EN\.pdf$', re.I)


def junk(t):
    t = (t or '').strip().lower()
    return t == '' or t == 'lessons'


def scan_tree(tree):
    parts = {}
    for f in sorted(glob.glob(os.path.join(tree, 'packs/index/*.json'))):
        subj = os.path.basename(f)[:-5]
        d = json.load(open(f))
        for c, chv in (d.get('chapters') or {}).items():
            for p, pv in (chv.get('parts') or {}).items():
                ls = pv.get('lessons') or []
                titles = [(l.get('title_en') or '').strip() for l in ls]
                m1 = sum(1 for t in titles if len(t) == CAP)
                m2 = sum(1 for t in titles if junk(t))
                parts[f'{subj}/{c}/{p}'] = {'rows': len(ls), 'm1': m1, 'm2': m2}
    return parts


KITNAME = re.compile(r'(?:^|/)([a-z]+)-ch\d+-p\d+-\d+\.pdf$', re.I)


def deep_marker(base, key):
    subj, ch, part = key.split('/')
    name = f'{subj}-ch{ch}-p{part}.zip'
    tmp = os.path.join(tempfile.gettempdir(), 'pa_' + name)
    subprocess.run(['curl', '-s', '-o', tmp, f'{base}/packs/{name}'], check=False)
    try:
        z = zipfile.ZipFile(tmp)
    except Exception:
        return None
    try:
        names = z.namelist()
        en = {m.group(1) for n in names if (m := EN.search(n))}
        kit = bool([n for n in names if KITNAME.search(n)]) or any('kit_identity' in n for n in names)
        old_layout = bool([n for n in names if re.match(r'Lessons/L\d+.*\.pdf$', n, re.I)]) or any(
            n in ('1_Explanation_EN.pdf', 'merged_AR_EN.pdf', '2_Explanation_AR.pdf') for n in names)
        lj = [n for n in names if n.lower().endswith('lessons.json')]
        if kit and not lj:
            return ('kit', 0, len(en), 'kit-built (kit file naming, no lessons.json)')
        if not lj:
            return ('nomanifest', 0, len(en), 'no lessons.json (old pipeline wrote one)')
        d = json.loads(z.read(lj[0]).decode('utf-8'))
        rows = d.get('lessons') if isinstance(d, dict) else d
        n = len(rows or [])
        layout = 'old-layout' if old_layout else 'new-layout'
        return (n, len(en), 'ok' if n == len(en) else f'{n} rows vs {len(en)} files', layout)
    finally:
        z.close(); os.path.exists(tmp) and os.remove(tmp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--base', default='https://mye-med.pages.dev')
    ap.add_argument('--deep', action='store_true')
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--json-out')
    a = ap.parse_args()
    parts = scan_tree(a.tree)
    keys = a.only or sorted(parts)
    states = []
    for k in keys:
        v = parts.get(k)
        if v is None:
            continue
        why = []
        if v['m1']:
            why.append(f'{v["m1"]} title(s) at {CAP} chars')
        if v['m2']:
            why.append(f'{v["m2"]} placeholder title(s)')
        state = 'old-defect' if why else 'old-clean'
        if a.deep:
            r = deep_marker(a.base, k)
            if isinstance(r, tuple) and len(r) == 4 and r[0] not in ('kit', 'nomanifest'):
                if r[0] != r[1]:
                    why.append(f'lessons.json {r[2]}'); state = 'old-defect'
                elif r[3] == 'old-layout':
                    state = 'old-layout'; why = ['old pack layout (Lessons/ + explanation PDFs)']
            elif isinstance(r, tuple) and r[0] == 'kit':
                state = 'kit'; why = [r[3]]
            elif isinstance(r, tuple) and r[0] == 'nomanifest':
                why.append(r[3]); state = 'old-defect'
            elif r and old_layout_holder:
                pass
            elif r and r[0] != r[1]:
                why.append(f'lessons.json {r[2]}')
                state = 'old-defect'
        states.append((state, k, why))

    from collections import Counter
    cnt = Counter(s for s, _, _ in states)
    print(f'parts scanned: {len(states)}')
    print(f'  1) kit-built (real progress):        {cnt.get("kit", 0)}')
    print(f'  2) old with defects:                 {cnt.get("old-defect", 0)}')
    print(f'  3) old pack layout, titles/lessons clean: {cnt.get("old-layout", 0)}')
    print(f'  4) old, no visible defect (build unknown): {cnt.get("old-clean", 0)}'
          + ('' if a.deep else '   [needs --deep to tell kit-built apart]'))
    print()
    for st, k, why in states:
        if st != 'old-clean':
            print(f'{st.upper():12} {k:28} ' + '; '.join(why))
    if a.json_out:
        json.dump({s: [k for t, k, _ in states if t == s] for s in ('kit', 'old-defect', 'old-layout', 'old-clean')},
                  open(a.json_out, 'w'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
