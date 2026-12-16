#!/usr/bin/env python3
"""Fail a change that touches how the app behaves without touching the documents that describe it.

docs/HAZARDS.md and docs/design-system-diff.md are the two documents that exist and that a lane
needs before writing code: the first lists what has actually cost time here, the second describes
the design system as served on a named day from named bytes. This gate used to name
docs/ARCHITECTURE.md and docs/DESIGN-SYSTEM.md - two files that were never written - and to accept
a `Docs-Reviewed:` line in the message instead. Eighteen commits carried that line, three of them
titled "scratch", and no commit was ever blocked for a document nobody had touched. A gate that
names a file which does not exist checks nothing, and a trailer is a sentence, not a reading.

So the rule is now the only one that can be checked: a commit that changes app source must also
change one of the two documents in the same commit. There is no trailer escape.

Two modes:

  --staged     for a pre-commit hook. Fails when the staged set touches app source and does not
               also touch one of the documents.
  (default)    for CI and for publish.sh. Fails when the newest commit touching app source is
               younger than the newest commit touching either document.

    tools/deploy/check_docs_gate.py --staged
    tools/deploy/check_docs_gate.py
"""
import argparse
import subprocess
import sys

DOCS = ("docs/HAZARDS.md", "docs/design-system-diff.md")
SOURCE = ("js/", "css/", "index.html", "sw.js", "functions/", "tools/deploy/", "tools/index/",
          "site/packs/index/", "site/packs/content-index.json", "site/lessons.json")


def git(*args):
    out = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def is_source(path):
    return any(path == s or path.startswith(s) for s in SOURCE)


def is_doc(path):
    return path in DOCS


def check_staged():
    staged = [p for p in git("diff", "--cached", "--name-only").splitlines() if p.strip()]
    src = [p for p in staged if is_source(p)]
    docs = [p for p in staged if is_doc(p)]
    if src and not docs:
        print("DOCS GATE: this commit changes how the app behaves and touches neither document.")
        print("  source changed: %s" % ", ".join(src[:8]))
        print("  change %s in this same commit." % " or ".join(DOCS))
        print("  (there is no trailer: a sentence saying the docs were read is not a reading)")
        return 1
    print("docs gate: ok (%d source file(s), %d doc(s))" % (len(src), len(docs)))
    return 0


def last_commit_for(paths):
    out = git("log", "-1", "--format=%ct %h", "--", *paths).strip()
    return out or "0 none"


def check_range():
    src_ts, src_sha = (last_commit_for(SOURCE).split() + ["none"])[:2]
    doc_ts, doc_sha = (last_commit_for(DOCS).split() + ["none"])[:2]
    if int(src_ts) > int(doc_ts):
        print("DOCS GATE: app source changed at %s, after the documents were last touched at %s."
              % (src_sha, doc_sha))
        print("  Change %s in the same commit as the source." % " or ".join(DOCS))
        return 1
    print("docs gate: ok (source %s, docs %s)" % (src_sha, doc_sha))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    a = ap.parse_args()
    sys.exit(check_staged() if a.staged else check_range())
