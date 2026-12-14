#!/usr/bin/env python3
"""Refuse a deploy when a CC BY or CC BY-SA image carries no credit line.

The rule, and where it is written down:

* `tools/deploy/publish.sh`: "Credit audit: every CC BY / CC BY-SA image must carry a credit line."
* The owner, 2026-12-12: the sources of the images (Wikimedia CC BY / BY-SA) must be visible to
  users inside the app.
* The licence itself: CC BY and CC BY-SA both require attribution, so an image under either one
  with no author named cannot be shown at all.

What the app actually renders for a practical card is `by`, then `lic`, then a link to the source
(`js/app.js`), so the author field is the credit line a student sees. `credit` is accepted as well
because the data carries both and they agree wherever both exist.

This audits `practical/data.json` only, because that is what publish.sh passes and what the app
renders image by image. Everything it cannot judge is counted and printed rather than guessed at:
images with no licence value are reported as unknown, not failed.

Exit codes:
  0  every image that needs a credit has one
  1  at least one CC BY / CC BY-SA image has no credit line
  2  the file is missing or not readable
  3  no images were examined, so the audit proves nothing (a pass over zero images is not a pass)

    tools/deploy/credit_audit.py practical/data.json
"""
import json
import re
import sys

# CC BY and CC BY-SA in the spellings the data uses: "CC BY 4.0", "CC BY-SA 3.0 de", "cc-by 2.0".
CC_ATTRIBUTION = re.compile(r'^\s*cc[\s-]*by([\s-]*sa)?\b', re.IGNORECASE)


def licence_of(item):
    for key in ('lic', 'license'):
        v = item.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    img = item.get('img')
    if isinstance(img, dict):
        for key in ('lic', 'license'):
            v = img.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return ''


def credit_of(item):
    for key in ('by', 'credit', 'author'):
        v = item.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    img = item.get('img')
    if isinstance(img, dict):
        for key in ('by', 'artist', 'credit', 'author'):
            v = img.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return ''


def has_image(item):
    img = item.get('img')
    if isinstance(img, str):
        return bool(img.strip())
    if isinstance(img, dict):
        return bool(img.get('file') or img.get('u') or img.get('url'))
    return False


def audit(data):
    """Return (examined, needs_credit, credited, findings, unknown_licence, no_source)."""
    examined = 0
    needs_credit = 0
    credited = 0
    findings = []
    unknown = []
    no_source = []

    for part, pv in sorted(data.items()):
        if not isinstance(pv, dict):
            continue
        for item in pv.get('items') or []:
            if not isinstance(item, dict) or not has_image(item):
                continue
            examined += 1
            lic = licence_of(item)
            credit = credit_of(item)
            if not lic:
                unknown.append((part, item.get('id', '?')))
                continue
            if not CC_ATTRIBUTION.match(lic):
                continue
            needs_credit += 1
            if credit:
                credited += 1
                src = item.get('src') or item.get('source_url') or ''
                if not (isinstance(src, str) and src.strip()):
                    no_source.append((part, item.get('id', '?'), lic))
            else:
                findings.append((part, item.get('id', '?'), lic, item.get('title') or item.get('q') or ''))
    return examined, needs_credit, credited, findings, unknown, no_source


def main(argv):
    if len(argv) != 2:
        print('usage: credit_audit.py <practical/data.json>')
        return 2
    path = argv[1]
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print('CREDIT AUDIT: no %s in the deploy tree' % path)
        return 2
    except Exception as e:
        print('CREDIT AUDIT: %s is not readable JSON (%s)' % (path, e))
        return 2
    if not isinstance(data, dict):
        print('CREDIT AUDIT: %s is not the practical data object' % path)
        return 2

    examined, needs_credit, credited, findings, unknown, no_source = audit(data)

    for part, ident, lic, title in findings:
        print('NO CREDIT  %s  %s  %s  %s' % (part, ident, lic, title[:70]))
    for part, ident, lic in no_source:
        print('NO SOURCE  %s  %s  %s (a credit line without a link to the material)' % (part, ident, lic))

    print('CREDIT AUDIT: %d images examined, %d under CC BY or CC BY-SA, %d with a credit line, '
          '%d without, %d with no licence value'
          % (examined, needs_credit, credited, len(findings), len(unknown)))

    if examined == 0:
        print('CREDIT AUDIT: FAILED - nothing was examined, so nothing was audited. '
              'A pass over zero images is not a pass.')
        return 3
    if findings:
        print('CREDIT AUDIT: FAILED - %d image(s) under a licence that requires attribution have no '
              'credit line.' % len(findings))
        return 1
    print('CREDIT AUDIT: OK - every image under CC BY or CC BY-SA names its author.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
