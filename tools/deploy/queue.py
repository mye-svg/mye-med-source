#!/usr/bin/env python3
"""The publish queue the admin panel writes to and the publisher drains.

The panel cannot deploy: Pages assets only change with a new deployment, and the panel
has no write path to GitHub. So a flip writes a job here (KV, same namespace the bot
worker already uses) and the publisher that can deploy -- this sandbox, with wrangler --
drains it. The panel reads the state back, which is why a job that never runs shows as
queued/stalled instead of a fake "done".

States: queued -> running -> deployed | failed | stalled
  deployed  only after the deployment succeeded AND check_paid_off_free_path passed
  failed    with the reason; the part stays free (worst case stays free, never paid-broken)
  stalled   running too long with no update (no publisher awake)

usage:
  queue.py enqueue --key msk/2/1 --action paid|free [--note "why"]
  queue.py list
  queue.py state --id <job> --state running|deployed|failed|stalled [--note "..."]
  queue.py next            # oldest queued job, marks it running
"""
import argparse, json, os, sys, time, urllib.request, uuid

KV_NS = '86cadc82bde646d089bcf54799da57d3'      # medmaster-bot-kv
ACCOUNT = 'bb4e7184eb527fd010fdcb596f4d23ff'
API = 'https://api.cloudflare.com/client/v4/accounts/%s/storage/kv/namespaces/%s' % (ACCOUNT, KV_NS)
TOKEN_PATH = '/home/sandbox/.vault/cloudflare-api-token-677521/password'


def token():
    return open(TOKEN_PATH).read().strip()


def call(method, path, body=None, raw=False, content_type='application/json'):
    url = API + path
    if body is None:
        data = None
    elif raw:
        data = body.encode() if isinstance(body, str) else body
    else:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header('authorization', 'Bearer ' + token())
    req.add_header('content-type', content_type)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        return {'success': False, 'errors': [{'message': e.read().decode()[:200]}]}


def put(key, value, meta=None):
    # KV stores the bytes as given: send the JSON text itself, never a JSON-encoded copy of it
    if meta:
        # metadata rides in a multipart body: the value plus a JSON part
        boundary = '----myequeue'
        body = ('--%s\r\nContent-Disposition: form-data; name="metadata"\r\n\r\n%s\r\n'
                '--%s\r\nContent-Disposition: form-data; name="value"\r\n\r\n%s\r\n--%s--\r\n'
                % (boundary, json.dumps(meta), boundary, value, boundary))
        return call('PUT', '/values/' + urllib.parse.quote(key, safe=''), body, raw=True,
                    content_type='multipart/form-data; boundary=' + boundary)
    return call('PUT', '/values/' + urllib.parse.quote(key, safe=''), value, raw=True)


def load_jobs():
    out = []
    for name in listing():
        j = load(name)
        if isinstance(j, dict):
            out.append(j)
    return out


def get(key):
    r = call('GET', '/values/' + urllib.parse.quote(key, safe=''))
    return r


def listing():
    r = call('GET', '/keys?prefix=deploy%3A')
    if not r.get('success'):
        return []
    return [k['name'] for k in r.get('result', [])]


def load(key):
    req = urllib.request.Request(API + '/values/' + urllib.parse.quote(key, safe=''))
    req.add_header('authorization', 'Bearer ' + token())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            v = json.loads(r.read().decode())
        # tolerate a value that was stored double-encoded by an older writer
        if isinstance(v, str):
            v = json.loads(v)
        return v if isinstance(v, dict) else None
    except Exception:
        return None


def save(job):
    job['updated'] = int(time.time())
    return put('deploy:' + job['id'], json.dumps(job, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('enqueue'); e.add_argument('--key', required=True)
    e.add_argument('--action', required=True, choices=['paid', 'free']); e.add_argument('--note', default='')
    sub.add_parser('list')
    s = sub.add_parser('state'); s.add_argument('--id', required=True)
    s.add_argument('--state', required=True, choices=['queued', 'running', 'deployed', 'failed', 'stalled'])
    s.add_argument('--note', default='')
    sub.add_parser('next')
    c = sub.add_parser('cancel'); c.add_argument('--id', required=True)
    a = ap.parse_args()

    if a.cmd == 'enqueue':
        job = {'id': uuid.uuid4().hex[:12], 'key': a.key, 'action': a.action, 'note': a.note,
               'state': 'queued', 'created': int(time.time()), 'updated': int(time.time())}
        r = save(job)
        print(json.dumps({'ok': bool(r.get('success')), 'job': job}, ensure_ascii=False))
        return 0 if r.get('success') else 1

    if a.cmd == 'list':
        jobs = [j for j in (load(k) for k in listing()) if j]
        jobs.sort(key=lambda j: j.get('created', 0))
        for j in jobs:
            print(f"{j['id']}  {j['state']:9} {j['action']:5} {j['key']:16} {j.get('note','')}")
        print(f'{len(jobs)} job(s)')
        return 0

    if a.cmd == 'next':
        jobs = [j for j in (load(k) for k in listing()) if j and j.get('state') == 'queued']
        jobs.sort(key=lambda j: j.get('created', 0))
        if not jobs:
            print('no queued job'); return 0
        j = jobs[0]; j['state'] = 'running'; save(j)
        print(json.dumps(j, ensure_ascii=False)); return 0

    if a.cmd == 'cancel':
        r = call('DELETE', '/values/' + urllib.parse.quote('deploy:' + a.id, safe=''))
        print(json.dumps({'ok': bool(r.get('success')), 'id': a.id}))
        return 0 if r.get('success') else 1

    if a.cmd == 'state':
        j = load('deploy:' + a.id)
        if not j:
            print('no such job'); return 1
        j['state'] = a.state
        if a.note:
            j['note'] = a.note
        r = save(j)
        print(json.dumps({'ok': bool(r.get('success')), 'job': j}, ensure_ascii=False))
        return 0 if r.get('success') else 1
    return 2


if __name__ == '__main__':
    import urllib.parse
    sys.exit(main())
