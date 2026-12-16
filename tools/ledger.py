#!/usr/bin/env python3
"""Append-only ledger of lessons written and lessons gone green.

One line per event, timestamped when the event is recorded. It is NOT backfilled from file
mtimes: a ledger reconstructed from file times is a file count wearing a ledger's name, and
the whole reason this exists is that the counters could not tell a rate from a state.

  ledger.py written --lesson <id> --pack <pack> [--pages N] --by <lane>
  ledger.py green   --lesson <id> --gate <result> [--build <hash>] --by <lane>
  ledger.py report  [--hours 24]
  ledger.py check                      validate every line, write nothing

Nothing here deletes or rewrites a line. A correction is a new line with --corrects <line-no>.
"""
import argparse, json, os, sys
from datetime import datetime, timezone, timedelta

LEDGER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'docs', 'ledger', 'lessons.jsonl')

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def read():
    if not os.path.exists(LEDGER):
        return []
    out = []
    for n, line in enumerate(open(LEDGER, encoding='utf-8'), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            rec = json.loads(line)
        except Exception as e:
            raise SystemExit('line %d is not JSON: %s' % (n, e))
        rec['_line'] = n
        out.append(rec)
    return out

def append(rec):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + '\n')
    print('appended to %s: %s' % (LEDGER, json.dumps(rec, ensure_ascii=False, sort_keys=True)))

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('written', 'green'):
        p = sub.add_parser(name)
        p.add_argument('--lesson', required=True)
        p.add_argument('--pack', default='')
        p.add_argument('--pages', type=int, default=None)
        p.add_argument('--gate', default='')
        p.add_argument('--build', default='')
        p.add_argument('--by', required=True, help='the lane recording the event')
        p.add_argument('--corrects', type=int, default=None, help='line number this corrects')
        p.add_argument('--dry', action='store_true')
    r = sub.add_parser('report')
    r.add_argument('--hours', type=int, default=24)
    sub.add_parser('check')
    a = ap.parse_args()

    if a.cmd == 'check':
        recs = read()
        bad = [x for x in recs if 'ts' not in x or 'event' not in x or 'lesson' not in x]
        print('%d record(s), %d malformed' % (len(recs), len(bad)))
        return 1 if bad else 0

    if a.cmd == 'report':
        recs = read()
        since = datetime.now(timezone.utc) - timedelta(hours=a.hours)
        inwin = []
        for x in recs:
            try:
                t = datetime.fromisoformat(x['ts'])
            except Exception:
                continue
            if t >= since:
                inwin.append(x)
        w = [x for x in inwin if x['event'] == 'written']
        g = [x for x in inwin if x['event'] == 'green']
        first = min([x['ts'] for x in recs], default=None)
        print('ledger starts %s, %d record(s) total' % (first or 'never written', len(recs)))
        print('last %dh: %d lesson(s) written, %d green' % (a.hours, len(w), len(g)))
        green_ids = {x['lesson'] for x in g}
        print('written in window and green: %d' % len({x['lesson'] for x in w} & green_ids))
        return 0

    rec = {'ts': now(), 'event': a.cmd, 'lesson': a.lesson, 'pack': a.pack,
           'by': a.by, 'recorded_by': 'tools/ledger.py'}
    if a.pages is not None: rec['pages'] = a.pages
    if a.gate: rec['gate'] = a.gate
    if a.build: rec['build'] = a.build
    if a.corrects is not None: rec['corrects'] = a.corrects
    if a.dry:
        print('dry run, would append: %s' % json.dumps(rec, ensure_ascii=False, sort_keys=True))
        return 0
    append(rec)
    return 0

if __name__ == '__main__':
    sys.exit(main())
