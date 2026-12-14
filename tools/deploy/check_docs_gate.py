#!/usr/bin/env python3
"""Fail a change that touches how the app behaves without touching the documents that describe it.

docs/ARCHITECTURE.md and docs/DESIGN-SYSTEM.md were written so a lane would read the same map and the
same rules before writing code. Nothing made a lane read them: no hook, no workflow, no gate. A
document nobody is required to open is a hope, and this is the cheapest thing that turns it into a
requirement.

Two modes:

  --staged     for a pre-commit hook. Fails when the staged set touches app source and touches neither
               document, unless the commit message carries `Docs-Reviewed: ARCHITECTURE DESIGN-SYSTEM`.
  (default)    for CI and for publish.sh. Fails when the newest commit touching app source is younger
               than the newest commit touching either document, under the same trailer exception.

The trailer is the escape hatch, and it is deliberately a statement rather than a skip: it leaves a
line in the log saying someone claimed to have read them.

    tools/deploy/check_docs_gate.py --staged
    tools/deploy/check_docs_gate.py
"""
import argparse
import os
import subprocess
import sys

DOCS = ("docs/ARCHITECTURE.md", "docs/DESIGN-SYSTEM.md")
# Paths are relative to the REPOSITORY root, because that is what git reports. The site's own
# files live under site/ in the repo, so a pattern written as "js/" never matched anything and the
# gate was blind to the app it exists to guard. Both spellings are kept.
SOURCE = ("js/", "css/", "index.html", "sw.js", "functions/",
          "site/js/", "site/css/", "site/index.html", "site/sw.js", "site/functions/",
          "tools/deploy/", "tools/index/",
          "site/packs/index/", "site/packs/content-index.json", "site/lessons.json")
TRAILER = "Docs-Reviewed:"


def git(*args):
    out = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def is_source(path):
    return any(path == s or path.startswith(s) for s in SOURCE)


def examined(rows):
    """A pass says what it looked at. Zero examined is not a pass."""
    return "%d file(s) examined" % len(rows)


def is_doc(path):
    return path in DOCS


def trailer_present(message):
    for line in (message or "").splitlines():
        if line.strip().startswith(TRAILER):
            named = line.split(TRAILER, 1)[1].upper()
            return "ARCHITECTURE" in named and "DESIGN" in named
    return False


def check_staged():
    staged = [p for p in git("diff", "--cached", "--name-only").splitlines() if p.strip()]
    src = [p for p in staged if is_source(p)]
    docs = [p for p in staged if is_doc(p)]
    msg = ""
    for candidate in (".git/COMMIT_EDITMSG",):
        if os.path.isfile(candidate):
            with open(candidate, encoding="utf-8", errors="replace") as f:
                msg = f.read()
    if src and not docs and not trailer_present(msg):
        print("DOCS GATE: this commit changes how the app behaves and touches neither document.")
        print("  source changed: %s" % ", ".join(src[:8]))
        print("  read and update docs/ARCHITECTURE.md or docs/DESIGN-SYSTEM.md, or add a trailer:")
        print("  Docs-Reviewed: ARCHITECTURE DESIGN-SYSTEM   (a statement, not a skip)")
        return 1
    print("docs gate: ok, %s, %d doc(s) staged" % (examined(src), len(docs)))
    return 0


def last_commit_for(paths):
    out = git("log", "-1", "--format=%ct %h", "--", *paths).strip()
    return out or "0 none"


def check_range():
    src_ts, src_sha = (last_commit_for(SOURCE).split() + ["none"])[:2]
    doc_ts, doc_sha = (last_commit_for(DOCS).split() + ["none"])[:2]
    head_msg = git("log", "-1", "--format=%B")
    # Compare the commits, not only the seconds: two commits made in the same second would otherwise
    # compare equal and a source change with no document would pass.
    if src_sha != doc_sha and int(src_ts) >= int(doc_ts):
        if trailer_present(head_msg):
            print("docs gate: ok, by trailer on the head commit (source %s, docs %s)" % (src_sha, doc_sha))
            return 0
        print("DOCS GATE: app source changed at %s, after the documents were last touched at %s."
              % (src_sha, doc_sha))
        print("  Update docs/ARCHITECTURE.md or docs/DESIGN-SYSTEM.md, or add the trailer:")
        print("  Docs-Reviewed: ARCHITECTURE DESIGN-SYSTEM")
        return 1
    print("docs gate: ok (source %s, docs %s), %d pattern(s) in the source set"
          % (src_sha, doc_sha, len(SOURCE)))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    a = ap.parse_args()
    sys.exit(check_staged() if a.staged else check_range())
