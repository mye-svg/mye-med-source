#!/usr/bin/env python3
"""Generate content-index.json from the packs/index shards.

18 Dec 2026. The shards are the source of truth: they are written by the content tools, they are
what the app's catalogue is a claim about, and until now the index was maintained by hand-shaped
tooling that could disagree with them. This generator derives the index from the shards so the two
cannot drift.

  gen_content_index.py --tree <tree> [--write] [--report <json>]

Without --write it prints what it would change and exits 1 if the served index differs from what the
shards say, 0 if they already agree. With --write it replaces content-index.json - and that write
goes through tools/index/guard.py like every other one.

partpdfs is carried over from the existing index in this version: it records the merged document's
page count, which is a property of the pack files rather than of the shards, and deriving it needs
the packs opened. Carrying it forward is deliberate and visible in the report, not an oversight.
"""
import argparse, json, os, sys, glob

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from index.guard import require_index_write


def shard_subjects(tree):
    out = {}
    for path in sorted(glob.glob(os.path.join(tree, 'packs', 'index', '*.json'))):
        sid = os.path.basename(path)[:-5]
        if sid in ('flags', 'partpdfs', '.counts'):
            continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            print('SKIP %s: %s' % (sid, e), file=sys.stderr)
            continue
        chs = d.get('chapters')
        if isinstance(chs, dict) and chs:
            out[sid] = {'chapters': chs}
    return out


def build(tree, current):
    subs = shard_subjects(tree)
    idx = dict(current or {})
    idx['subjects'] = subs
    # partpdfs stays as recorded; the report says so.
    return idx, sorted(subs.keys())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--report', default='')
    a = ap.parse_args()
    p = os.path.join(a.tree, 'content-index.json')
    try:
        current = json.load(open(p, encoding='utf-8'))
    except Exception:
        current = {}
    new, subjects = build(a.tree, current)
    cur_subs = (current.get('subjects') or {})
    same = json.dumps(cur_subs, sort_keys=True) == json.dumps(new['subjects'], sort_keys=True)
    diff = []
    for sid in subjects:
        a1 = json.dumps(cur_subs.get(sid), sort_keys=True)
        b1 = json.dumps(new['subjects'].get(sid), sort_keys=True)
        if a1 != b1:
            diff.append(sid)
    missing_in_shards = sorted(set(cur_subs) - set(subjects))
    rep = {'subjects_from_shards': len(subjects), 'subjects_in_index': len(cur_subs),
           'differing': diff, 'only_in_index': missing_in_shards,
           'partpdfs': 'carried forward, not derived', 'identical': same}
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if a.report:
        json.dump(rep, open(a.report, 'w'), ensure_ascii=False, indent=1)
    if a.write:
        require_index_write('gen_content_index.py', p)
        tmp = p + '.gen'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(new, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, p)
        print('WROTE ' + p)
        return 0
    return 0 if same else 1


if __name__ == '__main__':
    raise SystemExit(main())
