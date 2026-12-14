#!/usr/bin/env python3
"""The rebuild must take its file list from PRODUCTION, never from a preview.

It used to take deps[0], the newest deployment of any environment. A preview is a deployment, so a
mirror could be rebuilt from a preview branch and then deployed to production, shipping whatever the
preview contained. This test fails if that comes back.

    python3 tools/deploy/test_rebuild_pins_production.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))  # repo root
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools'))

import rebuild_deploy_dir as r  # noqa: E402


def dep(short, env, created, ident):
    return {'short_id': short, 'environment': env, 'created_on': created, 'id': ident}


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def newest_preview_does_not_win():
    deps = [dep('preview-1', 'preview', '2026-12-14T07:04:38Z', '1'),
            dep('prod-1', 'production', '2026-12-14T05:54:06Z', '2')]
    got = r.pick_production(deps)
    assert got['short_id'] == 'prod-1', got


@case
def the_newest_production_wins_among_several():
    deps = [dep('prod-old', 'production', '2026-12-13T10:00:00Z', '1'),
            dep('prod-new', 'production', '2026-12-14T05:54:06Z', '2'),
            dep('preview', 'preview', '2026-12-14T09:00:00Z', '3')]
    assert r.pick_production(deps)['short_id'] == 'prod-new'


@case
def no_production_refuses_instead_of_taking_a_preview():
    deps = [dep('p1', 'preview', '2026-12-14T07:00:00Z', '1'),
            dep('p2', 'preview', '2026-12-14T08:00:00Z', '2')]
    try:
        r.pick_production(deps)
    except SystemExit as e:
        assert 'refusing' in str(e), e
        return
    raise AssertionError('it picked a preview instead of refusing')


@case
def a_deployment_without_an_environment_field_is_not_production():
    deps = [{'short_id': 'x', 'created_on': '2026-12-14T09:00:00Z', 'id': '1'},
            dep('prod', 'production', '2026-12-14T05:00:00Z', '2')]
    assert r.pick_production(deps)['short_id'] == 'prod'


@case
def the_failure_list_is_written_outside_the_tree():
    # a file inside the tree would be uploaded by the deploy
    assert not r.FAILURES.rstrip('/').startswith(r.OUT.rstrip('/') + '/'), (r.OUT, r.FAILURES)
    assert r.FAILURES.startswith(r.OUT.rstrip('/') + '.'), (r.OUT, r.FAILURES)


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print('ok    ' + fn.__name__)
        except AssertionError as e:
            failed += 1
            print('FAIL  ' + fn.__name__ + '  ' + str(e)[:300])
    print('%d/%d passed' % (len(CASES) - failed, len(CASES)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
