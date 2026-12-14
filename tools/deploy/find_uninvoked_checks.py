#!/usr/bin/env python3
"""Find checks that exist and are never called.

14 Dec 2026: the fragmented_tables gate printed PASS while examining zero pages, and the kit's
continued_captions() detector - written at 6.63 for exactly that fault - was never run by the chapter
builder. Two shapes of the same fault: a check that measures a neighbour, and a check nobody calls.
This tool answers the second one: for every script whose name says it checks, verifies, audits or
gates something, is there any other file in the tree that names it?

    tools/deploy/find_uninvoked_checks.py --root /tmp/src [--extra /tmp/k6105/kit-6.105]

A hit is a name that appears in no other file: no pipeline, no Makefile, no workflow, no doc, no
regress runner. That is not proof it is dead - a person may run it by hand - but it is the list to
walk before trusting a green report.
"""
import argparse, os, re, sys

PREFIX = re.compile(r'^(check_|verify_|audit_|gate_|regress_|guard_)')
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', 'dist', 'build'}


def scripts(root):
    for r, d, fs in os.walk(root):
        d[:] = [x for x in d if x not in SKIP_DIRS]
        for f in fs:
            if f.endswith('.py') and PREFIX.match(f):
                yield os.path.join(r, f)


def text_files(roots):
    for root in roots:
        for r, d, fs in os.walk(root):
            d[:] = [x for x in d if x not in SKIP_DIRS]
            for f in fs:
                if f.endswith(('.py', '.sh', '.yml', '.yaml', '.md', '.json', '.toml', '.conf')):
                    p = os.path.join(r, f)
                    try:
                        if os.path.getsize(p) > 4 << 20:
                            continue
                        yield p, open(p, encoding='utf-8', errors='replace').read()
                    except OSError:
                        continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/tmp/src')
    ap.add_argument('--extra', action='append', default=[])
    a = ap.parse_args()
    roots = [a.root] + a.extra
    targets = {}
    for root in roots:
        for p in scripts(root):
            targets.setdefault(os.path.basename(p), []).append(p)
    corpus = list(text_files(roots))
    uninvoked, docs_only, executed = [], [], []
    for name, paths in sorted(targets.items()):
        hits = []
        for p, text in corpus:
            if os.path.basename(p) == name:
                continue          # a file naming itself is not a caller
            if name in text:
                hits.append(p)
        running = [h for h in hits if h.endswith(('.sh', '.yml', '.yaml')) or
                   (h.endswith('.py') and 'subprocess' in open(h, encoding='utf-8', errors='replace').read())]
        if not hits:
            uninvoked.append((name, paths))
        elif not running:
            docs_only.append((name, sorted(hits)))
        else:
            executed.append((name, sorted(running)))
    print('%d check-style scripts under %s' % (len(targets), ', '.join(roots)))
    print('  %d are run by a shell, a workflow or a subprocess call' % len(executed))
    print('  %d are named only in prose - no shell, no workflow, no subprocess' % len(docs_only))
    print('  %d are named in no other file at all' % len(uninvoked))
    print()
    for name, paths in uninvoked:
        print('  NEVER NAMED   %-44s %s' % (name, paths[0]))
    for name, hits in docs_only:
        print('  PROSE ONLY    %-44s %s' % (name, ', '.join(os.path.relpath(h, a.root) for h in hits[:3])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
