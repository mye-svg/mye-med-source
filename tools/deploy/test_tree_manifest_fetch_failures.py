#!/usr/bin/env python3
"""The deletion gate must tell "could not fetch" from "would delete", and must not pass on nothing.

Two faults it used to have, both the same shape as a check that measures nothing:
  * with no manifest it printed "deletion check skipped" and exited 0;
  * with a manifest it named every path the rebuild could not fetch as a deletion.

    python3 tools/deploy/test_tree_manifest_fetch_failures.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, 'tree_manifest.py')


def tree(files):
    d = tempfile.mkdtemp(prefix='tree-')
    for rel, body in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p) or d, exist_ok=True)
        open(p, 'wb').write(body)
    return d


def write(obj):
    p = tempfile.mktemp(prefix='gate-', suffix='.json')
    json.dump(obj, open(p, 'w'))
    return p


def run(args, env_extra=None):
    env = dict(os.environ)
    env.pop('MYE_FETCH_FAILURES', None)
    env.pop('MYE_MIRROR', None)
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, GATE] + args, capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


LIVE = {'index.html': b'a', 'dl/paid.pdf': b'b', 'js/app.js': b'c', 'gone.txt': b'd'}

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def a_real_deletion_is_named_and_nothing_else_is():
    # mirror has index.html, js/app.js, dl/paid.pdf missing (could not fetch), gone.txt missing (real)
    t = tree({'index.html': b'a', 'js/app.js': b'c'})
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    ff = write({'deployment': 'x', 'failures': {'/dl/paid.pdf': 'http-401'}})
    code, out = run(['check', '--tree', t, '--manifest', man, '--fetch-failures', ff])
    assert code == 1, (code, out)
    assert 'MISSING FROM TREE: gone.txt' in out, out
    assert 'MISSING FROM TREE: dl/paid.pdf' not in out, out
    assert 'COULD NOT FETCH: dl/paid.pdf (http-401)' in out, out
    assert '1 could not be fetched' in out, out
    assert 'would delete 1' in out, out


@case
def nothing_missing_passes():
    t = tree(LIVE)
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    ff = write({'failures': {}})
    code, out = run(['check', '--tree', t, '--manifest', man, '--fetch-failures', ff])
    assert code == 0, (code, out)
    assert 'would be deleted (0 approved)' in out, out


@case
def every_missing_file_explained_by_the_failure_list_passes():
    t = tree({'index.html': b'a', 'js/app.js': b'c'})
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    ff = write({'failures': {'/dl/paid.pdf': 'http-401', '/gone.txt': 'http-404'}})
    code, out = run(['check', '--tree', t, '--manifest', man, '--fetch-failures', ff])
    assert code == 0, (code, out)
    assert '2 could not be fetched' in out, out
    assert '0 would be deleted' in out, out


@case
def no_manifest_refuses_instead_of_passing():
    t = tree(LIVE)
    code, out = run(['check', '--tree', t, '--manifest', '/nonexistent/manifest.json'])
    assert code == 4, (code, out)
    assert 'nothing was compared' in out, out


@case
def a_missing_failure_list_warns_loudly():
    t = tree({'index.html': b'a'})
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    code, out = run(['check', '--tree', t, '--manifest', man, '--fetch-failures', '/nonexistent/ff.json'])
    assert code == 1, (code, out)
    assert 'WARNING: no fetch-failure list' in out, out


@case
def an_approved_deletion_is_reported_not_refused():
    t = tree({'index.html': b'a', 'js/app.js': b'c', 'dl/paid.pdf': b'b'})
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    ff = write({'failures': {}})
    allow = tempfile.mktemp(prefix='allow-')
    open(allow, 'w').write('gone.txt\n')
    code, out = run(['check', '--tree', t, '--manifest', man, '--fetch-failures', ff, '--allow-delete', allow])
    assert code == 0, (code, out)
    assert 'DELETE (approved): gone.txt' in out, out


@case
def the_failure_list_is_found_from_the_environment():
    t = tree({'index.html': b'a', 'js/app.js': b'c'})
    man = write({'files': {k: len(v) for k, v in LIVE.items()}})
    ff = write({'failures': {'/dl/paid.pdf': 'http-401', '/gone.txt': 'http-404'}})
    code, out = run(['check', '--tree', t, '--manifest', man], {'MYE_FETCH_FAILURES': ff})
    assert code == 0, (code, out)
    assert 'fetch failures read from' in out, out


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print('ok    ' + fn.__name__)
        except AssertionError as e:
            failed += 1
            print('FAIL  ' + fn.__name__ + '  ' + str(e)[:400])
    print('%d/%d passed' % (len(CASES) - failed, len(CASES)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
