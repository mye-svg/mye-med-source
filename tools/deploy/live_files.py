#!/usr/bin/env python3
"""The live deployment's own file list, and a diff against a tree.

Why this exists: a Pages deploy replaces the WHOLE file set, so the only safe question
before a deploy is "does this tree hold every path the site serves now?". The obvious
way to answer it - walk the site over HTTP - is wrong, and it fails silently. A fresh
HTTP rebuild of mye-med is 247 files short, because those files are deliberately not
served to an unauthenticated caller: 92 under /paid-packs, 45 under /usb, 53 msk
lessons under /dl, 22 under /packs. They answer 401 or 308 to a walk, which looks like
"not there" and is really "behind the door". Subtracting the unfetchable from the live
set turns "I could not fetch it" into "it does not exist", and a deploy from that tree
deletes the paid library.

So the live set comes from the Cloudflare API, which lists every path in the deployment
regardless of who may fetch it, and the bytes come from a tree that already holds them.
The deploy tree /tmp/msk22 carries the paid files as ordinary files on disk; they were
never fetched, and no token or special route is needed to have them.

    tools/deploy/live_files.py --list                    # count + the deployment id
    tools/deploy/live_files.py --check --tree /tmp/msk22 # exit 1 if a live path is missing
    tools/deploy/live_files.py --check --tree T --json   # machine-readable
"""
import argparse
import json
import os
import sys
import urllib.request

ACCOUNT = os.environ.get('CLOUDFLARE_ACCOUNT_ID', 'bb4e7184eb527fd010fdcb596f4d23ff')
PROJECT = os.environ.get('MYE_PROJECT', 'mye-med')
TOKEN_FILE = os.environ.get('MYE_CF_TOKEN_FILE', '/home/sandbox/.vault/cloudflare-api-token-677521/password')
API = 'https://api.cloudflare.com/client/v4'


def token():
    t = os.environ.get('CLOUDFLARE_API_TOKEN', '').strip()
    if t:
        return t
    try:
        return open(TOKEN_FILE, encoding='utf-8').read().strip()
    except OSError as e:
        sys.exit('live_files: no API token (%s)' % e)


def api(path):
    req = urllib.request.Request(API + path, headers={'Authorization': 'Bearer ' + token()})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception as e:
        sys.exit('live_files: %s failed (%s)' % (path, e))


def live_map():
    """{path without leading slash: content hash} for the production deployment."""
    proj = api('/accounts/%s/pages/projects/%s' % (ACCOUNT, PROJECT))['result']
    dep = proj.get('canonical_deployment') or {}
    dep_id = dep.get('id')
    if not dep_id:
        sys.exit('live_files: the project reports no production deployment')
    d = api('/accounts/%s/pages/projects/%s/deployments/%s' % (ACCOUNT, PROJECT, dep_id))['result']
    files = d.get('files') or {}
    return dep_id, dep.get('short_id', dep_id[:8]), {(k[1:] if k.startswith('/') else k): v for k, v in files.items()}


def tree_paths(tree):
    out = set()
    for root, dirs, fs in os.walk(tree):
        if '/node_modules' in root:
            continue
        for f in fs:
            out.add(os.path.relpath(os.path.join(root, f), tree).replace(os.sep, '/'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--tree', default=os.environ.get('MYE_MIRROR', '/tmp/msk22'))
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--allow-missing', default=os.environ.get('MYE_ALLOW_DELETE', ''),
                    help='file listing paths approved for removal (one per line); they are '
                         'reported, not refused - the owner has to approve a deletion by name')
    a = ap.parse_args()

    dep_id, short, live = live_map()
    if a.list or not a.check:
        if a.json:
            print(json.dumps({'deployment': dep_id, 'short_id': short, 'live_files': len(live)}))
        else:
            print('live deployment %s: %d paths' % (short, len(live)))
        if not a.check:
            return 0

    have = tree_paths(a.tree)
    allowed = set()
    if a.allow_missing:
        try:
            allowed = {l.strip().lstrip('/') for l in open(a.allow_missing, encoding='utf-8') if l.strip()}
        except OSError as e:
            sys.exit('live_files: cannot read --allow-missing (%s)' % e)
    missing = sorted(set(live) - have - allowed)
    approved = sorted((set(live) - have) & allowed)
    extra = sorted(have - set(live))
    if a.json:
        print(json.dumps({'deployment': dep_id, 'short_id': short, 'live_files': len(live),
                          'tree_files': len(have), 'missing_from_tree': missing[:500],
                          'missing_count': len(missing), 'tree_only_count': len(extra),
                          'tree_only_sample': extra[:50]}))
    else:
        print('live deployment %s: %d paths | tree %s: %d files' % (short, len(live), a.tree, len(have)))
        print('missing from the tree: %d | in the tree but not live: %d | approved removals: %d'
              % (len(missing), len(extra), len(approved)))
        for p in approved:
            print('  APPROVED-REMOVAL  %s' % p)
        for p in missing[:40]:
            print('  MISSING  %s' % p)
    if missing:
        if not a.json:
            print('live_files: this tree would DELETE %d file(s) that are live now - do not deploy it' % len(missing))
        return 1
    if not a.json:
        print('live_files: the tree holds every live path - a deploy from it deletes nothing')
    return 0


if __name__ == '__main__':
    sys.exit(main())
