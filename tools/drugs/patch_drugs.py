#!/usr/bin/env python3
"""Patch the live drugs.json from the source CSV, without redefining anything.

The refresh lane may change only what the source data carries faithfully. On a row
that already exists that means price, oldprice, the scientific name (active), and the
class (description). The form and barcode_valid fields keep exactly the values the
live file has, because the generator that derived them is gone and a guess is not a
refresh (see CONTRACT.md: the best guess reproduces the form on 83% of rows and
barcode_valid on 67%).

A row that is new to the source gets a form from the keyword table below, empty where
the name is plural or the form is uncertain, and barcode_valid "0" - visibly not
derived. There is no per-row marker field in the schema, so the record of that is the
patch report, not the file.

  patch_drugs.py --live live.json --csv eg_drugs.csv --out patched.json [--report r.json]
"""
import argparse, collections, csv, json, sys

TOP = ['v', 'src', 'n', 'sci', 'mfr', 'cls', 'frm', 'r']

# singular forms only; a plural in the name means the source does not say, so the form
# stays empty rather than becoming a guess (that is the behaviour measured in CONTRACT.md)
FORMS = [
    ('syrup', 'syrup'), ('susp', 'syrup'), ('tab', 'tab'), ('vial', 'vial'),
    ('spray', 'spray'), ('cream', 'cream'), ('drop', 'drops'), ('amp', 'amp'),
    ('supp', 'supp'), ('cap', 'cap'), ('sachet', 'sachet'), ('gel', 'gel'),
    ('lotion', 'lotion'), ('shampoo', 'shampoo'), ('eye', 'eye'), ('oint', 'oint'),
    ('lozenge', 'lozenges'), ('infusion', 'infusion'), ('nasal', 'nasal'),
    ('solution', 'solution'), ('inj', 'inj'), ('pen', 'pen'), ('powder', 'powder'),
    ('inhaler', 'inhaler'), ('cartridge', 'cartridge'), ('ear', 'ear'),
    ('patch', 'patch'), ('enema', 'enema'), ('effervescent', 'effervescent'),
]
PLURAL = ('sachets', 'capsules', 'tabs', 'tablets', 'vials', 'ampoules', 'drops 30',
          'suppositories', 'creams', 'sprays', 'pens')


def num(v):
    v = (v or '').strip()
    if v == '':
        return None
    try:
        return float(v)
    except ValueError:
        return None


def form_of(name):
    low = (name or '').lower()
    for p in PLURAL:
        if p in low:
            return ''
    for kw, form in FORMS:
        if kw in low:
            return form
    return ''


class Dict:
    def __init__(self, values):
        self.values = list(values)
        self.pos = {v: i for i, v in enumerate(self.values)}

    def put(self, v):
        if v not in self.pos:
            self.pos[v] = len(self.values)
            self.values.append(v)
        return self.pos[v]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--live', required=True)
    ap.add_argument('--csv', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--report')
    a = ap.parse_args()

    live = json.load(open(a.live, encoding='utf-8'))
    if list(live) != TOP:
        print('REFUSED: live file does not match the contract key order %r' % (list(live),))
        return 2
    sci, mfr, cls, frm = (Dict(live[k]) for k in ('sci', 'mfr', 'cls', 'frm'))
    rows = [list(r) for r in live['r']]

    index = collections.defaultdict(list)
    for i, r in enumerate(rows):
        index[(r[0], r[1], mfr.values[r[3]], r[8])].append(i)
    used = set()

    price_changes = []
    class_changes = 0
    sci_changes = 0
    added = []
    skipped_no_price = []
    for c in csv.DictReader(open(a.csv, encoding='utf-8-sig', newline='')):
        name = (c.get('name') or '').strip()
        if not name:
            continue
        arabic = (c.get('arabic') or '').strip()
        company = (c.get('company') or '').strip()
        barcode = (c.get('barcode') or '').strip()
        price = num(c.get('price'))
        oldprice = num(c.get('oldprice'))
        active = (c.get('active') or '').strip()
        desc = (c.get('description') or '').strip()
        key = (name, arabic, company, barcode)
        slot = None
        for i in index.get(key, ()):
            if i not in used:
                slot = i
                break
        if slot is None:
            # a row with no price is not usable in a drug guide, and the live file has no
            # null prices: skip it and count it rather than inventing a number
            if price is None:
                skipped_no_price.append(name)
                continue
            # new to the source: form from the table, barcode_valid visibly not derived
            rows.append([name, arabic, sci.put(active), mfr.put(company), cls.put(desc),
                         frm.put(form_of(name)), price, oldprice, barcode, '0'])
            added.append(name)
            continue
        used.add(slot)
        r = rows[slot]
        if price is not None and r[6] != price:
            price_changes.append((name, r[6], price))
            r[6] = price
        if oldprice is not None and r[7] != oldprice:
            price_changes.append((name + ' (old)', r[7], oldprice))
            r[7] = oldprice
        if active and sci.values[r[2]] != active:
            r[2] = sci.put(active)
            sci_changes += 1
        if desc and cls.values[r[4]] != desc:
            r[4] = cls.put(desc)
            class_changes += 1
        # r[5] (form) and r[9] (barcode_valid) are deliberately never written

    doc = {'v': live['v'], 'src': live['src'], 'n': len(rows),
           'sci': sci.values, 'mfr': mfr.values, 'cls': cls.values, 'frm': frm.values,
           'r': rows}
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    live_rows = live['n']
    delta = len(rows) - live_rows
    report = {
        'live_rows': live_rows, 'rows': len(rows), 'delta': delta,
        'delta_pct': round(100.0 * delta / max(1, live_rows), 2),
        'price_changes': len(price_changes), 'sci_changes': sci_changes,
        'class_changes': class_changes, 'added_rows': len(added),
        'skipped_no_price': len(skipped_no_price),
        'sample_skipped_no_price': skipped_no_price[:5],
        'added_with_empty_form': sum(1 for r in rows[len(live['r']):] if frm.values[r[5]] == ''),
        'sample_price_changes': price_changes[:5],
        'sample_added': added[:5],
    }
    if a.report:
        json.dump(report, open(a.report, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))

    if abs(report['delta_pct']) > 10:
        print('REFUSED: row count moved %.2f%%, outside the 10%% band' % report['delta_pct'])
        return 3
    big = [p for p in price_changes if p[1] and p[2] and (p[2] > 3 * p[1] or p[1] > 3 * p[2])]
    if len(big) > 0.05 * max(1, live_rows):
        print('REFUSED: %d price moves over 3x, more than 5%% of rows' % len(big))
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
