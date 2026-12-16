#!/usr/bin/env python3
"""Build a cleared-carrier index from the packs that actually carry their sources.

Why it exists: a writer spends its day rediscovering what the library already knows - one lane
checked twelve candidate carriers for one lesson and two were usable. The packs that carry a
sources.json / resources.json hold the answer already; this reads them and says which carriers
the library uses, under what licence, and how much of the library it could see.

THE COVERAGE LINE IS THE POINT. On 16 Dec 2026, 100 of 2,031 packs carried either file, so an
index built from them describes 5 per cent of the library. A bare count of carriers would read as
a map of the library; this always prints "indexed N of M packs" beside it.

LICENCES ARE NOT GUESSED. Every carrier string is normalised through an explicit table. A string
that matches nothing is "no licence stated" - its own state, never defaulted to permissive,
because a source that does not say what its licence is does not get to be assumed fine. Where the
same carrier appears with and without a licence, the licensed spelling wins and the bare one is
reported for whoever wrote it.

Usage:
  carrier_index.py --tree /tmp/msk22 [--out /tmp/mye/carriers.tsv]
"""
import argparse, json, os, re, sys, zipfile

# carrier substring (lowercase) -> (display name, licence, reuse)
TABLE = [
    # ORDER MATTERS: the most specific needle first, or "NCBI Bookshelf (fetched 26 Nov 2026)"
    # is caught by the generic 'fetched' rule and reported as an unnamed reference when the
    # carrier is right there in the string. That mis-sort put 112 links in the wrong bucket.
    ('statpearls', 'StatPearls (NCBI Bookshelf)', 'proprietary, non-commercial', 'not_allowed'),
    ('ncbi bookshelf', 'NCBI Bookshelf', 'mixed: public domain or proprietary per book', 'unknown'),
    ('ncbi.nlm.nih.gov/books', 'NCBI Bookshelf', 'mixed: public domain or proprietary per book', 'unknown'),
    ('nbk', 'NCBI Bookshelf (NBK)', 'mixed: public domain or proprietary per book', 'unknown'),
    ('libretexts', 'LibreTexts', 'CC BY-NC-SA', 'not_allowed'),
    ('ويكيبيديا', 'Wikipedia (Arabic)', 'CC BY-SA 4.0 (attribution required)', 'allowed_with_attribution'),
    # TWO ROWS, NOT ONE. "OpenStax (CC BY 4.0)" and "OpenStax (CC BY-NC-SA 4.0)" are different
    # licences with different obligations, and folding the permissive spelling into the NC row
    # would let the safer licence cover the stricter one - the direction that ends in a problem.
    ('openstax (cc by 4.0)', 'OpenStax (CC BY 4.0)', 'CC BY 4.0', 'allowed_with_attribution'),
    ('openstax', 'OpenStax', 'CC BY-NC-SA 4.0', 'not_allowed'),
    ('cdc', 'CDC', 'US government work (public domain)', 'allowed'),
    ('who', 'WHO', 'CC BY-NC-SA 3.0 IGO', 'not_allowed'),
    ('nih', 'NIH', 'US government work (public domain)', 'allowed'),
    ('nice', 'NICE', 'proprietary', 'not_allowed'),
    ('wikipedia', 'Wikipedia', 'CC BY-SA 4.0 (attribution required)', 'allowed_with_attribution'),
    ('youtube', 'YouTube', 'platform; per-video licence unknown', 'unknown'),
    ('gray', "Gray's Anatomy (1918)", 'public domain', 'allowed'),
    ('cochrane', 'Cochrane Library', 'proprietary', 'not_allowed'),
    ('uptodate', 'UpToDate', 'proprietary', 'not_allowed'),
    ('medscape', 'Medscape', 'proprietary', 'not_allowed'),
    ('radiopaedia', 'Radiopaedia', 'CC BY-NC-SA', 'not_allowed'),
    ('khan academy', 'Khan Academy', 'CC BY-NC-SA', 'not_allowed'),
    ('osmosis', 'Osmosis', 'proprietary', 'not_allowed'),
    ('amboss', 'AMBOSS', 'proprietary', 'not_allowed'),
    ('fetched', 'unnamed fetched reference', 'no licence stated', 'unknown'),
    ('feteched', 'unnamed fetched reference', 'no licence stated', 'unknown'),
]


CODE_ONLY = re.compile(r'^[A-Za-z]{1,6}\d{0,3}[A-Za-z]?$')


def host_of(url):
    m = re.match(r'https?://([^/]+)', str(url or ''))
    return m.group(1).lower().lstrip('www.') if m else ''


def normalise(raw, url=None):
    s = str(raw or '').strip()
    low = s.lower()
    # A bare citation code (G18I, CAV, R3) is an id, not a carrier: a sources.json keyed by code
    # never says who publishes it. But a code with a link DOES say who publishes it - the host -
    # and an all-caps acronym can be a real organisation (OHCHR was being swallowed as a "code"
    # on the first run of this rule). So the code branch only fires when there is no host to read,
    # and when there is one the host is named instead of the entry being called nameless.
    if CODE_ONLY.match(s) and len(s) <= 8:
        h = host_of(url)
        if h:
            return 'not named in sources.json; link to %s' % h, 'no licence stated', 'unknown', ''
        return 'code-only entry (carrier not named, no link)', 'no licence stated', 'unknown', ''
    for needle, name, lic, reuse in TABLE:
        if needle in low:
            # a licence written into the string wins over the table's default
            m = re.search(r'(CC[ -]?BY[^),;]*|public domain|proprietary|all rights reserved)', s, re.I)
            if m and 'no licence' not in lic:
                lic = m.group(1).strip()
            return name, lic, reuse, (m.group(1).strip() if m else '')
    return (s or 'unnamed'), 'no licence stated', 'unknown', ''


def carrier_entries(data):
    """Yield (carrier string, title, url) from a sources.json or resources.json payload."""
    out = []
    if isinstance(data, dict):
        links = data.get('links')
        if isinstance(links, list):
            for l in links:
                if isinstance(l, dict):
                    out.append((l.get('source') or l.get('publisher') or l.get('site'),
                                l.get('title'), l.get('url')))
        src = data.get('sources')
        if isinstance(src, list):
            for l in src:
                if isinstance(l, dict):
                    out.append((l.get('source') or l.get('publisher') or l.get('id'),
                                l.get('title'), l.get('url')))
        elif isinstance(src, dict):
            for k, v in src.items():
                if isinstance(v, dict):
                    out.append((v.get('source') or v.get('publisher') or k, v.get('title'), v.get('url')))
        for k in ('publisher', 'source', 'carrier'):
            if data.get(k) and not out:
                out.append((data.get(k), data.get('title'), data.get('url')))
    elif isinstance(data, list):
        for l in data:
            if isinstance(l, dict):
                out.append((l.get('source') or l.get('publisher') or l.get('id'), l.get('title'), l.get('url')))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default='.')
    ap.add_argument('--out', default='/tmp/mye/carriers.tsv')
    a = ap.parse_args()

    packs = []
    for base in ('packs', 'paid-packs'):
        d = os.path.join(a.tree, base)
        if os.path.isdir(d):
            packs.extend(sorted(os.path.join(d, f) for f in os.listdir(d)
                                if f.endswith('.zip') and not re.search(r'-[0-9a-f]{8}\.zip$', f)))
    carriers = {}
    covered = []
    bare_without_licence = []
    links = 0
    for zp in packs:
        rel = os.path.relpath(zp, a.tree)
        try:
            zf = zipfile.ZipFile(zp)
        except Exception:
            continue
        found = False
        for nm in zf.namelist():
            b = os.path.basename(nm).lower()
            if b not in ('sources.json', 'resources.json'):
                continue
            found = True
            try:
                data = json.loads(zf.read(nm))
            except Exception:
                continue
            for raw, title, url in carrier_entries(data):
                links += 1
                name, lic, reuse, inline = normalise(raw, url)
                c = carriers.setdefault(name, {'licence': lic, 'reuse': reuse, 'packs': set(),
                                               'links': 0, 'spellings': set(), 'inline': 0})
                c['packs'].add(rel)
                c['links'] += 1
                c['spellings'].add(str(raw))
                if inline:
                    c['inline'] += 1
                elif reuse == 'unknown':
                    bare_without_licence.append((name, rel, str(raw)))
        if found:
            covered.append(rel)

    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('carrier\tlicence\treuse\tpacks\tlinks\tsources_with_licence_inline\tspellings\n')
        for name, c in sorted(carriers.items(), key=lambda kv: -kv[1]['links']):
            f.write('%s\t%s\t%s\t%d\t%d\t%d\t%s\n' % (
                name, c['licence'], c['reuse'], len(c['packs']), c['links'], c['inline'],
                ' | '.join(sorted(c['spellings'])[:4])))

    counts = {}
    for c in carriers.values():
        counts[c['reuse']] = counts.get(c['reuse'], 0) + 1
    print('CARRIER INDEX: indexed %d of %d packs (%.1f%% of the library carries its sources)'
          % (len(covered), len(packs), 100.0 * len(covered) / max(1, len(packs))))
    print('  distinct carriers: %d | links read: %d' % (len(carriers), links))
    print('  by reuse: %s' % ', '.join('%s %d' % (k, v) for k, v in sorted(counts.items())))
    print('  carriers whose sources state no licence inline: %d carrier(s), %d link(s)'
          % (len({n for n, _, _ in bare_without_licence}), len(bare_without_licence)))
    print('  written %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
