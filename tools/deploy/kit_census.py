#!/usr/bin/env python3
"""What cut was each delivered lesson gated on? One command per lane, one distribution in total.

19 Dec 2026. The micro lane could answer this only by reading its build records, and the answer
was that its part was built on FOUR cuts - 6.622, 6.629, 6.650, 6.803 - so a lesson that "gated
green" on 6.629 was judged by a suite that did not yet contain the caption case, the keypoint
gate, the numbers coverage rule or the licence gates. Its green is a claim about an instrument
nobody can run any more. The deploy tree carries none of this: there is not one build-record.jsonl
in it, which is why the cut was never lost and never available either.

    tools/deploy/kit_census.py --tree <lane build tree> --out <lane>.json
    tools/deploy/kit_census.py --merge lane1.json lane2.json ... --out census.json

Reads every build-record.jsonl it finds, takes the cut from each record (kit / kit_version / cut,
or a 6.x token in a kit line), groups by part, and reports lessons per cut band, parts that are
single-cut, parts that are mixed, and each part's own list. Nothing is judged off it.
"""
import argparse, glob, json, os, re, sys

CUT = re.compile(r'\b(6\.\d{1,3})\b')
FIELDS = ('kit', 'kit_version', 'cut', 'kit_cut', 'built_on_kit')


def cut_of(rec):
    if isinstance(rec, dict):
        for f in FIELDS:
            v = rec.get(f)
            if v:
                m = CUT.search(str(v))
                if m:
                    return m.group(1)
        for k, v in rec.items():
            if 'kit' in str(k).lower() or 'cut' in str(k).lower():
                m = CUT.search(str(v))
                if m:
                    return m.group(1)
    return None


def band(cut):
    if not cut:
        return 'unknown'
    v = float(cut)
    if v < 6.76:
        return '<6.76'
    if v < 6.80:
        return '6.76-6.80'
    if v < 6.81:
        return '6.80-6.81'
    return '>=6.81'


def scan(tree):
    parts = {}
    for p in glob.glob(os.path.join(tree, '**', 'build-record.jsonl'), recursive=True):
        rel = os.path.relpath(p, tree)
        d = os.path.dirname(rel)
        part = d.replace('/Lessons', '').replace('\\Lessons', '')
        try:
            recs = [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
        except Exception:
            continue
        for i, rec in enumerate(recs, 1):
            n = rec.get('lesson') or rec.get('n') or i
            parts.setdefault(part, {})['L%s' % n] = cut_of(rec)
    return parts


def summarise(parts):
    bands = {}
    single = mixed = 0
    for part, lessons in parts.items():
        cuts = {c for c in lessons.values() if c}
        if len(cuts) <= 1:
            single += 1
        else:
            mixed += 1
        for c in lessons.values():
            b = band(c)
            bands[b] = bands.get(b, 0) + 1
    return {'parts': len(parts), 'single_cut': single, 'mixed': mixed, 'bands': bands}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='')
    ap.add_argument('--merge', nargs='*', default=[])
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    parts = {}
    if a.tree:
        parts = scan(a.tree)
    for f in a.merge:
        try:
            j = json.load(open(f, encoding='utf-8'))
        except Exception as e:
            print('cannot read %s: %s' % (f, e))
            continue
        for part, lessons in (j.get('parts') or {}).items():
            parts[part] = lessons
    if not parts:
        print('no build records found - the deploy tree carries none, so this needs a lane tree')
        return 1
    s = summarise(parts)
    print('parts with a build record : %d' % s['parts'])
    print('  single-cut              : %d' % s['single_cut'])
    print('  mixed                   : %d' % s['mixed'])
    for b in ('<6.76', '6.76-6.80', '6.80-6.81', '>=6.81', 'unknown'):
        if b in s['bands']:
            print('  lessons %-10s      : %d' % (b, s['bands'][b]))
    if a.out:
        json.dump({'summary': s, 'parts': parts}, open(a.out, 'w', encoding='utf-8'), indent=1)
        print('written %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
