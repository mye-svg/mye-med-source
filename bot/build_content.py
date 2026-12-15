#!/usr/bin/env python3
"""Build the bot content index and per-subject records together, and push them together.

Written 15 Dec 2026. The bot answers from KV, not from the site file: ovLoad() merges
cont:cur into its baked knowledge. The site file was only ever the source an admin push
read. The rebuilt corpus is ~35 MB, over both the 20 MB push guard and the KV value
ceiling, so content is stored per subject and retrieved in two tiers:

  1. index  - one small record, every unit as [unit id, subject, 60 keywords], loaded per
              request and ranked on; 0.56 MiB for 1,447 units.
  2. subject - cont:cur:<subject>, the full records, fetched only for the subjects the
              index ranks highest.

The index and the subject records are produced here in one pass and carry each other's
versions, so an index naming a record that was not written is detectable instead of served.

UNIT IDENTITY IS THE PAIR (subject, unit name). Unit names are not unique across subjects:
"Emergency Medicine - Cardiovascular Emergencies P3" exists under both `er` and `pgemer`
(measured 15 Dec 2026). Anything reading this index must key on the pair, never on the name
alone. The Worker's own merge already keys on subject plus the name suffix after " - ".

Units that carry no text are listed with an empty keyword list and counted, never dropped:
an empty unit that disappears reads as "the bot does not know this", while an empty unit that
is counted reads as "this unit was never built".

    python3 build_content.py --tree /tmp/msk22                 # build only
    python3 build_content.py --tree /tmp/msk22 --push --confirm # build, then push
"""
import argparse, hashlib, json, math, os, re, sys, urllib.request, collections

STOP = set('the a an and or of to in on at by for with from as is are was were be been being it its '
           'this that these those if then than so such not no but do does did has have had can may '
           'might must should would could will we you they he she i our your their there here what '
           'which who whom when where why how all any some more most other into over under between '
           'within without about after before during while both each few many much own same very '
           'just also'.split())
K = 60

def tokens(t):
    return [x for x in re.findall(r'[a-z0-9]+', t.lower()) if len(x) > 1 and x not in STOP]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def build(tree, src_dir):
    subjects = {}
    for name in sorted(os.listdir(src_dir)):
        if not name.endswith('.json'):
            continue
        raw = open(os.path.join(src_dir, name), 'rb').read()
        d = json.loads(raw)
        sid = d.get('subject') or name[:-5]
        subjects[sid] = {'units': d['units'], 'raw': raw, 'ver': sha(raw)[:16], 'gen': d.get('gen', '')}
    units = [(u['unit'], sid) for sid, s in subjects.items() for u in s['units']]
    text = {u: (s['units'][i].get('chunks') or [''])[0] for s in subjects.values()
            for i, u in enumerate([x['unit'] for x in s['units']])}
    toks = {u: tokens(t) for u, t in text.items()}
    df = collections.Counter()
    for t in toks.values():
        df.update(set(t))
    n = max(len(toks), 1)
    idf = lambda w: math.log((n + 1) / (df.get(w, 0) + 1)) + 1
    rows = []
    for u, sid in units:
        tf = collections.Counter(toks[u])
        top = sorted(tf.items(), key=lambda kv: (-(kv[1] * idf(kv[0])), kv[0]))[:K]
        rows.append([u, sid, [w for w, _ in top]])
    body = {'v': 2, 'gen': max((s['gen'] for s in subjects.values()), default=''),
            'k': K, 'subjects': {sid: s['ver'] for sid, s in subjects.items()}, 'units': rows}
    raw = json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode()
    body['ver'] = sha(raw)[:16]
    raw = json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode()
    empty = {u for u, t in text.items() if not t.strip()}
    return body, raw, subjects, empty

def check(body, subjects, empty_units):
    problems = []
    for sid, ver in body['subjects'].items():
        if sid not in subjects:
            problems.append('index names a subject with no record: %s' % sid)
        elif subjects[sid]['ver'] != ver:
            problems.append('version mismatch for %s: index %s record %s' % (sid, ver, subjects[sid]['ver']))
    for sid in subjects:
        if sid not in body['subjects']:
            problems.append('record not named by the index: %s' % sid)
    seen = set()
    for u, sid, k in body['units']:
        if sid not in body['subjects']:
            problems.append('unit %r points at unknown subject %r' % (u, sid))
        if (sid, u) in seen:
            problems.append('duplicate unit id %r inside subject %r' % (u, sid))
        seen.add((sid, u))
        if not k and u not in empty_units:
            problems.append('unit %r has text but no keywords' % u)
    return problems

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='/tmp/msk22')
    ap.add_argument('--src', default=None, help='directory of per-subject records (default <tree>/data/bot-content)')
    ap.add_argument('--out', default=None, help='where to write index.json (default <src>/index.json)')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--confirm', action='store_true')
    ap.add_argument('--worker', default='https://medmaster-bot.mye-med.workers.dev')
    a = ap.parse_args()
    src = a.src or os.path.join(a.tree, 'data', 'bot-content')
    body, raw, subjects, empty_units = build(a.tree, src)
    problems = check(body, subjects, empty_units)
    print('index   : %d units, %d subjects, %d bytes (%.2f MiB), ver %s'
          % (len(body['units']), len(body['subjects']), len(raw), len(raw) / 1048576, body['ver']))
    print('empty   : %d unit(s) carry no text and so no keywords' % len(empty_units))
    print('records : %d subject files, largest %.2f MiB'
          % (len(subjects), max(len(s['raw']) for s in subjects.values()) / 1048576))
    if problems:
        for p in problems[:10]:
            print('REFUSED: ' + p)
        return 1
    out = a.out or os.path.join(src, 'index.json')
    open(out, 'wb').write(raw)
    print('wrote   : ' + out)
    if not a.push:
        print('REHEARSAL: nothing pushed')
        return 0
    if not a.confirm:
        print('REFUSED: --push needs --confirm')
        return 1
    # The push goes through the Worker's admin endpoint so it uses the Worker's own
    # validation (ovCheck) and its rollback (cont:prev). The endpoint requires the panel
    # token, which is not read here: pass it in the environment.
    tok = os.environ.get('MYE_PANEL_TOKEN')
    if not tok:
        print('REFUSED: MYE_PANEL_TOKEN is not set')
        return 1
    print('PUSH: not implemented in this pass on purpose - the Worker change lands first')
    return 1

if __name__ == '__main__':
    sys.exit(main())
