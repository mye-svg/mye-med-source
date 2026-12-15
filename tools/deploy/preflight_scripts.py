#!/usr/bin/env python3
"""Check that every script a pipeline invokes actually exists, before it runs.

Two gates in this repo were called by publish.sh and had never been written:
check_lessons.py (2026-12-13) and credit_audit.py (2026-12-14). Both times the pipeline
failed late with a generic refusal, which read like a content problem instead of a missing
file, and the missing gate had silently not been protecting anything. This runs at the top
of the pipeline and names every missing script with the line that calls it.

    usage: preflight_scripts.py [--root DIR] [--script FILE ...] [--blocking] [--json]

Default is report-only (exit 0). --blocking exits 21 when anything is missing, which is the
mode the publish pipeline calls it in.
"""
import argparse
import glob
import json
import os
import re
import sys

# A command that runs a script; the token after it is read by first_token() below,
# because a path written as "$(dirname "$0")/../index/x.py" has quotes inside it.
CALL = re.compile(r'\b(python3|python|bash|sh|node)\s+')
VAR = re.compile(r'\$\((?:cd\s+"?\$\(dirname\s+"?\$0"?\)"?\s*(?:/\s*\.\.)*\s*&&\s*pwd|dirname\s+"?\$0"?)\)|'
                 r'\$\{?(HERE|REPO|DIR)\}?|\$\(dirname\s+"?\$0"?\)')
SCRIPT_EXT = ('.py', '.sh', '.mjs', '.js')


def first_token(line, start):
    """The first shell word at start, keeping $(...) groups and quoted parts whole."""
    out, i, depth, quote = [], start, 0, None
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == quote:
                quote = None
            else:
                out.append(ch)
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        if ch == '(' and i and line[i - 1] == '$':
            depth += 1
            out.append(ch)
            i += 1
            continue
        if ch == ')':
            if depth:
                depth -= 1
            out.append(ch)
            i += 1
            continue
        if depth == 0 and ch.isspace():
            break
        out.append(ch)
        i += 1
    return ''.join(out).rstrip(')').rstrip(';').rstrip('&'), i


_TOP_CACHE = {}


def _top_dirs(root):
    """Top-level directories of the repo, so a path like tools/x.py is read from the root."""
    if root not in _TOP_CACHE:
        try:
            _TOP_CACHE[root] = {d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))}
        except OSError:
            _TOP_CACHE[root] = set()
    return _TOP_CACHE[root]


def resolve(token, script_dir, root):
    """Turn a token as written in the shell into a filesystem path, or None if not a script."""
    t = token.strip().strip('"').strip("'")
    if not t:
        return None
    # $(dirname "$0") and friends
    t = re.sub(r'\$\(dirname\s+"?\$0"?\)', script_dir, t)
    t = re.sub(r'\$\(cd\s+"?%s"?\s*(?:/\s*\.\.)*\s*&&\s*pwd\)' % re.escape(script_dir), root, t)
    t = t.replace('${HERE}', script_dir).replace('$HERE', script_dir)
    t = t.replace('${REPO}', root).replace('$REPO', root)
    t = t.replace('${DIR}', script_dir).replace('$DIR', script_dir)
    if '/tmp/src/' in t:                       # absolute references into the repo
        t = root + '/' + t.split('/tmp/src/', 1)[1]
    if '$' in t or not t.endswith(SCRIPT_EXT):
        return None                            # still a variable, or not a script: not our job
    if not t.startswith('/'):
        # 15 Dec 2026: a relative reference runs from wherever the caller runs it, and this
        # checker assumed the script's own directory every time. install_hooks.sh writes
        # `python3 tools/deploy/check_docs_gate.py --staged` into a git hook, which git runs
        # from the repo root, and the checker reported the doubled path
        # tools/deploy/tools/deploy/check_docs_gate.py as a missing script that does exist.
        # A red that is the checker's own expectation teaches people to ignore the checker.
        cand_dir = os.path.normpath(os.path.join(script_dir, t))
        cand_root = os.path.normpath(os.path.join(root, t))
        if os.path.exists(cand_dir):
            return cand_dir
        if os.path.exists(cand_root) or t.split('/', 1)[0] in _top_dirs(root):
            return cand_root
        return cand_dir
    return t


def scan(script, root):
    """Yield (line_no, path) for every script this shell script invokes."""
    try:
        lines = open(script, encoding='utf-8', errors='replace').read().splitlines()
    except OSError as exc:
        yield 0, ('UNREADABLE', str(exc))
        return
    script_dir = os.path.dirname(os.path.abspath(script))
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith('#'):
            continue
        for m in CALL.finditer(line):
            token, _ = first_token(line, m.end())
            path = resolve(token, script_dir, root)
            if path:
                yield i, path


def main(argv=None):
    ap = argparse.ArgumentParser(description='Verify every script a pipeline invokes exists.')
    ap.add_argument('--root', default=os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
    ap.add_argument('--script', action='append', default=None,
                    help='shell script to check (repeatable); default is every .sh under tools/')
    ap.add_argument('--blocking', action='store_true', help='exit 21 when a script is missing')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    scripts = args.script or sorted(glob.glob(os.path.join(root, 'tools', '**', '*.sh'), recursive=True))
    missing, checked = [], 0
    seen = set()
    for script in scripts:
        rel = os.path.relpath(script, root)
        for line_no, path in scan(script, root):
            if isinstance(path, tuple):
                missing.append({'script': rel, 'line': line_no, 'missing': path[1], 'unreadable': True})
                continue
            key = (rel, path)
            if key in seen:
                continue
            seen.add(key)
            checked += 1
            if not os.path.exists(path):
                missing.append({'script': rel, 'line': line_no,
                                'missing': os.path.relpath(path, root) if path.startswith(root) else path})
            elif os.path.getsize(path) == 0:
                missing.append({'script': rel, 'line': line_no,
                                'missing': os.path.relpath(path, root), 'empty': True})
    report = {'root': root, 'scripts': len(scripts), 'references': checked, 'missing': missing}
    if args.json:
        json.dump(report, sys.stdout, indent=1)
        print()
    else:
        print('PREFLIGHT: %d reference(s) in %d script(s) under %s' % (checked, len(scripts), root))
        if missing:
            print('PREFLIGHT: %d invoked script(s) do not exist:' % len(missing))
            for m in missing:
                print('  %-34s line %-4s -> %s%s' % (m['script'], m['line'], m['missing'],
                                                     ' (empty file)' if m.get('empty') else ''))
        else:
            print('PREFLIGHT OK: every invoked script exists')
    if args.blocking and missing:
        print('PREFLIGHT REFUSED: fix the missing script(s) above before this pipeline runs')
        return 21
    return 0


if __name__ == '__main__':
    sys.exit(main())
