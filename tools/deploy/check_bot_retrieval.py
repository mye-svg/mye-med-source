#!/usr/bin/env python3
"""Compare two bot-content corpora by what they retrieve, not by what they contain.

Written on 16 Dec 2026 after a split of data/bot-content.json passed every structural check -
1,447 units in both, identical keys, identical questions - and had destroyed the index:
a question asked in its own lesson found that lesson 3 per cent of the time against 58 per
cent in the monolith. Parity of content is not parity of behaviour, and this is the measure
that sees the difference.

The scoring is the bot's own, read out of bot/worker.js: norm(), toks(), the STOP list, the
idf log(1 + N/df), top-3 chunks. It runs over the JSON corpora rather than the bot's baked
DATA plus the site overlay, so the absolute numbers are not the bot's live accuracy - the
comparison between two corpora under the same code is what this is for.

usage:
  check_bot_retrieval.py            # reads the deploy tree at /tmp/msk22
  TREE=/path/to/tree check_bot_retrieval.py
It prints the two tables and the control; read the change line, not the absolute score.
"""
import json, glob, math, os, re, sys, time

STOP = set("the and for with that this from are was were what which when how does into its can has have not but you your out use used a an of in on to is it as at by or be".split())

def norm(t):
    t = t.lower()
    t = re.sub('[\u064B-\u065F\u0670\u0640]', '', t)
    t = re.sub('[إأآٱ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    return t

def toks(t):
    return [w for w in re.findall(r'[\w]+', norm(t), flags=re.UNICODE) if len(w) > 1 and w not in STOP]

class Index:
    def __init__(self, units):
        self.chunks = []
        self.post = {}
        for u in units:
            k = (u['sid'], u['unit'])
            for text in (u.get('chunks') or ['']):
                cid = len(self.chunks)
                self.chunks.append([k, text])
                for w in set(u.get('words') or []):
                    self.post.setdefault(w, []).append(cid)
        self.N = len(self.chunks) or 1
    def search(self, q, top=3):
        sc = {}
        for w in set(toks(q)):
            p = self.post.get(w)
            if not p: continue
            idf = math.log(1 + self.N / len(p))
            for c in p: sc[c] = sc.get(c, 0) + idf
        return sorted(sc.items(), key=lambda e: -e[1])[:top]

TREE = __import__('os').environ.get('TREE', '/tmp/msk22')
mono = json.load(open(TREE + '/data/bot-content.json', encoding='utf-8'))['units']
split = []
for f in sorted(glob.glob(TREE + '/data/bot-content/*.json')):
    split.extend(json.load(open(f, encoding='utf-8'))['units'])
mk = {(u['sid'], u['unit']): u for u in mono}
sk = {(u['sid'], u['unit']): u for u in split}
diff = [k for k in mk if json.dumps(mk[k], sort_keys=True) != json.dumps(sk[k], sort_keys=True)]
print('units: monolith %d, split %d, differing %d' % (len(mk), len(sk), len(diff)))

def questions_for(keys, units):
    out = []
    for k in keys:
        for row in units[k].get('qs') or []:
            if len(row) > 2 and row[2]:
                out.append((k, row[2]))
    return out

def evaluate(ix, qs):
    t1 = t3 = 0; ranks = []
    for key, q in qs:
        hits = ix.search(q, top=5)
        keys = [ix.chunks[c][0] for c, _ in hits]
        if keys and keys[0] == key: t1 += 1
        if key in keys[:3]: t3 += 1
        ranks.append(keys.index(key) + 1 if key in keys else 99)
    n = len(qs) or 1
    return t1/n, t3/n, sum(ranks)/n

im, isp = Index(mono), Index(split)
for label, qs in (('the 294 differing units', questions_for(diff, mk)), ('the whole corpus', questions_for(list(mk), mk))):
    a = evaluate(im, qs); b = evaluate(isp, qs)
    print('\n-- %s (%d questions)' % (label, len(qs)))
    print('   monolith  self-hit@1 %.3f  self-hit@3 %.3f  mean rank %.2f' % a)
    print('   split     self-hit@1 %.3f  self-hit@3 %.3f  mean rank %.2f' % b)
    print('   change    %+.3f / %+.3f / %+.2f' % (b[0]-a[0], b[1]-a[1], b[2]-a[2]))

if not diff:
    # Nothing differs, so there is no largest gap to test. Say so instead of crashing on an
    # empty max() - a clean split is a result, not an error.
    print('\nno differing units, so the largest-gap control does not apply')
    diff = []
    big = None
else:
    big = max(diff, key=lambda k: len(sk[k].get('words') or []) - len(mk[k].get('words') or []))
if big:
    print('\n-- control: a question unrelated to the largest-gap unit')
    print('   unit: %s / %s (split %d words, monolith %d words)' % (big[0], big[1][-40:], len(sk[big].get('words') or []), len(mk[big].get('words') or [])))
    for name, ix in (('monolith', im), ('split', isp)):
        hits = ix.search('tectonic plate subduction zone earthquake magnitude', top=3)
        print('   %-8s top-3: %s' % (name, [ix.chunks[c][0][1][-34:] for c, _ in hits]))
