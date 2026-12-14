#!/usr/bin/env python3
"""Tests for credit_audit.py. Each one fails when the rule it guards is broken.

    python3 tools/deploy/test_credit_audit.py

No test framework: this repository has none, and a gate needs a test that runs where the gate runs.
Exit 0 means every case behaved.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT = os.path.join(HERE, 'credit_audit.py')


def run(data):
    d = tempfile.mkdtemp(prefix='credit-')
    p = os.path.join(d, 'data.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    r = subprocess.run([sys.executable, AUDIT, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def part(*items):
    return {'items': list(items)}


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def cc_by_image_with_author_passes():
    code, out = run({'anat/1/1': part(
        {'id': 'a1', 'img': 'https://x/1.jpg', 'by': 'MAKY.OREL', 'lic': 'CC BY 4.0', 'src': 'https://c/1'})})
    assert code == 0, (code, out)
    assert '1 images examined' in out, out
    assert '1 under CC BY or CC BY-SA' in out, out


@case
def cc_by_sa_image_without_author_fails():
    code, out = run({'anat/1/1': part(
        {'id': 'a2', 'img': 'https://x/2.jpg', 'by': '', 'lic': 'CC BY-SA 4.0', 'src': 'https://c/2'})})
    assert code == 1, (code, out)
    assert 'NO CREDIT' in out and 'a2' in out, out


@case
def credit_field_counts_as_the_line():
    code, out = run({'anat/1/1': part(
        {'id': 'a3', 'img': 'https://x/3.jpg', 'credit': 'Someone', 'lic': 'CC BY-SA 3.0'})})
    assert code == 0, (code, out)


@case
def licence_spelling_variants_still_need_a_credit():
    for lic in ('cc by 2.0', 'CC-BY 4.0', 'CC BY-SA 3.0 de', 'cc  by-sa 2.5'):
        code, out = run({'p': part({'id': 'v', 'img': 'https://x/v.jpg', 'lic': lic})})
        assert code == 1, (lic, code, out)


@case
def cc0_and_original_work_do_not_need_a_credit():
    code, out = run({'p': part(
        {'id': 'z1', 'img': 'https://x/z1.jpg', 'lic': 'CC0'},
        {'id': 'z2', 'img': 'https://x/z2.jpg', 'lic': 'Original work'},
        {'id': 'z3', 'img': 'https://x/z3.jpg', 'lic': 'Public domain'})})
    assert code == 0, (code, out)
    assert '0 under CC BY or CC BY-SA' in out, out
    assert '3 images examined' in out, out


@case
def zero_images_is_not_a_pass():
    code, out = run({'anat/1/1': part({'id': 'noimg', 'q': 'text only', 'a': 'x'})})
    assert code == 3, (code, out)
    assert 'nothing was audited' in out, out


@case
def empty_object_is_not_a_pass():
    code, out = run({})
    assert code == 3, (code, out)


@case
def missing_file_refuses():
    r = subprocess.run([sys.executable, AUDIT, '/nonexistent/data.json'], capture_output=True, text=True)
    assert r.returncode == 2, (r.returncode, r.stdout + r.stderr)


@case
def unknown_licence_is_counted_not_failed():
    code, out = run({'p': part(
        {'id': 'u1', 'img': 'https://x/u1.jpg'},
        {'id': 'u2', 'img': 'https://x/u2.jpg', 'lic': 'CC BY 4.0', 'by': 'A'})})
    assert code == 0, (code, out)
    assert '1 with no licence value' in out, out


@case
def image_without_source_link_is_named_but_not_failed():
    code, out = run({'p': part(
        {'id': 's1', 'img': 'https://x/s1.jpg', 'lic': 'CC BY 4.0', 'by': 'A'})})
    assert code == 0, (code, out)
    assert 'NO SOURCE' in out and 's1' in out, out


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
