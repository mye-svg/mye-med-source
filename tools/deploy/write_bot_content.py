#!/usr/bin/env python3
"""Write bot-content units into the per-subject files, and refuse to do it unless the split
still says the same thing as the monolith the worker reads today.

Why this exists
---------------
data/bot-content.json is 24.45 MiB against a 25 MiB per-file cap, so the next ordinary lesson
publish trips the ceiling. The split into data/bot-content/<sid>.json has been staged but
nothing writes to it, which means the first person to publish would either edit the monolith
and make it bigger, or hand-edit a subject file and break the one thing that matters: that the
union of the subject files is the same content as the monolith.

A split that silently loses a question is the failure that takes weeks to notice and looks like
the bot hallucinating, so this refuses far more than it accepts:

  1. a row-count guard runs before anything expensive - a truncated subject file fails here;
  2. the union of the subject files must equal the monolith in every unit key and every
     question before a write is allowed at all; a difference in chunks or words is allowed
     only with --declare, and the declaration prints with the numbers;
  3. the write itself is refused if the subject file would cross the cap, naming the file and
     the headroom;
  4. a unit that already exists is replaced only when its questions are identical, because a
     silent question rewrite is exactly what this is here to stop;
  5. the file is written through a temp file and a rename, so a killed write leaves the old
     file rather than half of the new one.

usage:
  write_bot_content.py --tree /tmp/msk22 --check
  write_bot_content.py --tree /tmp/msk22 --sid pganatpath --units new-units.json [--declare "why"] [--dry]
  write_bot_content.py --tree /tmp/msk22 --self-test
"""
import argparse, json, os, sys, time

CAP = 25 * 1024 * 1024
MIN_UNITS = 1


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def key(u):
    return (str(u.get('sid')), str(u.get('unit')))


def questions(u):
    return json.dumps(u.get('qs'), sort_keys=True)


def subject_files(tree):
    d = os.path.join(tree, 'data', 'bot-content')
    if not os.path.isdir(d):
        return {}
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith('.json') and not f.startswith('_'):
            out[f[:-5]] = os.path.join(d, f)
    return out


def union(files):
    """Every unit in the split, keyed, plus the file each one lives in."""
    units = {}
    dupes = []
    for sid, path in files.items():
        try:
            doc = load(path)
        except Exception as e:                                    # noqa: BLE001
            raise SystemExit('REFUSED: cannot read %s (%s) - a truncated file fails here, '
                             'before any parity work' % (path, e))
        us = doc.get('units')
        if not isinstance(us, list) or len(us) < MIN_UNITS:
            raise SystemExit('REFUSED: %s carries no units list' % path)
        for u in us:
            k = key(u)
            if k in units:
                dupes.append(k)
            units[k] = (u, sid)
    return units, dupes


def compare(mono, units):
    """Every way the split can disagree with the monolith, counted and named."""
    mk = {key(u): u for u in mono.get('units', [])}
    missing = [k for k in mk if k not in units]
    extra = [k for k in units if k not in mk]
    qdiff = [k for k in mk if k in units and questions(mk[k]) != questions(units[k][0])]
    soft = [k for k in mk if k in units and questions(mk[k]) == questions(units[k][0])
            and json.dumps(mk[k], sort_keys=True) != json.dumps(units[k][0], sort_keys=True)]
    soft_detail = {k: (units[k][0], mk[k]) for k in soft}
    tokens = (sum(len(u.get('words') or []) for u in mk.values()),
              sum(len(units[k][0].get('words') or []) for k in units))
    return {'monolith': len(mk), 'split': len(units), 'missing': missing, 'extra': extra,
            'questions_differ': qdiff, 'soft_differ': soft, 'soft_detail': soft_detail,
            'tokens': tokens}


def report(c):
    print('units: monolith %d, split %d' % (c['monolith'], c['split']))
    # Printed beside the parity table on purpose: on 16 Dec a split that passed every
    # structural check had a word count of 597,349 against the monolith's 425,396, which is
    # the sentence that says "a different index over a different vocabulary" without running
    # a single query.
    print('word tokens: monolith %d, split %d' % (c['tokens'][0], c['tokens'][1]))
    print('  in the monolith and not in the split : %d' % len(c['missing']))
    print('  in the split and not in the monolith : %d' % len(c['extra']))
    print('  questions that differ                : %d' % len(c['questions_differ']))
    print('  units differing only in chunks/words : %d' % len(c['soft_differ']))
    # Print the first few differences in full rather than a count: "294 differ" sends someone
    # to write a diff tool, "unit X has 567 words here and 135 there" tells them what happened.
    for label, ks in (('MISSING', c['missing']), ('EXTRA', c['extra']),
                      ('QUESTION-DIFF', c['questions_differ'])):
        for k in ks[:5]:
            print('    %-13s %s' % (label, ' / '.join(k)))
    for k in c['soft_differ'][:3]:
        a, b = c['soft_detail'][k]
        print('    DIFFERS-ONLY-IN-WORDS  %s' % ' / '.join(k))
        for fld in ('chunks', 'words'):
            if a.get(fld) != b.get(fld):
                la = a.get(fld) if not isinstance(a.get(fld), list) else '%d item(s)' % len(a.get(fld))
                lb = b.get(fld) if not isinstance(b.get(fld), list) else '%d item(s)' % len(b.get(fld))
                print('        %-7s split %s   monolith %s' % (fld, la, lb))


def retrieval_verdict(path, max_age_min):
    """Refuse a declared words difference without a fresh comparison that is not a regression."""
    if not path:
        print('REFUSED: a declared words difference needs --retrieval-check <json> from '
              'check_bot_retrieval.py. Content parity is not behaviour parity.')
        return 1
    if not os.path.exists(path):
        print('REFUSED: no retrieval comparison at %s' % path)
        return 1
    try:
        r = json.load(open(path, encoding='utf-8'))
    except Exception as e:                                        # noqa: BLE001
        print('REFUSED: cannot read the retrieval comparison (%s)' % e)
        return 1
    age = time.time() - float(r.get('generated_at', 0) or 0)
    if age > max_age_min * 60:
        print('REFUSED: the retrieval comparison is %.0f minutes old, over the %d-minute limit - '
              'run check_bot_retrieval.py again' % (age / 60.0, max_age_min))
        return 1
    m, sp = r.get('monolith_self_hit1'), r.get('split_self_hit1')
    if m is None or sp is None:
        print('REFUSED: the comparison does not carry monolith_self_hit1 and split_self_hit1')
        return 1
    if sp < m - 0.01:
        print('REFUSED: the split retrieves worse than the monolith - self-hit@1 %.3f against '
              '%.3f over %s questions. The declare path cannot cover a retrieval regression.'
              % (sp, m, r.get('questions', '?')))
        return 1
    print('RETRIEVAL OK: self-hit@1 split %.3f against monolith %.3f over %s questions, '
          '%.0f minutes old' % (sp, m, r.get('questions', '?'), age / 60.0))
    return 0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='/tmp/msk22')
    ap.add_argument('--sid')
    ap.add_argument('--units', help='JSON file holding a list of units to append')
    ap.add_argument('--declare', default='', help='why a chunks/words difference is intended')
    ap.add_argument('--retrieval-check', default='', help='JSON from check_bot_retrieval.py --json-out')
    ap.add_argument('--retrieval-max-age', type=float, default=60.0, help='minutes')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)

    mono_path = os.path.join(a.tree, 'data', 'bot-content.json')
    files = subject_files(a.tree)
    if not files:
        raise SystemExit('REFUSED: no per-subject files under data/bot-content/')
    mono = load(mono_path)
    units, dupes = union(files)
    if dupes:
        print('REFUSED: %d unit key(s) appear in more than one subject file, first: %s'
              % (len(dupes), ' / '.join(dupes[0])))
        return 1

    c = compare(mono, units)
    report(c)
    hard = len(c['missing']) or len(c['extra']) or len(c['questions_differ'])
    if hard:
        print('REFUSED: the split and the monolith disagree on content, not just on wording. '
              'Nothing was written; fix the disagreement first.')
        return 1
    if c['soft_differ'] and not a.declare:
        print('REFUSED: %d unit(s) differ from the monolith in chunks/words only. '
              'That is a retrieval change, so it needs --declare "<why it is intended>".'
              % len(c['soft_differ']))
        return 1
    if c['soft_differ']:
        # A declaration is not enough on its own. On 16 Dec the 294-unit words difference was
        # declared and it had destroyed the index: self-hit@1 0.583 to 0.030. So a declared
        # words difference must carry a retrieval comparison that is fresh and shows the split
        # is not worse - and a MISSING or STALE comparison refuses too, because an override
        # that passes because the check was never run is the same hole in a different place.
        rc = retrieval_verdict(a.retrieval_check, a.retrieval_max_age)
        if rc:
            return 1
        print('DECLARED: %d unit(s) differ in chunks/words - %s' % (len(c['soft_differ']), a.declare))
    if a.check:
        print('CHECK OK: the split says the same thing as the monolith')
        return 0

    if not a.sid or not a.units:
        print('nothing to write: pass --sid and --units, or --check')
        return 0

    target = os.path.join(a.tree, 'data', 'bot-content', a.sid + '.json')
    doc = load(target) if os.path.exists(target) else {'v': 1, 'subject': a.sid, 'units': []}
    new = load(a.units)
    if not isinstance(new, list):
        raise SystemExit('REFUSED: --units must hold a JSON list of units')
    have = {key(u): u for u in doc['units']}
    added = replaced = 0
    for u in new:
        k = key(u)
        if k[0] != a.sid:
            raise SystemExit('REFUSED: unit %s belongs to subject %s, not %s' % (' / '.join(k), k[0], a.sid))
        if k in have:
            if questions(have[k]) != questions(u):
                raise SystemExit('REFUSED: %s already exists with different questions - a silent '
                                 'question rewrite is not a write this tool will make' % ' / '.join(k))
            have[k] = u
            replaced += 1
        else:
            have[k] = u
            added += 1
    doc['units'] = list(have.values())
    blob = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    size = len(blob.encode('utf-8'))
    print('writing %s: %d unit(s) added, %d replaced, %d total, %d bytes (cap %d, headroom %d)'
          % (a.sid + '.json', added, replaced, len(doc['units']), size, CAP, CAP - size))
    if size > CAP:
        print('REFUSED: %s would be %.2f MiB against a 25 MiB cap, %.2f MiB over'
              % (a.sid + '.json', size / 1048576.0, (size - CAP) / 1048576.0))
        return 1
    if a.dry:
        print('dry run: nothing written')
        return 0
    tmp = target + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write(blob)
    os.replace(tmp, target)
    print('wrote %s' % target)
    print('NOTE: the monolith is now behind the split by %d unit(s); regenerate it before the '
          'worker switch, or the two will disagree.' % (added + replaced))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
