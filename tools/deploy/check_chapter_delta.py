#!/usr/bin/env python3
"""Refuse to replace a live chapter with one that gives the student less.

Every gate in this project asks whether a file is correct. None asks whether it is worse than
the file it replaces, and on 16 Dec 2026 that gap let a licence rebuild reach the placement
step carrying 0 photographs where the live chapter had 74 full-page plates, with every gate
green. Correct and worse at the same time.

Three numbers per chapter, old against new:
  pages    from pdfinfo
  figures  distinct figure captions in the extracted text: "Figure N", "Photo N" and the old
           build's "Image for page N" plate labels. A drawn figure and a photograph both count,
           because both are something the student looks at; the counts are broken out so the
           kind of loss is visible rather than netted away.
  words    whitespace-split pdftotext output

It refuses when the new file has fewer figures, or fewer words beyond the declared tolerance
(default 3%). A loss that someone has explicitly accepted passes only with --declared and a
reason, and the reason is printed with the numbers so it travels with the decision.

Why raster counts are not the measure: on the pathology rebuild, counting raster image
placements read as "107 figures to 2" when the new chapter carried 18 drawn figures and 2
photographs. That number was wrong in the direction that matters - it named the wrong loss.
The figure count here is captions, and the raster count is printed beside it as context.

usage:
  check_chapter_delta.py --old <live.pdf> --new <incoming.pdf> [--tolerance 3] [--declared "why"]
  exit 0 pass or declared, 1 refused, 2 unmeasurable
"""
import argparse, re, subprocess, sys

CAPTION = re.compile(r'(?:Figure|Photo|Image for page)\s+(\d+)')


def pages(pdf):
    out = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('Pages:'):
            return int(line.split()[1])
    return None


def text_of(pdf):
    return subprocess.run(['pdftotext', '-q', pdf, '-'], capture_output=True, text=True).stdout


def measure(pdf):
    txt = text_of(pdf)
    figs = {}
    for kind, pat in (('Figure', r'Figure\s+(\d+)'),
                      ('Photo', r'Photo\s+(\d+)'),
                      ('Plate', r'Image for page\s+(\d+)')):
        figs[kind] = len(set(re.findall(pat, txt)))
    raster = 0
    out = subprocess.run(['pdfimages', '-list', pdf], capture_output=True, text=True).stdout
    if out.strip():
        raster = max(0, len(out.strip().splitlines()) - 2)
    return {'pages': pages(pdf), 'figs': figs, 'figures': sum(figs.values()),
            'words': len(txt.split()), 'raster': raster}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--old', required=True, help='the file the student gets today')
    ap.add_argument('--new', required=True, help='the file that would replace it')
    ap.add_argument('--tolerance', type=float, default=3.0, help='per cent of words that may go')
    ap.add_argument('--declared', default='', help='who accepted the loss and why')
    a = ap.parse_args(argv)

    try:
        o, n = measure(a.old), measure(a.new)
    except Exception as e:                                    # noqa: BLE001
        print('UNMEASURABLE: %s' % e)
        return 2
    if not o['pages'] or not n['pages']:
        print('UNMEASURABLE: no page count from one of the files')
        return 2

    def pct(old, new):
        return 0.0 if old == 0 else 100.0 * (new - old) / old

    print('%-8s %10s %10s %10s' % ('measure', 'live', 'incoming', 'change'))
    print('%-8s %10d %10d %+10d' % ('pages', o['pages'], n['pages'], n['pages'] - o['pages']))
    print('%-8s %10d %10d %+10d' % ('figures', o['figures'], n['figures'], n['figures'] - o['figures']))
    for k in ('Figure', 'Photo', 'Plate'):
        print('  %-6s %8d %10d %+10d' % (k, o['figs'][k], n['figs'][k], n['figs'][k] - o['figs'][k]))
    print('%-8s %10d %10d %+10.1f%%' % ('words', o['words'], n['words'], pct(o['words'], n['words'])))
    print('  raster %8d %10d %+10d  (context only: a drawn figure is not a raster image)'
          % (o['raster'], n['raster'], n['raster'] - o['raster']))

    reasons = []
    if n['figures'] < o['figures']:
        lost = {k: o['figs'][k] - n['figs'][k] for k in o['figs'] if n['figs'][k] < o['figs'][k]}
        reasons.append('loses %d figure(s) %s' % (o['figures'] - n['figures'], lost))
    if pct(o['words'], n['words']) < -a.tolerance:
        reasons.append('loses %.1f%% of its words, over the %.1f%% tolerance'
                       % (-pct(o['words'], n['words']), a.tolerance))
    if not reasons:
        print('PASS: the incoming chapter is not worse on figures or words')
        return 0
    if a.declared:
        print('DECLARED LOSS ACCEPTED (%s): %s' % (a.declared, '; '.join(reasons)))
        return 0
    print('REFUSED: %s' % '; '.join(reasons))
    print('If that loss is intended, pass --declared "<who accepted it and why>" and it will pass with the reason printed.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
