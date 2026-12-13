#!/usr/bin/env python3
"""Add the SPARTM rows the packs carry - but only for parts whose merged PDF is sound.

gen_spartm.py appends every missing (subject,chapter,part,lang) row. A part can have a
pack whose lesson PDFs were replaced while merged_*.pdf was not regenerated; adding its
row would put a part in front of the student that shows a merged document disagreeing
with its own lessons. So the row is added only when the merged check passes for that
pack, and everything skipped is listed with the reason.

    tools/index/spartm_add_checked.py --site <tree>            # report only
    tools/index/spartm_add_checked.py --site <tree> --apply
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_part_merged import check as merged_check  # noqa: E402

SPAN = re.compile(r'(?:(?:const|var|let)\s+)?(?<!typeof )SPARTM\s*=\s*(?!=)')


def literal_span(src):
    m = SPAN.search(src)
    if not m:
        raise SystemExit("SPARTM assignment not found")
    i = m.end()
    if src[i] != "[":
        raise SystemExit("unexpected SPARTM literal")
    depth, in_str, esc = 0, False, False
    while i < len(src):
        c = src[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return m.start(), i + 1
        i += 1
    raise SystemExit("unterminated SPARTM literal")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    index = os.path.join(a.site, "index.html")
    packs = os.path.join(a.site, "packs")
    core = json.load(open(os.path.join(packs, "index-core.json"), encoding="utf-8"))["subjects"]
    src = open(index, encoding="utf-8").read()
    start, end = literal_span(src)
    rows = json.loads(src[src.index("[", start):end])
    have = {(r[0], int(r[1]), int(r[2]), r[5]) for r in rows}

    add, skipped = [], []
    for path in sorted(glob.glob(os.path.join(packs, "*-ch*-p*.zip"))):
        m = re.match(r"([a-z]+)-ch(\d+)-p(\d+)\.zip$", os.path.basename(path))
        if not m:
            continue
        sid, ch, part = m.group(1), int(m.group(2)), int(m.group(3))
        langs = []
        if merged_check(path) != "skip":
            pass
        problem = merged_check(path)
        if problem == "skip":
            continue
        import zipfile
        z = zipfile.ZipFile(path)
        names = [n.lower() for n in z.namelist()]
        ar = any(n.endswith("_ar.pdf") or n == "merged_ar.pdf" for n in names)
        en = any(n.endswith("_en.pdf") or n == "merged_en.pdf" for n in names)
        npdf = 0
        try:
            import subprocess, tempfile
            if "merged_en.pdf" in names:
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
                    f.write(z.read("merged_EN.pdf"))
                    p = f.name
                out = subprocess.run(["pdfinfo", p], capture_output=True, text=True).stdout
                os.unlink(p)
                mm = re.search(r"^Pages:\s+(\d+)", out, re.M)
                npdf = int(mm.group(1)) if mm else 0
        except Exception:
            npdf = 0
        pdef = (((core.get(sid) or {}).get("chapters") or {}).get(str(ch)) or {}).get("parts", {}).get(str(part), {})
        t_en = (pdef.get("part_en") or "").strip() or ("Part %d" % part)
        t_ar = (pdef.get("part_ar") or "").strip() or t_en
        for lang, ok in (("ar", ar), ("en", en)):
            if not ok or (sid, ch, part, lang) in have:
                continue
            if problem:
                skipped.append((sid, ch, part, lang, problem.split(";")[0]))
                continue
            add.append([sid, ch, part, t_ar, t_en, lang, npdf])
            have.add((sid, ch, part, lang))

    print("rows before: %d | rows to add: %d | skipped (merged not sound): %d"
          % (len(rows), len(add), len(skipped)))
    for s in skipped[:12]:
        print("  skipped %s ch%s p%s %s: %s" % s)
    if not a.apply:
        print("report only - pass --apply to write")
        return 0
    if not add:
        print("nothing to add")
        return 0
    rows.extend(add)
    body = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    open(index, "w", encoding="utf-8").write(src[:start] + "const SPARTM=" + body + src[end:])
    print("wrote %s | rows now %d" % (index, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
