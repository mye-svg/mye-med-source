# drugs.json contract, measured from the live file (17 Dec 2026)

The generator that produced `data/drugs.json` is gone: it lived in /tmp and no copy
exists in this repo's history under any name. This file records what the live
artifact actually is, so the next generator can be written to a specification
instead of a memory.

Measured from `https://mye-med.pages.dev/data/drugs.json` (27,488 rows, 3,991,884 B).

## Top level, in this key order

| key | meaning | observed |
|---|---|---|
| `v` | schema version | `2` |
| `src` | attribution string | `Egyptian Drug Database by Mahmoud Mohamed (github.com/mahmoudfalous/eg-drugs), CC BY 4.0` |
| `n` | row count | equal to `len(r)` |
| `sci` | scientific-name dictionary | 9,431 strings |
| `mfr` | manufacturer dictionary | 5,576 strings |
| `cls` | class/description dictionary | 2,896 strings |
| `frm` | form dictionary | 30 strings, form NAMES: syrup, tab, vial, "", spray, cream, drops, amp, supp, cap, sachet, gel, lotion, shampoo, eye, oint, lozenges, infusion, nasal, solution, inj, pen, powder, inhaler, cartridge, ear, ointment, patch, enema, effervescent |
| `r` | rows | array of 10-element arrays |

## A row

`[name, arabic, sci_i, mfr_i, cls_i, frm_i, price, oldprice, barcode, barcode_valid]`

- the four `*_i` are indexes into the dictionaries, interned in first-seen order;
- `price` is a float on every row (never int, never null);
- `oldprice` is a float or null (16,016 rows null);
- `barcode` is a string, empty when the source has none;
- `barcode_valid` is a string.

## Direct copies of the source CSV

`name`, `arabic`, `active` -> `sci`, `company` -> `mfr`, `description` -> `cls`,
`price` -> `price` (as float), `oldprice` -> `oldprice`, `barcode` -> `barcode`.

## NOT direct copies, and therefore unproven

1. `frm` (form name). The CSV `units` column is a small integer (0/1/2), not a name;
   code 1 alone maps to 11 different live forms. A keyword guess from the product name
   reproduces 22,769 of 27,488 rows (83%). The misses are systematic: live leaves the
   form empty for plural names ("... sachets", "... capsules") and says `syrup` where
   the name says `susp`.
2. `barcode_valid`. Values run from 0 to 100+, so it is not a flag. The best hypothesis
   (the number of live rows sharing the same name) reproduces 18,419 of 27,488 rows
   (67%). Nothing tested reproduces it fully.

A generator written today cannot reproduce the live file, so it cannot prove itself
against it. Two ways forward, and the choice is the owner's:

- recover the original generator (another machine, a backup, the person who wrote it), or
- define both fields afresh, accept that they change on every row, and say so before it ships.

## Rule for any future generator

It must reproduce the live shape exactly - key order, floats, unit names, index
interning - and it must pass `check_drugs_contract.py` against the live file before it
is allowed to write a new one.
