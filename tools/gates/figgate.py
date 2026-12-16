#!/usr/bin/env python3
"""Figure geometry gate.

Checks, for every drawn figure in a chapter, with the real font metrics of the
font Chromium renders:
  1. every label fits inside its box's inner width (w minus 2*padding);
  2. no two boxes overlap, and no box leaves the canvas;
  3. every grid row has the same number of cells as its column count, every
     cell's x and width match its column, and a header row has exactly one
     header cell per column;
  4. on grids that are not declared through the grid API, a row that uses a
     subset of the columns of the grid below it (a missing cell), a row whose
     cells do not line up with the columns, and a bare label printed on a row
     band outside any box are all caught by inference.
Anything found is a failure, never a warning.
"""
import math
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os as _os
# the same flag build.py uses: a chapter listed in floor108.txt is measured at the printable floor
_f = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'floor108.txt')
_fl = {l.strip() for l in open(_f, encoding='utf-8') if l.strip() and not l.startswith('#')} if _os.path.exists(_f) else set()
import sys as _sys
if len(_sys.argv) > 1 and _sys.argv[1] in _fl:
    _os.environ['MYE_FLOOR_PT'] = '10.0'
else:
    _os.environ.pop('MYE_FLOOR_PT', None)
import svg


def load_figs(d):
    spec = importlib.util.spec_from_file_location('figs_' + os.path.basename(d.rstrip('/')), d + '/figs.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.FIGS


def _rows(boxes):
    out = {}
    for b in boxes:
        out.setdefault((round(b['y'], 2), round(b['h'], 2)), []).append(b)
    for k in out:
        out[k].sort(key=lambda b: b['x'])
    return [(k[0], k[1], v) for k, v in sorted(out.items())]


def _sig(row):
    return (len(row), tuple((round(b['x'], 2), round(b['w'], 2)) for b in row))


class _Cap(svg.F):
    made = []

    def __init__(s, *a, **k):
        super().__init__(*a, **k)
        _Cap.made.append(s)


def check_figure(fid, fn):
    bad = []
    real = svg.F
    svg.F = _Cap
    _Cap.made = []
    try:
        out = fn()
    finally:
        svg.F = real
    made = _Cap.made
    if not made:
        return [('figure drew nothing', fid, 'no canvas was created')]
    f = made[-1]
    boxes, texts, grids = f.rec['boxes'], f.rec['texts'], f.rec['grids']
    shapes = f.rec.get('shapes', [])
    PT_FLOOR = 10.0
    COLUMN_PT = 494.2   # measured: a 700-unit canvas prints its frame 494.2 pt wide

    def _pt_box(sz):
        # a box record stores the NOMINAL size, drawn at size*FS
        return sz * (COLUMN_PT * svg.FS) / f.w

    def _pt_text(sz):
        # a text record stores the size ALREADY multiplied by FS (svg.text: size = fs*FS)
        return sz * COLUMN_PT / f.w
    # 1 label width
    for b in boxes:
        for l in b['lines']:
            if l['w'] > b['inner'] + 0.5:
                bad.append(('label wider than the box', fid,
                            f"{l['t']!r} is {l['w']:.1f} wide in an inner width of {b['inner']:.1f} "
                            f"(box {b['x']:.0f},{b['y']:.0f} {b['w']:.0f}x{b['h']:.0f}, size {b['size']:.1f})"))
        if b.get('grew') or b.get('widened'):
            # Two faults read identically before this: a label AUTHORED below the floor (one number
            # fixes every cell on the figure) and a label that does not FIT its box at the floor size
            # (geometry or wording). The message says which, with the numbers needed to act.
            nom = float(b.get('nominal', b['size']))
            floor_units = PT_FLOOR * f.w / (COLUMN_PT * svg.FS)
            inner = b['inner']
            widest = max(l['w'] for l in b['lines']) if b['lines'] else 0.0
            if nom < floor_units - 1e-9:
                bad.append(('box label authored below the floor: raise its size, not its box', fid,
                            "authored %.1f units (%.2f pt printed) on a %d-unit canvas; the floor is "
                            "%.1f units (10.0 pt). Box %.0fx%.0f, inner %.1f, widest line %.1f. Text: %s"
                            % (nom, _pt_box(nom), f.w, floor_units, b['w'], b['h'], inner, widest,
                               ' / '.join(l['t'] for l in b['lines'])[:60])))
            else:
                bad.append(('box label does not fit its box at the floor size: geometry or wording', fid,
                            "authored %.1f units is at or above the floor (%.1f units); box %.0fx%.0f, "
                            "inner %.1f, widest line %.1f, over by %.1f. Text: %s"
                            % (nom, floor_units, b['w'], b['h'], inner, widest,
                               max(0.0, widest - inner), ' / '.join(l['t'] for l in b['lines'])[:60])))
        if not b['fits']:
            bad.append(('label does not fit even at the floor size', fid,
                        f"box at {b['x']:.0f},{b['y']:.0f}: " + ' / '.join(l['t'] for l in b['lines'])))
    # 1b printed size. TWO populations with different recorded units, and conflating them is how
    # this check was blind between 7.57 and 10 pt printed:
    #   a box record stores the NOMINAL size, drawn at size*FS on a canvas w units wide that prints
    #   COLUMN_PT wide, so printed = size*FS*COLUMN_PT/w = size*652/w;
    #   a text record stores the size ALREADY multiplied by FS (svg.text does size = fs*FS), so
    #   printed = size*COLUMN_PT/w = size*494.2/w.
    # COLUMN_PT is 494.2, measured on a printed PDF: a 700-unit canvas prints its frame 494.2 pt
    # wide. Using 652 on a text record multiplied by FS twice and passed a label that prints at
    # 8.84 pt (recorded 12.54) as 11.68 pt.
    for b in boxes:
        pt = _pt_box(b['size'])
        if pt < PT_FLOOR - 1e-9:
            nom = float(b.get('nominal', b['size']))
            bad.append(('label prints below the 10 pt floor', fid,
                        "%.2f pt printed from a nominal %.1f units on a %d-unit canvas, at %.0f,%.0f: %s"
                        % (pt, nom, f.w, b['x'], b['y'],
                           ' / '.join(l['t'] for l in b['lines'])[:80])))
    for t in texts:
        pt = _pt_text(t['size'])
        if pt < PT_FLOOR - 1e-9:
            bad.append(('hand-drawn label prints below the 10 pt floor', fid,
                        "%.2f pt printed from a drawn %.2f units (authored %.2f) on a %d-unit canvas, "
                        "at %.0f,%.0f: %r - raise the authored size to %.1f or above"
                        % (pt, t['size'], t['size'] / svg.FS, f.w, t['x'], t['y'], t['t'][:60],
                           PT_FLOOR * f.w / (COLUMN_PT * svg.FS))))
    # 2 overlaps and canvas bounds
    for i in range(len(boxes)):
        a = boxes[i]
        if a['x'] < -0.5 or a['y'] < -0.5 or a['x'] + a['w'] > f.w + 0.5 or a['y'] + a['h'] > f.h + 0.5:
            bad.append(('box leaves the canvas', fid,
                        f"box at {a['x']:.0f},{a['y']:.0f} {a['w']:.0f}x{a['h']:.0f} in a {f.w}x{f.h} canvas"))
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            ox = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
            oy = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
            if ox > 1 and oy > 1:
                bad.append(('two boxes overlap', fid,
                            f"({a['x']:.0f},{a['y']:.0f} {a['w']:.0f}x{a['h']:.0f}) and "
                            f"({b['x']:.0f},{b['y']:.0f} {b['w']:.0f}x{b['h']:.0f}) share {ox:.0f}x{oy:.0f}"))
    # 3 declared grids
    for gi, g in enumerate(grids):
        cells = [b for b in boxes if b.get('grid') == gi]
        per = {}
        for b in cells:
            per.setdefault(b['cell'][0], []).append(b)
        want = set(range((g['nrow'] + (1 if g['header'] else 0))))
        if set(per) != want:
            bad.append(('grid row missing', fid, f'grid at {g["x"]:.0f},{g["y"]:.0f}: rows {sorted(per)} expected {sorted(want)}'))
        for ri, row in per.items():
            if len(row) != g['ncol']:
                bad.append(('grid row cell count', fid, f'row {ri+1} has {len(row)} cells for {g["ncol"]} columns'))
            for ci, b in enumerate(sorted(row, key=lambda z: z['x'])):
                if abs(b['x'] - g['xs'][ci]) > 0.5 or abs(b['w'] - g['cols'][ci]) > 0.5:
                    bad.append(('grid cell off its column', fid,
                                f'row {ri+1} cell {ci+1} at x={b["x"]:.0f} w={b["w"]:.0f}, column at x={g["xs"][ci]:.0f} w={g["cols"][ci]:.0f}'))
        if g['header'] and len(per.get(0, [])) != g['ncol']:
            bad.append(('header row has one cell per column', fid, f'{len(per.get(0,[]))} header cells for {g["ncol"]} columns'))
    # 4 inference on grids drawn ad hoc
    rows = _rows(boxes)
    multi = [(y, h, r) for y, h, r in rows if len(r) >= 2]
    sigs = {}
    for y, h, r in multi:
        sigs.setdefault(_sig(r), []).append((y, h))
    if sigs:
        dom = max(sigs.items(), key=lambda kv: (len(kv[1]), kv[0][0]))[0]
        dn, dcols = dom
        if len(sigs[dom]) >= 2:
            dom_y = sorted(y for y, h in sigs[dom])
            for y, h, r in multi:
                if min((abs(y - dy) for dy in dom_y), default=999) > 60:
                    continue      # a separate block of boxes, not a broken row of this grid
                cells = [(round(b['x'], 2), round(b['w'], 2)) for b in r]
                subset = all(c in dcols for c in cells)
                if len(r) < dn and subset:
                    missing = [c for c in dcols if c not in cells]
                    bad.append(('grid row has fewer cells than its columns', fid,
                                f'row at y={y:.0f} has {len(r)} cells where the grid has {dn} columns; '
                                f'no cell at x={",".join(f"{c[0]:.0f}" for c in missing)}'))
                elif len(r) == dn and _sig(r) != dom:
                    bad.append(('row cells do not match the column grid', fid,
                                f'row at y={y:.0f} has {len(r)} cells but different x/width from the columns'))
    # two labels printed on top of each other
    def _ink(t):
        if t['anchor'] == 'middle':
            x0, x1 = t['x'] - t['w'] / 2, t['x'] + t['w'] / 2
        elif t['anchor'] == 'end':
            x0, x1 = t['x'] - t['w'], t['x']
        else:
            x0, x1 = t['x'], t['x'] + t['w']
        return x0, x1, t['y'] - t['size'] * 0.75, t['y'] + t['size'] * 0.25
    for i in range(len(texts)):
        if texts[i].get('rot'):
            continue
        a = _ink(texts[i])
        for j in range(i + 1, len(texts)):
            if texts[j].get('rot'):
                continue
            b = _ink(texts[j])
            ox = min(a[1], b[1]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[2], b[2])
            if ox > 1 and oy > 1:
                bad.append(('two labels printed on top of each other', fid,
                            f'{texts[i]["t"][:40]!r} and {texts[j]["t"][:40]!r} share {ox:.0f}x{oy:.0f}'))
    # a label straddling the edge of a drawn bar or band
    for t in texts:
        if t.get('rot'):
            continue
        x0, x1, y0, y1 = _ink(t)
        for sh in shapes:
            if sh.get('kind') == 'circle':
                continue
            inside = (x0 >= sh['x'] - 2 and x1 <= sh['x'] + sh['w'] + 2
                      and y0 >= sh['y'] - 2 and y1 <= sh['y'] + sh['h'] + 2)
            if inside:
                continue
            ox = min(x1, sh['x'] + sh['w']) - max(x0, sh['x'])
            oy = min(y1, sh['y'] + sh['h']) - max(y0, sh['y'])
            if ox > 1 and oy > 1:
                bad.append(('label straddles the edge of a drawn shape', fid,
                            f'{t["t"][:40]!r} at y={t["y"]:.0f} crosses the shape at {sh["x"]:.0f},{sh["y"]:.0f} '
                            f'{sh["w"]:.0f}x{sh["h"]:.0f}'))
                break


    # a label straddling the stroke of a drawn circle
    for t in texts:
        if t.get('rot'):
            continue
        x0, x1, y0, y1 = _ink(t)
        for sh in shapes:
            if sh.get('kind') != 'circle':
                continue
            cx, cy, r = sh['cx'], sh['cy'], sh['r']
            ds = [math.hypot(px - cx, py - cy) for px in (x0, x1) for py in (y0, y1)]
            if min(ds) <= r <= max(ds):
                bad.append(('label straddles the stroke of a drawn circle', fid,
                            f'{t["t"][:40]!r} at y={t["y"]:.0f} crosses the circle r={r:.0f} '
                            f'at {cx:.0f},{cy:.0f}'))
                break

    # text past the figure edge
    for t in texts:
        if t.get('rot'):
            continue
        if t['anchor'] == 'middle':
            x0, x1 = t['x'] - t['w'] / 2, t['x'] + t['w'] / 2
        elif t['anchor'] == 'end':
            x0, x1 = t['x'] - t['w'], t['x']
        else:
            x0, x1 = t['x'], t['x'] + t['w']
        y0, y1 = t['y'] - t['size'] * 0.75, t['y'] + t['size'] * 0.25
        if x0 < -0.5 or x1 > f.w + 0.5:
            bad.append(('text runs past the figure edge', fid,
                        f'{t["t"][:50]!r} spans {x0:.0f} to {x1:.0f} of a {f.w} wide canvas'))
        if y1 > f.h + 0.5 or y0 < -0.5:
            bad.append(('text runs off the bottom or top of the figure', fid,
                        f'{t["t"][:50]!r} sits {y0:.0f} to {y1:.0f} in a {f.h} tall canvas'))

    # a label printed over a box: notes and callouts must clear the plates above them
    for t in texts:
        if not t['t'].strip():
            continue
        x0 = t['x'] - (t['w'] / 2 if t['anchor'] == 'middle' else 0) - (t['w'] if t['anchor'] == 'end' else 0)
        x1 = x0 + t['w']
        ty0, ty1 = t['y'] - t['size'] * 0.8, t['y'] + t['size'] * 0.25
        for b in boxes:
            ox = min(x1, b['x'] + b['w']) - max(x0, b['x'])
            oy = min(ty1, b['y'] + b['h']) - max(ty0, b['y'])
            if ox > 1 and oy > 1:
                bad.append(('label printed over a box', fid,
                            f'{t["t"][:60]!r} at x={t["x"]:.0f} y={t["y"]:.0f} runs into the box at '
                            f'{b["x"]:.0f},{b["y"]:.0f} {b["w"]:.0f}x{b["h"]:.0f}'))
                break

    # a label printed on a row band but in no box: the boxed header cell that never got drawn
    gx0 = min((b['x'] for b in boxes), default=0) - 1
    gx1 = max((b['x'] + b['w'] for b in boxes), default=0) + 1
    for t in texts:
        if not t['t'].strip():
            continue
        x0 = t['x'] - (t['w'] / 2 if t['anchor'] == 'middle' else 0) - (t['w'] if t['anchor'] == 'end' else 0)
        x1 = x0 + t['w']
        for y, h, r in multi:
            if not (y - 2 <= t['y'] <= y + h + 2):
                continue
            if any(min(x1, b['x'] + b['w']) - max(x0, b['x']) > 1 for b in r):
                continue      # it lies across the row's boxes, so it is a note, not a missing cell
            if x0 >= gx0 and x1 <= gx1:
                bad.append(('label printed on a row band outside any box', fid,
                            f'{t["t"]!r} at x={t["x"]:.0f} y={t["y"]:.0f} sits on the row at y={y:.0f} '
                            f'and overlaps none of its {len(r)} cells'))
                break
    return bad


def used_ids(d):
    """The figure ids the chapter's own sections place with @fig."""
    import glob as _g
    import re as _re
    ids = set()
    for f in _g.glob(d + '/sections/*.txt'):
        ids |= set(_re.findall(r'@fig\s+(\w+)', open(f).read()))
    return ids


def check_chapter(d):
    """Returns (n_figures, violations). Each violation is (rule, figure id, detail).

    Only figures the chapter actually places are checked: a drawing left in figs.py
    that no section references is never printed, so it cannot be wrong on a page.
    """
    figs = load_figs(d)
    want = used_ids(d)
    ids = sorted(i for i in figs if i in want) if want else sorted(figs)
    bad = []
    for fid in ids:
        bad += check_figure(fid, figs[fid])
    return len(ids), bad


def selftest():
    """Prove the gate catches the faults it exists for, on synthetic records."""
    ok = True

    def fig(boxes, texts=(), grids=(), w=700, h=430, shapes=()):
        f = svg.F(h, w)
        f.rec['boxes'] = boxes
        f.rec['texts'] = list(texts)
        f.rec['grids'] = list(grids)
        f.rec['shapes'] = list(shapes)
        return f

    def box(x, y, w, h, t, size=14.5, bold=False):
        wd = svg.tw(t, size, bold)
        return {'x': x, 'y': y, 'w': w, 'h': h, 'size': size, 'inner': w - 2 * svg.PAD,
                'fits': wd <= w - 2 * svg.PAD,
                'lines': [{'t': t, 'w': wd, 'bold': bold}]}

    real = svg.F

    svg.F = lambda *a, **k: fig([box(400, 118, 260, 56, 'THE STRESSED SYNCYTIOTROPHOBLAST', 14.5)])
    a = check_figure('self_a', svg.F)
    svg.F = real
    hit = any(r[0].startswith('label wider') for r in a)
    print(('PASS' if hit else 'FAIL') + ' selftest A label wider than its box is caught')
    ok = ok and hit

    boxes = [box(20, 20, 190, 40, 'THE COMPLETE MOLE', 13.2, True),
             box(220, 20, 230, 40, 'THE PARTIAL MOLE', 13.2, True)]
    for i, (a1, b1, c1) in enumerate([('THE GENETICS', 'the diploid', 'the triploid'),
                                      ('THE FETUS', 'absent', 'present')]):
        yy = 70 + i * 52
        boxes += [box(20, yy, 190, 44, a1), box(220, yy, 230, 44, b1), box(460, yy, 220, 44, c1)]
    bare = {'x': 460.0, 'y': 60.0, 't': 'AND THE FEATURE', 'size': 14.5, 'bold': True,
            'anchor': 'start', 'w': svg.tw('AND THE FEATURE', 14.5, True)}
    svg.F = lambda *a, **k: fig(boxes, [bare])
    b = check_figure('self_b', svg.F)
    svg.F = real
    rules = set(r[0] for r in b)
    hit_b = ('grid row has fewer cells than its columns' in rules
             and 'label printed on a row band outside any box' in rules)
    print(('PASS' if hit_b else 'FAIL') + ' selftest B missing header cell is caught : ' + ', '.join(sorted(rules)))
    ok = ok and hit_b

    over = {'x': 20.0, 'y': 40.0, 't': 'a note printed across the row above it', 'size': 13.2,
            'bold': False, 'anchor': 'start', 'w': svg.tw('a note printed across the row above it', 13.2)}
    svg.F = lambda *a, **k: fig([box(20, 20, 660, 56, 'THE FEATURE'), box(20, 90, 660, 56, 'THE GENETICS')], [over])
    d = check_figure('self_d', svg.F)
    svg.F = real
    hit = any(r[0] == 'label printed over a box' for r in d)
    print(('PASS' if hit else 'FAIL') + ' selftest D a note printed over a row is caught')
    ok = ok and hit

    svg.F = lambda *a, **k: fig([box(20, 20, 200, 56, 'THE FIRST STAGE'), box(150, 20, 200, 56, 'THE SECOND STAGE')])
    c = check_figure('self_c', svg.F)
    svg.F = real
    hit = any(r[0] == 'two boxes overlap' for r in c)
    print(('PASS' if hit else 'FAIL') + ' selftest C overlapping boxes is caught')
    ok = ok and hit
    off = {'x': 20.0, 'y': 428.0, 't': 'a note that runs off the bottom of the canvas', 'size': 13.2,
           'bold': False, 'anchor': 'start', 'w': svg.tw('a note that runs off the bottom of the canvas', 13.2)}
    svg.F = lambda *a, **k: fig([box(20, 20, 660, 56, 'THE FEATURE')], [off], h=430)
    e = check_figure('self_e', svg.F)
    svg.F = real
    hit = any(r[0] == 'text runs off the bottom or top of the figure' for r in e)
    print(('PASS' if hit else 'FAIL') + ' selftest E a note printed off the bottom of the canvas is caught')
    ok = ok and hit

    ring = {'kind': 'circle', 'cx': 200.0, 'cy': 150.0, 'r': 110.0}
    onarc = {'x': 200.0, 'y': 66.0, 't': 'PERIPHERAL ZONE', 'size': 13.2, 'bold': True,
             'anchor': 'middle', 'w': svg.tw('PERIPHERAL ZONE', 13.2, True)}
    svg.F = lambda *a, **k: fig([], [onarc], shapes=[ring])
    f_ = check_figure('self_f', svg.F)
    svg.F = real
    hit = any(r[0] == 'label straddles the stroke of a drawn circle' for r in f_)
    print(('PASS' if hit else 'FAIL') + ' selftest F a label printed across a circle outline is caught')
    ok = ok and hit
    print('SELFTEST ' + ('PASS' if ok else 'FAIL'))
    return ok


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        sys.exit(0 if selftest() else 1)
    d = sys.argv[1]
    n, bad = check_chapter(d)
    for r in bad:
        print('FIGFAIL ' + ' | '.join(r))
    print(f'{n} figures checked, {len(bad)} violations')
    sys.exit(0 if not bad else 1)
