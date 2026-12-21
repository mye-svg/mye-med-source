#!/usr/bin/env python3
"""A pack's manifest must describe the pack's own lessons.json, not the pack it was built from."""
import argparse, json, os, sys, zipfile

def rows_of(doc):
    if isinstance(doc, dict):
        for k in ('lessons', 'rows', 'items'):
            if isinstance(doc.get(k), list):
                return doc[k]
        return []
    return doc if isinstance(doc, list) else []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', action='append', required=True)
    ap.add_argument('--show', type=int, default=20)
    ap.add_argument('--json-out')
    ap.add_argument('--declared', default='', help='comma list of subject/ch/p keys that MUST carry an agreeing manifest; those are refused on disagreement')
    ap.add_argument('--pack-name', default='%s-ch%s-p%s.zip')
    a = ap.parse_args()
    checked = 0; findings = []; no_manifest = 0
    for root in a.root:
        for dp, _, fs in os.walk(root):
            for f in sorted(fs):
                if not f.lower().endswith('.zip'): continue
                zp = os.path.join(dp, f)
                try: z = zipfile.ZipFile(zp)
                except Exception: continue
                names = set(z.namelist())
                if 'lessons.json' not in names:
                    continue
                if 'manifest.json' not in names:
                    no_manifest += 1; continue
                try:
                    les = rows_of(json.loads(z.read('lessons.json')))
                    man = json.loads(z.read('manifest.json'))
                except Exception: continue
                checked += 1
                pg = [r.get('pages') for r in les if isinstance(r.get('pages'), int)]
                wd = [r.get('words_en') if isinstance(r.get('words_en'), int) else r.get('words')
                      for r in les if isinstance(r.get('words_en'), int) or isinstance(r.get('words'), int)]
                pages = sum(pg) if len(pg) == len(les) else None
                words = sum(wd) if len(wd) == len(les) else None
                diffs = []
                for key, actual in (('lesson_count', len(les)), ('pages', pages), ('words_en', words), ('words', words)):
                    if actual is None:
                        continue
                    if key in man and isinstance(man[key], (int, float)) and int(man[key]) != int(actual):
                        diffs.append('%s manifest %s vs lessons %d' % (key, man[key], actual))
                if diffs:
                    findings.append({'pack': os.path.relpath(zp, os.path.dirname(root.rstrip('/'))), 'diffs': diffs})
    declared = [d.strip() for d in a.declared.split(',') if d.strip()]
    refused = []
    if declared:
        byname = {}
        for root in a.root:
            for dp, _, fs in os.walk(root):
                for f in fs:
                    if f.lower().endswith('.zip'):
                        byname.setdefault(f, os.path.join(dp, f))
        for key in declared:
            parts = key.split('/')
            if len(parts) != 3:
                continue
            fn = a.pack_name % tuple(parts)
            zp = byname.get(fn)
            if not zp:
                refused.append('%s: pack %s is declared but not in the tree' % (key, fn)); continue
            z = zipfile.ZipFile(zp); names = set(z.namelist())
            if 'lessons.json' not in names or 'manifest.json' not in names:
                refused.append('%s: missing %s' % (key, 'lessons.json' if 'lessons.json' not in names else 'manifest.json')); continue
            les = rows_of(json.loads(z.read('lessons.json'))); man = json.loads(z.read('manifest.json'))
            pg = [r.get('pages') for r in les if isinstance(r.get('pages'), int)]
            wd = [r.get('words_en') if isinstance(r.get('words_en'), int) else r.get('words')
                  for r in les if isinstance(r.get('words_en'), int) or isinstance(r.get('words'), int)]
            pages = sum(pg) if len(pg) == len(les) else None
            words = sum(wd) if len(wd) == len(les) else None
            for k2, actual in (('lesson_count', len(les)), ('pages', pages), ('words_en', words), ('words', words)):
                if actual is None:
                    continue
                if k2 in man and isinstance(man[k2], (int, float)) and int(man[k2]) != int(actual):
                    refused.append('%s: %s manifest %s vs lessons %d' % (key, k2, man[k2], actual))
    print('packs with manifest+lessons: %d | lessons but no manifest: %d | disagreeing: %d' % (checked, no_manifest, len(findings)))
    for x in findings[:a.show]: print('  ', x['pack'], '::', '; '.join(x['diffs']))
    if a.json_out: json.dump(findings, open(a.json_out, 'w'), indent=1)
    if declared:
        if refused:
            print('PACK MANIFEST REFUSED: %d declared pack(s) fail' % len(refused))
            for r in refused:
                print('  ', r)
            return 24
        print('PACK MANIFEST OK: %d declared pack(s) carry an agreeing manifest' % len(declared))
    return 0

if __name__ == '__main__':
    sys.exit(main())
