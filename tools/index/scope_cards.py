#!/usr/bin/env python3
"""Refuse a scoped publish whose changed set is not confined to card files.

A scoped publish skips the catalogue guard on the grounds that the deploy does not
write the catalogue. That grounds is only sound if the changed set really is cards,
so the set is named in a file and every path in it is checked here before the guard
is skipped. Empty set, or one path outside practical/, and the publish refuses.
"""
import sys
ALLOWED_PREFIXES = ('practical/data.json', 'practical/d/')
ALLOWED_EXT = ('.json', '.png', '.jpg', '.jpeg', '.webp')
def main():
    path = sys.argv[sys.argv.index('--list') + 1]
    try:
        paths = [l.strip() for l in open(path, encoding='utf-8') if l.strip()]
    except OSError as e:
        print('scope_cards: cannot read changed set %s (%s)' % (path, e)); return 2
    if not paths:
        print('scope_cards: changed set is empty - a publish that changes nothing is not scoped, it is a mistake'); return 2
    bad = [p for p in paths if not p.startswith(ALLOWED_PREFIXES) or not p.lower().endswith(ALLOWED_EXT)]
    if bad:
        print('scope_cards: %d path(s) outside the card surface, first: %s' % (len(bad), bad[0]))
        return 1
    print('scope_cards: changed set is %d file(s), all under practical/ (data.json + d/*.json + images)' % len(paths))
    return 0
sys.exit(main())
