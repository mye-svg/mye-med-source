#!/usr/bin/env python3
"""Credit audit for the practical card stores.

Every card that carries a CC BY or CC BY-SA licence must name its author. That is the
licence condition, not a house style: an image under CC BY with the photographer's name
stripped is an attribution failure in a product that sells sections.

A card whose image is a plate drawn for this app is credited "MYE" with licence
"Original work". A card whose image is a re-hosted Commons photograph keeps its
photographer, its licence and its src URL. Writing MYE over a Commons photograph would
credit the owner for work he did not make and strip an attribution the licence requires,
so that is an ERROR too - the same fault in the other direction.

    usage: credit_audit.py <practical/data.json> [--stores] [--blocking] [--json] [--max-report N]

Modes:
  default      report only: prints what it finds and exits 0
  --blocking   exits 1 when any ERROR is present, for use as a publish gate

2026-12-14: written because publish.sh has called this file since it was written and the
file did not exist, so the supported publish path refused every run at exit 14 and the
audit had never once run. Report-only until the parent says it may block.
"""
import argparse
import glob
import json
import os
import re
import sys

CC_BY = re.compile(r'^CC[ -]BY', re.I)
ORIGINAL = re.compile(r'^(original work|cc0)', re.I)
EMPTY_AUTHOR = re.compile(r'^\s*,')

ERROR = 'error'
WARN = 'warn'


def cards_of(obj):
    """Yield every card dict in a store, whatever its nesting."""
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            if isinstance(cur.get('id'), str) and ('img' in cur or 'q' in cur):
                yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


BOILER = re.compile(r'^(cc[ -]by|cc0|public domain|pd-|via wikimedia|self$|own work$|https?://)', re.I)


def author_of(credit):
    """The author is the first comma-separated part that names someone.

    Credits are written "Author, licence, via source", but a pipeline that lost the
    author left a leading empty part behind: ", , via Wikimedia Commons". Licence names,
    "Public domain", "Self" and the trailing "via Wikimedia Commons" are boilerplate, not
    authors, so they are skipped; '' means the credit names nobody, whatever else it says.
    """
    for part in credit.split(','):
        part = part.strip()
        if part and not BOILER.match(part):
            return part
    return ''


def classify(card):
    """Return a list of (severity, code, detail) for one card."""
    out = []
    lic = (card.get('lic') or '').strip()
    credit = (card.get('credit') or '').strip()
    src = (card.get('src') or '').strip()
    img = (card.get('img') or '').strip()
    is_cc = bool(CC_BY.match(lic))

    if is_cc:
        if not credit:
            out.append((ERROR, 'cc_no_credit', 'CC BY licence with no credit line at all'))
        elif not author_of(credit):
            out.append((ERROR, 'cc_nameless_credit',
                        'CC BY licence, credit carries no author name: %r' % credit))
        if credit == 'MYE':
            out.append((ERROR, 'cc_credited_to_owner',
                        'CC BY licence but the credit says MYE - a Commons image credited to the owner'))
    else:
        if credit and not author_of(credit):
            sev = WARN if ORIGINAL.match(lic) else ERROR
            out.append((sev, 'nameless_credit',
                        'licence %r, credit carries no author name: %r' % (lic, credit)))
        if credit == 'MYE' and src and ORIGINAL.match(lic):
            out.append((WARN, 'stale_src_on_drawn_plate',
                        'drawn plate credited MYE but still carries a Commons src'))
    if img and not (img.startswith('http://') or img.startswith('https://')):
        out.append((WARN, 'relative_img', 'img is not an absolute URL: %r' % img[:60]))
    return out


def audit_files(paths):
    findings = []
    totals = {'cards': 0, 'cc_cards': 0, 'empty_img': 0}
    for path in paths:
        try:
            obj = json.load(open(path, encoding='utf-8'))
        except Exception as exc:                      # unreadable store is an ERROR, not a skip
            findings.append({'file': path, 'card': '-', 'severity': ERROR,
                             'code': 'unreadable_store', 'detail': str(exc)[:200]})
            continue
        for card in cards_of(obj):
            totals['cards'] += 1
            if CC_BY.match((card.get('lic') or '').strip()):
                totals['cc_cards'] += 1
            if not (card.get('img') or '').strip():
                totals['empty_img'] += 1
            for sev, code, detail in classify(card):
                findings.append({'file': os.path.basename(path), 'card': card.get('id'),
                                 'severity': sev, 'code': code, 'detail': detail,
                                 'lic': card.get('lic'), 'credit': card.get('credit'),
                                 'src': card.get('src'), 'img': card.get('img')})
    return findings, totals


def main(argv=None):
    ap = argparse.ArgumentParser(description='Audit card credits and licences.')
    ap.add_argument('store', help='path to practical/data.json (shards found next to it)')
    ap.add_argument('--stores', action='store_true', help='also audit practical/d/*.json shards')
    ap.add_argument('--blocking', action='store_true', help='exit 1 when an ERROR is present')
    ap.add_argument('--json', action='store_true', help='emit the report as JSON')
    ap.add_argument('--max-report', type=int, default=25, help='examples to print (default 25)')
    ap.add_argument('--report', default='/tmp/mye/credit-audit.json', help='where to write the JSON report')
    args = ap.parse_args(argv)

    paths = [args.store]
    if args.stores:
        paths += sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(args.store)), 'd', '*.json')))
    findings, totals = audit_files(paths)
    errors = [f for f in findings if f['severity'] == ERROR]
    warns = [f for f in findings if f['severity'] == WARN]
    by_code = {}
    for f in findings:
        by_code.setdefault((f['severity'], f['code']), []).append(f)

    report = {'mode': 'blocking' if args.blocking else 'report-only',
              'files': paths, 'totals': totals,
              'errors': len(errors), 'warnings': len(warns),
              'by_code': {('%s/%s' % k): len(v) for k, v in by_code.items()},
              'findings': findings}
    try:
        os.makedirs(os.path.dirname(args.report), exist_ok=True)
        json.dump(report, open(args.report, 'w'), indent=1)
    except Exception as exc:
        print('credit_audit: could not write report: %s' % exc, file=sys.stderr)

    distinct = {}
    for f in findings:
        distinct.setdefault((f['severity'], f['code']), set()).add(f['card'])
    report['distinct_cards'] = {('%s/%s' % k): len(v) for k, v in distinct.items()}

    if args.json:
        json.dump({k: v for k, v in report.items() if k != 'findings'}, sys.stdout, indent=1)
        print()
    else:
        print('CREDIT AUDIT (%s): %d card(s) over %d store(s); %d CC BY card(s)' %
              (report['mode'], totals['cards'], len(paths), totals['cc_cards']))
        for (sev, code), items in sorted(by_code.items()):
            print('  %-5s %-26s %d row(s), %d card(s)' % (sev.upper(), code, len(items), len(distinct[(sev, code)])))
            for f in items[:args.max_report]:
                print('        %-14s %-32s %s' % (f['file'], f['card'], f['detail']))
            if len(items) > args.max_report:
                print('        ... %d more in %s' % (len(items) - args.max_report, args.report))
        if not findings:
            print('  no findings')
        print('  empty img (no picture at all): %d - not a credit fault, counted so it cannot pass unnoticed'
              % totals['empty_img'])
        print('  report: %s' % args.report)
    if args.blocking and errors:
        print('CREDIT AUDIT: %d ERROR(s) - blocking mode refuses' % len(errors))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
