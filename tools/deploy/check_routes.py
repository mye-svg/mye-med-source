#!/usr/bin/env python3
"""One source of truth for _routes.json, checked, not remembered.

Two trees shipped two different _routes.json on 14 Dec 2026: the local build tree did not
exclude /packs/*, the CI tree did. Whoever deployed decided whether every pack zip cost a
Function invocation, and nobody noticed until the account's daily request limit was spent.
So the canonical list lives in tools/deploy/_routes.canonical.json, the deploy refuses when
the tree's copy differs from it, and it reports whether the CI branch has drifted too.

usage: check_routes.py --tree /tmp/msk22 [--ref origin/build] [--write]
  --write  write the canonical list into the tree instead of only checking (used by the
           deploy when the tree is known good, never by hand)
Exit: 0 match, 1 mismatch (refuse), 2 unreadable.
"""
import argparse, json, subprocess, sys

def load_path(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)

def same(a, b):
    return a.get('version') == b.get('version') and \
           list(a.get('include') or []) == list(b.get('include') or []) and \
           sorted(a.get('exclude') or []) == sorted(b.get('exclude') or [])

def diff(a, b):
    out = []
    if list(a.get('include') or []) != list(b.get('include') or []):
        out.append('  include: tree %s != canonical %s' % (a.get('include'), b.get('include')))
    ta, tb = set(a.get('exclude') or []), set(b.get('exclude') or [])
    for x in sorted(tb - ta): out.append('  missing from the tree: %s' % x)
    for x in sorted(ta - tb): out.append('  only in the tree:     %s' % x)
    return '\n'.join(out)

# Routes that exist as a Functions file but are deliberately NOT in the include list.
# functions/index.js is the only one: it existed to let _middleware add the security headers
# to "/", and _headers already does that for a static response (proved live on 14 Dec 2026,
# when the account's Functions were down and "/" served static with the full header set).
STATIC_BY_DESIGN = {'/'}

def derived_routes(tree):
    """Every route the Functions tree can serve, read from the files, not from a list."""
    import os
    out = set()
    fdir = os.path.join(tree, 'functions')
    for root, _, files in os.walk(fdir):
        for f in files:
            if not f.endswith('.js'):
                continue
            rel = os.path.relpath(os.path.join(root, f), fdir)
            if rel == '_middleware.js':
                continue
            parts = rel[:-3].split(os.sep)
            if parts[-1] == 'index':
                parts = parts[:-1]
            out.add(('/' + '/'.join(parts)).replace('[[path]]', '*'))
    return out

def coverage(tree, routes):
    """A Functions file with no matching include entry silently stops running."""
    import fnmatch
    inc = list(routes.get('include') or [])
    missing = []
    for r in sorted(derived_routes(tree)):
        if r in STATIC_BY_DESIGN:
            continue
        if not any(fnmatch.fnmatch(r, pat) for pat in inc):
            missing.append(r)
    return missing

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True)
    ap.add_argument('--canonical', default=None)
    ap.add_argument('--ref', default='origin/build')
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    import os
    canon_path = a.canonical or os.path.join(os.path.dirname(os.path.abspath(__file__)), '_routes.canonical.json')
    try:
        canon = load_path(canon_path)
    except Exception as e:
        print('ROUTES REFUSED: cannot read the canonical list %s: %s' % (canon_path, e)); return 2
    tree_path = os.path.join(a.tree, '_routes.json')
    if a.write:
        with open(tree_path, 'w', encoding='utf-8') as f:
            json.dump(canon, f, separators=(',', ':'))
        print('ROUTES: canonical list written to %s' % tree_path)
        return 0
    try:
        tree = load_path(tree_path)
    except Exception as e:
        print('ROUTES REFUSED: cannot read %s: %s' % (tree_path, e)); return 2
    if not same(tree, canon):
        print('ROUTES REFUSED: the tree\'s _routes.json is not the canonical one.')
        print(diff(tree, canon))
        print('Whoever deploys must not decide what traffic costs an invocation.')
        return 1
    print('ROUTES OK: the tree matches the canonical list (%d include, %d exclude).'
          % (len(canon.get('include') or []), len(canon.get('exclude') or [])))
    missing = coverage(a.tree, canon)
    if missing:
        print('ROUTES REFUSED: a Functions file has no include entry, so it would stop running:')
        for r in missing:
            print('  ' + r)
        return 1
    print('ROUTES OK: every Functions file has an include entry (%d routes).'
          % (len(derived_routes(a.tree)) - len(STATIC_BY_DESIGN & derived_routes(a.tree))))
    if a.ref:
        try:
            ci = json.loads(subprocess.run(['git', '-C', os.path.dirname(os.path.abspath(__file__)) + '/../..',
                                            'show', '%s:site/_routes.json' % a.ref],
                                           capture_output=True, text=True, timeout=20).stdout)
        except Exception:
            ci = None
        if isinstance(ci, dict) and not same(ci, canon):
            print('ROUTES WARNING: %s has drifted from the canonical list:' % a.ref)
            print(diff(ci, canon))
        elif isinstance(ci, dict):
            print('ROUTES OK: %s matches the canonical list too.' % a.ref)
    return 0

if __name__ == '__main__':
    sys.exit(main())
