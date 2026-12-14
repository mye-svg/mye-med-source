#!/usr/bin/env python3
"""Prove the docs gate by constructing the cases that must fail, in a scratch repository.

This exists because the gate itself passed while examining nothing. Its source patterns were written as
if they were relative to the site root, so `js/` never matched `site/js/app.js`, and a commit that
changed how the app behaves sailed through with "docs gate: ok". A check that names paths is proved
against a real tree by building the case that should fail and watching it fail, never by reasoning from
the file that defines the patterns.

    python3 tools/deploy/test_docs_gate.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "check_docs_gate.py")
FAILS = []


def sh(cwd, *args, env=None):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env)


def commit(repo, message):
    sh(repo, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message,
       "--allow-empty")


def expect(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  " + detail))
    if not cond:
        FAILS.append(name)


def run_gate(repo, *args):
    return sh(repo, sys.executable, os.path.join("tools", "deploy", "check_docs_gate.py"), *args)


def build(repo):
    os.makedirs(os.path.join(repo, "site", "js"), exist_ok=True)
    os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
    os.makedirs(os.path.join(repo, "tools", "deploy"), exist_ok=True)
    shutil.copy(GATE, os.path.join(repo, "tools", "deploy", "check_docs_gate.py"))
    open(os.path.join(repo, "site", "js", "app.js"), "w").write("// app\n")
    open(os.path.join(repo, "docs", "ARCHITECTURE.md"), "w").write("architecture\n")
    open(os.path.join(repo, "docs", "DESIGN-SYSTEM.md"), "w").write("design\n")
    sh(repo, "git", "init", "-q", ".")
    sh(repo, "git", "add", "-A")
    commit(repo, "docs: both documents, and a quiet app")


def main():
    repo = tempfile.mkdtemp()
    try:
        build(repo)
        expect("a clean tree passes", run_gate(repo).returncode == 0)

        # Case C, the one that shipped broken: a change to site/js/app.js with no document.
        open(os.path.join(repo, "site", "js", "app.js"), "a").write("// behaviour change\n")
        sh(repo, "git", "add", "-A")
        commit(repo, "app: behaviour change with no document")
        out = run_gate(repo)
        expect("a change to site/js/app.js with no document fails", out.returncode == 1,
               out.stdout + out.stderr)
        expect("the failure names the commit and the documents", "docs/ARCHITECTURE.md" in out.stdout)

        # The trailer is a statement, and it clears the gate.
        commit(repo, "app: behaviour change\n\nDocs-Reviewed: ARCHITECTURE DESIGN-SYSTEM")
        expect("the Docs-Reviewed trailer clears it", run_gate(repo).returncode == 0)

        # A document in the same commit clears it, and so does one after.
        open(os.path.join(repo, "site", "js", "app.js"), "a").write("// more\n")
        open(os.path.join(repo, "docs", "ARCHITECTURE.md"), "a").write("more\n")
        sh(repo, "git", "add", "-A")
        commit(repo, "app and docs together")
        expect("a document in the same commit clears it", run_gate(repo).returncode == 0)

        # Staged mode: a source file staged alone fails, the same file with a doc passes.
        open(os.path.join(repo, "site", "js", "app.js"), "a").write("// staged\n")
        sh(repo, "git", "add", "site/js/app.js")
        expect("staged mode fails on a source file alone", run_gate(repo, "--staged").returncode == 1)
        open(os.path.join(repo, "docs", "ARCHITECTURE.md"), "a").write("one more line\n")
        sh(repo, "git", "add", "docs/ARCHITECTURE.md")
        expect("staged mode passes once a document is staged too",
               run_gate(repo, "--staged").returncode == 0)

        # A path the gate does not name must not count as source: otherwise it fails everything.
        open(os.path.join(repo, "README.md"), "w").write("readme\n")
        sh(repo, "git", "add", "-A")
        commit(repo, "docs: unrelated file only")
        expect("an unrelated file does not trip it", run_gate(repo).returncode == 0)
    finally:
        shutil.rmtree(repo, ignore_errors=True)

    print("%d test(s) failed" % len(FAILS) if FAILS else "all tests passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
