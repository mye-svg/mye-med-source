#!/usr/bin/env python3
"""Batch 1 of the pre-standard census: measure markers on served lesson members.

Read-only. Writes one CSV row per lesson member. Nothing here decides a bucket:
print markers (body type size, citation codes) and source markers (URLs, domains,
licence lines) are separate columns, and packaging flags (sources.json, corpus/) are
a third group that never stands in for a build record.

    census_batch.py --packs-from LIST --out CSV [--limit N]
"""
import argparse
import collections
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import zipfile

import pymupdf

CODE_RE = re.compile(r"\[[A-Z][A-Z0-9-]{1,7}\]")
URL_RE = re.compile(r"https?://[^\s\)\]\},;]+")
LIC_RE = re.compile(r"licen[cs]e\s*:", re.I)


def median_pt(doc):
    """Median font size weighted by characters drawn, over text pages."""
    sizes = collections.Counter()
    for page in doc:
        try:
            d = page.get_text("dict")
        except Exception:
            continue
        for block in d.get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    t = span.get("text") or ""
                    if not t.strip():
                        continue
                    sizes[round(span.get("size") or 0, 1)] += len(t)
    if not sizes:
        return 0.0
    total = sum(sizes.values())
    acc = 0
    for size in sorted(sizes):
        acc += sizes[size]
        if acc >= total / 2.0:
            return size
    return sorted(sizes)[-1]


def domain(u):
    m = re.match(r"https?://([^/]+)", u)
    return (m.group(1) if m else "").lower().lstrip("www.")


def measure(pack):
    out = []
    z = zipfile.ZipFile(pack)
    names = z.namelist()
    has_src = any(os.path.basename(n).lower() == "sources.json" for n in names)
    has_corpus = any(n.lower().startswith("corpus/") or "/corpus/" in n.lower() for n in names)
    pack_sha = hashlib.sha256(open(pack, "rb").read()).hexdigest()
    for n in sorted(names):
        if not (n.lower().startswith("lessons/") and n.lower().endswith("_en.pdf")):
            continue
        data = z.read(n)
        sha = hashlib.sha256(data).hexdigest()
        doc = pymupdf.open(stream=data, filetype="pdf")
        pages = doc.page_count
        pt = median_pt(doc)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        codes = CODE_RE.findall(text)
        urls = URL_RE.findall(text)
        doms = collections.Counter(domain(u) for u in urls)
        lic = len(LIC_RE.findall(text))
        out.append({
            "pack": os.path.basename(pack),
            "pack_sha256": pack_sha,
            "member": n,
            "sha256": sha,
            "pages": pages,
            "median_pt": pt,
            "citation_codes": len(codes),
            "distinct_codes": len(set(codes)),
            "urls": len(urls),
            "distinct_domains": len(doms),
            "top_domain": (doms.most_common(1)[0][0] if doms else ""),
            "wikipedia_urls": sum(v for k, v in doms.items() if "wikipedia.org" in k),
            "licence_lines": lic,
            "pack_has_sources_json": int(has_src),
            "pack_has_corpus": int(has_corpus),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packs-from", required=True, help="file with one pack path per line")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    packs = [l.strip() for l in open(a.packs_from) if l.strip()]
    if a.limit:
        packs = packs[:a.limit]
    cols = ["pack", "pack_sha256", "member", "sha256", "pages", "median_pt", "citation_codes",
            "distinct_codes", "urls", "distinct_domains", "top_domain", "wikipedia_urls",
            "licence_lines", "pack_has_sources_json", "pack_has_corpus"]
    rows = 0
    new = not os.path.exists(a.out)
    with open(a.out, "a", encoding="utf-8") as f:
        if new:
            f.write(",".join(cols) + "\n")
        for p in packs:
            try:
                recs = measure(p)
            except Exception as e:
                f.write("%s,,,,,,,,,,,,,,ERROR:%s\n" % (os.path.basename(p), str(e).replace(",", ";")))
                continue
            for r in recs:
                f.write(",".join(str(r[c]) for c in cols) + "\n")
                rows += 1
    print("packs measured: %d, lesson rows: %d" % (len(packs), rows))


if __name__ == "__main__":
    main()
