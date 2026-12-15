#!/usr/bin/env python3
"""Does every part in the catalogue still have a lesson source tree, or only output?

A part can be in three states, and the difference decides whether it can ever be
upgraded in place:

  with-tree    a directory holding lesson.json (and, in practice, sources.json or a
               corpus/) whose meta names this subject, chapter and part
  output-only  the pack exists (the PDFs a student reads) but no source tree is
               reachable from the roots given, so the part can only be rebuilt from
               scratch or re-derived from its own PDFs
  neither      no pack and no tree

The answer is only as good as the roots you pass. Source trees live in the writer
lanes' boxes, not in the deploy tree, so a lane runs this against its own roots and
reports the three numbers; the deploy tree alone will call almost everything
output-only, which is a fact about the roots and not about the library.

usage:
  source_tree_census.py --root /tmp/msk22 --sources /downloads --sources /tmp \\
      [--json out.json] [--list-output-only]
"""
import argparse, glob, json, os, re, sys, zipfile


def norm(s):
    return re.sub(r'[^a-z]', '', (s or '').lower())


def catalogue(root):
    core_path = os.path.join(root, 'packs/index-core.json')
    core = json.load(open(core_path, encoding='utf-8'))
    subs = (core.get('subjects') or {})
    parts = {}
    for subj in subs:
        idx = os.path.join(root, 'packs/index/%s.json' % subj)
        if not os.path.exists(idx):
            continue
        d = json.load(open(idx, encoding='utf-8'))
        for chn, ch in (d.get('chapters') or {}).items():
            for pn, pt in (ch.get('parts') or {}).items():
                if pt.get('lessons'):
                    parts[(subj, str(int(chn)), str(int(pn)))] = len(pt['lessons'])
    return parts


def subject_aliases(root, subj):
    """Names a lane might have written into lesson.json meta.subject for this key."""
    al = {norm(subj)}
    zs = sorted(glob.glob(os.path.join(root, 'packs', '%s-ch*.zip' % subj)))
    for z in zs[:1]:
        try:
            with zipfile.ZipFile(z) as zz:
                if 'manifest.json' in zz.namelist():
                    m = json.loads(zz.read('manifest.json'))
                    for k in ('subject_en', 'subject'):
                        if m.get(k):
                            al.add(norm(m[k]))
        except Exception:
            pass
    return al


def source_trees(sources):
    out = []
    for root in sources:
        for dp, dns, fns in os.walk(root):
            if 'lesson.json' not in fns:
                continue
            dns[:] = []          # a tree does not nest another tree
            try:
                meta = json.load(open(os.path.join(dp, 'lesson.json'), encoding='utf-8')).get('meta') or {}
            except Exception:
                continue
            has_src = os.path.exists(os.path.join(dp, 'sources.json')) or os.path.isdir(os.path.join(dp, 'corpus'))
            out.append({'path': dp, 'subject': meta.get('subject'), 'chapter': str(meta.get('chapter_no')),
                        'part': str(meta.get('part')), 'lesson': meta.get('lesson'), 'has_sources': has_src})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/tmp/msk22')
    ap.add_argument('--sources', action='append', default=[])
    ap.add_argument('--json', default='')
    ap.add_argument('--list-output-only', action='store_true')
    a = ap.parse_args()

    parts = catalogue(a.root)
    trees = source_trees(a.sources) if a.sources else []
    alias = {subj: subject_aliases(a.root, subj) for subj in {p[0] for p in parts}}

    found = {}
    lessons = {}
    for t in trees:
        s = norm(t['subject'])
        for subj, al in alias.items():
            if s and any(s == x or s.startswith(x) or x.startswith(s) for x in al if x):
                key = (subj, t['chapter'], t['part'])
                if key in parts:
                    found.setdefault(key, []).append(t['path'])
                    if t.get('lesson') is not None:
                        lessons.setdefault(key, set()).add(str(t['lesson']))
    with_tree = sorted(found)
    output_only = sorted(k for k in parts if k not in found)
    # A part is only fully sourced when the trees hold one lesson.json per lesson the
    # catalogue lists for it. A lane that keeps only the lesson it is working on otherwise
    # makes a half-sourced part look sourced, and a plan built on that number is wrong.
    full = [k for k in with_tree if len(lessons.get(k, ())) >= parts[k]]
    partial = [k for k in with_tree if k not in full]
    res = {'parts_in_catalogue': len(parts), 'with_tree': len(with_tree), 'fully_sourced': len(full),
           'partly_sourced': len(partial), 'output_only': len(output_only),
           'neither': 0, 'source_roots': a.sources, 'source_trees_seen': len(trees)}
    print('SOURCE TREE CENSUS')
    print('  parts in catalogue   %d' % len(parts))
    print('  with a source tree   %d' % res['with_tree'])
    print('    fully sourced      %d  (one lesson.json per lesson the catalogue lists)' % res['fully_sourced'])
    print('    partly sourced     %d' % res['partly_sourced'])
    print('  output only          %d' % res['output_only'])
    print('  neither              %d' % res['neither'])
    print('  roots searched       %s' % (', '.join(a.sources) or '(none)'))
    print('  lesson.json trees seen %d' % len(trees))
    for k in with_tree[:20]:
        print('    %-7s %-10s ch%s p%s  %d of %d lesson(s)  %s' % ('FULL' if k in full else 'PARTIAL', k[0], k[1], k[2],
              len(lessons.get(k, ())), parts[k], found[k][0]))
    if a.list_output_only:
        for k in output_only:
            print('    OUTPUT-ONLY %-14s ch%s p%s  %d lesson(s)' % (k[0], k[1], k[2], parts[k]))
    if a.json:
        json.dump({'summary': res, 'fully_sourced': ['%s ch%s p%s' % k for k in full],
                   'partly_sourced': ['%s ch%s p%s' % k for k in partial],
                   'with_tree': {('%s ch%s p%s' % k): v for k, v in found.items()},
                   'output_only': ['%s ch%s p%s' % k for k in output_only]}, open(a.json, 'w'), indent=0)
        print('  written to %s' % a.json)
    return 0


if __name__ == '__main__':
    sys.exit(main())
