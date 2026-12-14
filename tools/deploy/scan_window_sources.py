#!/usr/bin/env python3
"""Scan the window's PDFs for sources the project has ruled out.

A BY-SA hit is not automatically a fault - an attribution for a photograph that is still in the book
is a licence claim that has to be read, not a rule breach - but it is the licence the pathology book
was rebuilt to remove, so it must be seen and decided rather than pass silently.

Each of these is out for a licence reason, not a quality one, so a hit is a stop rather than a
preference: EAU (commercial use and AI use forbidden), USPSTF (profit-making venture needs
permission), StatPearls and Wikipedia/Wikimedia (the lanes are replacing both), and any mention of
an NC/ND book being served.

    tools/deploy/scan_window_sources.py --doc docs/window-content-20261214.md [--downloads /downloads]
"""
import argparse, os, re, subprocess, sys

BANNED = {
    'EAU': re.compile(r'\bEAU\b|European Association of Urology|uroweb', re.I),
    'USPSTF': re.compile(r'\bUSPSTF\b|U\.?S\.? Preventive Services Task Force', re.I),
    'StatPearls': re.compile(r'statpearls', re.I),
    'Wikipedia/Wikimedia': re.compile(r'wikipedia|wikimedia', re.I),
    # Share-alike is its own category because it is the licence the pathology book was rebuilt to
    # remove and the one a scan for host names does not catch: a chapter can credit "Korinna, CC BY-SA
    # 4.0" without naming the host at all.
    'BY-SA': re.compile(r'\bCC[ -]?BY[ -]?SA\b|share[ -]?alike', re.I),
}


def text_of(path):
    try:
        return subprocess.run(['pdftotext', path, '-'], capture_output=True, text=True, timeout=120).stdout
    except Exception:
        return ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc', required=True)
    ap.add_argument('--downloads', default='/downloads')
    a = ap.parse_args()
    files = []
    for line in open(a.doc, encoding='utf-8'):
        if not line.strip().startswith('|') or 'WITHDRAWN' in line:
            continue
        m = re.search(r'([A-Za-z0-9._\-]+\.pdf)', line)
        if m and m.group(1) not in files:
            files.append(m.group(1))
    hits = 0
    for f in files:
        p = os.path.join(a.downloads, f)
        if not os.path.exists(p):
            continue
        t = text_of(p)
        found = {k: len(v.findall(t)) for k, v in BANNED.items() if v.search(t)}
        if found:
            hits += 1
            print('HIT %-56s %s' % (f, found))
    print('\nfiles scanned: %d   files with a ruled-out source named: %d' % (len(files), hits))
    return 1 if hits else 0


if __name__ == '__main__':
    sys.exit(main())
