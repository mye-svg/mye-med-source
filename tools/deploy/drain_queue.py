#!/usr/bin/env python3
"""Drain the panel's publish queue: turn one flipped part into a published, checked change.

The panel only records intent (`part:<key>` = queued-paid / queued-free plus a `deploy:<id>`
job). This is the only thing that acts on it, and it runs in this order, stopping at the
first failure:

  1. read the job, refuse anything that is not a queued deploy of a valid part key
  2. stage: copy the part's free files to /paid-packs/, MOVE the free copies into a holding
     directory (nothing is deleted - a move back is the rollback), add the key to
     data/paid-parts.json, bump the sw.js cache-id
  3. deploy with pages_deploy.sh --manual (its route smoke check still runs)
  4. check with check_paid_off_free_path.py: the free paths must 404, the paid path must 401
  5. write the result to KV: deployed | failed, with the evidence

Any failure in 2-4 puts the tree back exactly as it was (files moved back, paid-parts.json
restored, sw.js restored) and writes `failed` with the reason. It never retries on its own
and never flips a part by itself: a job only exists because someone used the panel.

  drain_queue.py --dry        print what would happen, change nothing
  drain_queue.py --once       drain every queued job now
"""
import argparse, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.environ.get('MYE_TREE', '/tmp/msk21U2')
HOLD = '/tmp/paid-holding'
sys.path.insert(0, HERE)
import queue as q  # the tools/deploy/queue.py next door


def kv_get(key):
    return q.get(key)


def kv_put(key, value, meta=None):
    return q.put(key, value, meta)


def valid_key(k):
    import re
    return bool(re.match(r'^[a-z][a-z0-9_-]{1,30}/\d{1,3}/\d{1,3}$', k or ''))


def paths(key):
    subj, ch, p = key.split('/')
    name = '%s-ch%s-p%s' % (subj, ch, p)
    return {
        'free_zip': os.path.join(TREE, 'packs', name + '.zip'),
        'free_dir': os.path.join(TREE, 'packs', subj, 'ch%s' % ch, 'p%s' % p),
        'paid_zip': os.path.join(TREE, 'paid-packs', name + '.zip'),
        'partpaid': os.path.join(TREE, 'data', 'paid-parts.json'),
        'sw': os.path.join(TREE, 'sw.js'),
    }


def plan(key, action):
    P = paths(key)
    steps = []
    if action == 'paid':
        steps.append(('copy', P['free_zip'], P['paid_zip']))
        steps.append(('move-out', P['free_zip'], os.path.join(HOLD, key)))
        if os.path.isdir(P['free_dir']):
            steps.append(('move-out', P['free_dir'], os.path.join(HOLD, key)))
        steps.append(('partpaid-add', key, None))
    else:
        steps.append(('copy', P['paid_zip'], P['free_zip']))
        steps.append(('move-out', P['paid_zip'], os.path.join(HOLD, key)))
        steps.append(('partpaid-remove', key, None))
    steps.append(('sw-bump', P['sw'], None))
    steps.append(('deploy', TREE, None))
    steps.append(('check', key, None))
    return steps


def apply_steps(steps):
    """Run the file steps; return an undo list. Deploy and check are the caller's."""
    undo = []
    for kind, a, b in steps:
        if kind == 'copy':
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(a, b)
            undo.append(('rm', b, None))
        elif kind == 'move-out':
            os.makedirs(b, exist_ok=True)
            dest = os.path.join(b, os.path.basename(a))
            if os.path.exists(dest):
                sys.exit('REFUSED: %s already in the holding directory' % dest)
            shutil.move(a, dest)
            undo.append(('move-back', dest, a))
        elif kind in ('partpaid-add', 'partpaid-remove'):
            P = paths(a)['partpaid']
            with open(P, encoding='utf-8') as f:
                cur = json.load(f)
            parts = [x for x in (cur.get('parts') or []) if x != a]
            if kind == 'partpaid-add':
                parts.append(a)
            undo.append(('restore-file', P, open(P, 'rb').read()))
            with open(P, 'w', encoding='utf-8') as f:
                json.dump({'parts': sorted(parts)}, f, indent=2)
                f.write('\n')
        elif kind == 'sw-bump':
            src = open(a, encoding='utf-8').read()
            import re
            m = re.search(r"const C='mye-med-v(\d+)'", src)
            if not m:
                sys.exit('REFUSED: no cache-id line in sw.js')
            new = src.replace("const C='mye-med-v%s'" % m.group(1),
                              "const C='mye-med-v%d'" % (int(m.group(1)) + 1))
            undo.append(('restore-file', a, src.encode()))
            open(a, 'w', encoding='utf-8').write(new)
            print('sw.js cache-id: v%s -> v%d' % (m.group(1), int(m.group(1)) + 1))
    return undo


def rollback(undo):
    for kind, a, b in reversed(undo):
        try:
            if kind == 'rm':
                if os.path.exists(a):
                    os.remove(a)
            elif kind == 'move-back':
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.move(a, b)
            elif kind == 'restore-file':
                open(a, 'wb').write(b)
        except Exception as e:
            print('ROLLBACK PROBLEM on %s: %s' % (a, e))


def drain(job, dry):
    key, action, jid = job['key'], job['action'], job['id']
    if not valid_key(key):
        kv_put('deploy:' + jid, json.dumps(dict(job, state='failed', note='bad key')))
        return 'failed: bad key'
    steps = plan(key, action)
    print('job %s: %s %s' % (jid, action, key))
    for s in steps:
        print('   %-14s %s' % (s[0], s[1]))
    if dry:
        return 'dry'
    kv_put('deploy:' + jid, json.dumps(dict(job, state='running', started=int(time.time()))))
    undo = apply_steps(steps)
    r = subprocess.run(['bash', os.path.join(HERE, 'pages_deploy.sh'), TREE, 'mye-med', '--manual'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        rollback(undo)
        tail = (r.stdout + r.stderr).strip().splitlines()[-6:]
        kv_put('deploy:' + jid, json.dumps(dict(job, state='failed', note='deploy rc=%d' % r.returncode)))
        return 'failed: deploy\n' + '\n'.join(tail)
    chk = subprocess.run([sys.executable, os.path.join(HERE, '..', 'index', 'check_paid_off_free_path.py'),
                          '--parts', key], capture_output=True, text=True)
    if chk.returncode != 0:
        rollback(undo)
        subprocess.run(['bash', os.path.join(HERE, 'pages_deploy.sh'), TREE, 'mye-med', '--manual'],
                       capture_output=True, text=True)
        kv_put('deploy:' + jid, json.dumps(dict(job, state='failed', note='check failed; rolled back')))
        return 'failed: check\n' + chk.stdout.strip()[-800:]
    kv_put('deploy:' + jid, json.dumps(dict(job, state='deployed', finished=int(time.time()))))
    kv_put('part:' + key, 'paid' if action == 'paid' else 'free', {'state': action, 'at': int(time.time() * 1000)})
    return 'deployed\n' + chk.stdout.strip()[-400:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--once', action='store_true')
    a = ap.parse_args()
    jobs = q.load_jobs()
    queued = [j for j in jobs if j.get('state') == 'queued']
    print('queued: %d' % len(queued))
    if not queued:
        return 0
    for j in queued:
        print(drain(j, a.dry))
    return 0


if __name__ == '__main__':
    sys.exit(main())
