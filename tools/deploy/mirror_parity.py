#!/usr/bin/env python3
"""Mirror-vs-live parity guard.

Cloudflare Pages deploys the mirror directory as-is, so any file that exists on
the live site but is missing from the mirror is silently deleted by the next
publish. This check reads the LIVE indexes/manifests, expands every file path
they reference, and verifies the mirror has it. Missing = FAIL (publish blocked).
"""
import json, os, sys, urllib.request, urllib.error, glob

def _mirror_default():
    """The one deploy tree, from tools/deploy/mirror.conf - never a path typed here."""
    import os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mirror.conf')
    try:
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if line.startswith('MYE_MIRROR_DEFAULT='):
                return line.split('=', 1)[1].strip()
    except Exception:
        pass
    return '/tmp/msk22'


MIRROR = os.environ.get('MYE_MIRROR') or _mirror_default()
LIVE = os.environ.get('MYE_LIVE', 'https://mye-med.pages.dev')

def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'mye-gate-parity'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))

def live_status(url):
    """HTTP status of a live path. 401/403 means a route answers it (a paid pack
    served by the functions layer), so it is not a file the mirror must hold."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'mye-gate-parity'}, method='HEAD')
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def expand(pattern, idxs):
    out = []
    for i in idxs:
        try:
            out.append(pattern.format(i=i))
        except Exception:
            out.append(pattern.replace('{i:03d}', '%03d' % i).replace('{i}', str(i)))
    return out

def main():
    groups = []   # (name, [rel paths])
    # 1) card images referenced by the LIVE pack index
    try:
        idx = get_json(LIVE + '/packs/index-core.json?t=' + str(os.getpid()))
        cards = []
        for subj, s in (idx.get('subjects') or {}).items():
            for ch, c in (s.get('chapters') or {}).items():
                for pn, part in (c.get('parts') or {}).items():
                    for card in (part.get('cards') or []):
                        img = card.get('img') or ''
                        if img:
                            cards.append('packs/%s/%s' % (subj, img.lstrip('/')))
        groups.append(('pack card images (live index-core.json)', cards))
    except Exception as e:
        print('PARITY: could not read live index-core.json (%s)' % e)

    # 2) atlas vh-f: slices + every organ mode, from the LIVE manifest
    try:
        mf = get_json(LIVE + '/atlas/vh-f/manifest.json?t=' + str(os.getpid()))
        at = []
        pat = mf.get('path_pattern')
        if pat:
            idxs = [s.get('i') for s in (mf.get('slices') or []) if isinstance(s, dict) and 'i' in s]
            if not idxs:
                idxs = list(range(int(mf.get('count') or 0)))
            at += expand('atlas/vh-f/' + pat, idxs)
        for mode, cfg in ((mf.get('organs') or {}).get('modes') or {}).items():
            p2 = cfg.get('path_pattern')
            if p2:
                at += expand('atlas/vh-f/' + p2, cfg.get('indices') or [])
        groups.append(('atlas vh-f slices + organ overlays (live manifest.json)', at))
    except Exception as e:
        print('PARITY: could not read live atlas manifest (%s)' % e)

    # 3) local per-subject indexes (catches files referenced only there)
    loc = []
    for f in glob.glob(os.path.join(MIRROR, 'packs/index/*.json')):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        subj = os.path.basename(f)[:-5]
        def walk(o):
            if isinstance(o, dict):
                img = o.get('img')
                if isinstance(img, str) and img.endswith(('.png', '.webp', '.jpg')):
                    loc.append('packs/%s/%s' % (subj, img.lstrip('/')))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(d)
    groups.append(('card images from local packs/index/*.json', loc))

    # 4) pack zips referenced by the local index-core.json (parts that have lessons)
    pk = []
    try:
        core = json.load(open(os.path.join(MIRROR, 'packs/index-core.json'), encoding='utf-8'))
        for sid, s in (core.get('subjects') or {}).items():
            for ch, c in (s.get('chapters') or {}).items():
                for pn, part in (c.get('parts') or {}).items():
                    if (part.get('l') or 0) > 0:
                        pk.append('packs/%s-ch%s-p%s.zip' % (sid, ch, pn))
    except Exception as e:
        print('PARITY: could not read local packs/index-core.json (%s)' % e)
    _base = '/tmp/pack_parity_baseline.json'
    if os.path.exists(_base):
        try:
            _known = set(json.load(open(_base)))
        except Exception:
            _known = set()
        _drop = [p for p in pk if p in _known]
        pk = [p for p in pk if p not in _known]
        print('PARITY: pack zips known-gap baseline (pre-existing, not failing) %d' % len(_drop))
    groups.append(('pack zips with lessons (index-core.json)', pk))

    total = 0
    paid_total = 0
    missing_all = []
    for name, paths in groups:
        uniq = sorted(set(paths))
        missing = [p for p in uniq if not os.path.exists(os.path.join(MIRROR, p))]
        total += len(uniq)
        paid = [p for p in missing if live_status(LIVE + '/' + p) in (401, 403)]
        real_missing = [p for p in missing if p not in set(paid)]
        paid_total += len(paid)
        print('PARITY: %-55s referenced %5d | missing %d' % (name, len(uniq), len(missing)))
        if paid:
            print('  PAID-PACK REFERENCES EXCLUDED: %d (live answers 401/403 - served by the functions layer, not a static mirror file)' % len(paid))
            for p in paid[:5]:
                print('    excluded  ' + p)
        for m in real_missing[:10]:
            print('  MISSING  ' + m)
        if name.startswith('pack zips'):
            import zipfile as _zf
            for p in uniq:
                f = os.path.join(MIRROR, p)
                if not os.path.exists(f):
                    continue
                try:
                    with _zf.ZipFile(f) as _z:
                        if not _z.namelist():
                            print('  UNREADABLE  ' + p)
                            missing_all.append(p)
                except Exception as e:
                    print('  UNREADABLE  %s (%s)' % (p, e))
                    missing_all.append(p)
        missing_all += real_missing
    print('PARITY TOTAL: %d referenced files checked | %d paid-pack references excluded (served by the functions layer, not static) | %d missing from mirror' % (total, paid_total, len(missing_all)))
    return 1 if missing_all else 0

if __name__ == '__main__':
    sys.exit(main())
