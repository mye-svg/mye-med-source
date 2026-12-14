#!/usr/bin/env python3
"""Measure a lesson PDF. This is the only source of truth for the numbers that
packs/index/*.json is allowed to carry: if a number cannot be measured from the
file, it does not go in the index.

    tools/index/words.py <file.pdf>          -> JSON {pages, words, ar_tokens}
"""
import json
import re
import subprocess
import sys


def pdf_stats(path):
    pages = 0
    info = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    if m:
        pages = int(m.group(1))
    text = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout
    return {
        "pages": pages,
        "words": len(text.split()),
        "ar_tokens": len(re.findall(r"[\u0600-\u06FF]+", text)),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: words.py <file.pdf>")
    print(json.dumps(pdf_stats(sys.argv[1]), ensure_ascii=False))
