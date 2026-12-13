#!/usr/bin/env python3
"""Lesson numbers for a part, taken from the JSON that sits beside each PDF.

The filename is never the source: a lesson number comes from `meta.lesson` in the
`<same stem>.json` next to the PDF. Anything that cannot be resolved is refused by
name, so a part is never published with a guessed order.

  lesson_nums.py <dir>        print "num<TAB>path" lines, ordered by number
  lesson_nums.py --check <dir> print the same, but exit 1 and name every file it
                              could not resolve (this is what publish_part.sh uses)
"""
import json, os, sys


def resolve(d):
    pdfs = sorted(f for f in os.listdir(d) if f.lower().endswith(".pdf"))
    if not pdfs:
        sys.exit("REFUSED: no PDFs in %s" % d)
    out, bad, seen = [], [], {}
    for f in pdfs:
        p = os.path.join(d, f)
        j = os.path.splitext(p)[0] + ".json"
        if not os.path.exists(j):
            bad.append("%s: no JSON beside it (looked for %s)" % (f, os.path.basename(j)))
            continue
        try:
            meta = json.load(open(j, encoding="utf-8")).get("meta") or {}
        except Exception as e:
            bad.append("%s: %s does not parse (%s)" % (f, os.path.basename(j), e))
            continue
        n = meta.get("lesson")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            bad.append("%s: %s has no integer meta.lesson (found %r)"
                       % (f, os.path.basename(j), n))
            continue
        if n in seen:
            bad.append("%s: meta.lesson %d is already claimed by %s" % (f, n, seen[n]))
            continue
        seen[n] = f
        out.append((n, p))
    return sorted(out), bad


def main():
    a = sys.argv[1:]
    check = a[:1] == ["--check"]
    if check:
        a = a[1:]
    if len(a) != 1:
        sys.exit(__doc__)
    good, bad = resolve(a[0])
    if bad and check:
        for b in bad:
            print("REFUSED: " + b)
        print("REFUSED: %d of %d lesson files have no usable meta.lesson; nothing was built"
              % (len(bad), len(bad) + len(good)))
        return 1
    for n, p in good:
        print("%d\t%s" % (n, p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
