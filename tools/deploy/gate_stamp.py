#!/usr/bin/env python3
"""A stamp that says the gates ran on this tree, written only by publish.sh.

Why this exists. publish.sh could not complete from 2026-12-12 23:55Z, so for two days every deploy
went around it: tools/gen_publish.sh called wrangler directly and the gates were never on the path.
Nothing failed when they were bypassed, and the day produced fifteen checks that measured something
other than what they claimed, every one of them found by a person reading pages rather than by a gate.

So the deploy itself now demands proof that the gates ran: publish.sh writes a stamp after its last
gate, and pages_deploy.sh refuses a tree without a fresh one for the commit it is about to ship.

What the stamp carries, and why each part matters:
  commit     the repository commit the tree was built from
  tree_fpr   fpr.sh over the tree, so a tree edited after the gates fails the check
  gates      every gate by name with its exit code, so a stamp cannot claim a gate that never ran
  gated_at   when, so a stamp from yesterday cannot ship today's tree

What it does not do: stop someone who deliberately recomputes the fingerprint and writes the file by
hand. It stops the accident, which is what happened, and it makes a forgery a conscious act with a
name attached rather than a missing call nobody noticed.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_AGE_HOURS = 12


def tree_fingerprint(tree):
    out = subprocess.run(["bash", os.path.join(HERE, "fpr.sh"), tree],
                         capture_output=True, text=True)
    return (out.stdout or "").strip()


def tree_digest(tree):
    """A digest over every file in the tree, so an edit after the gates cannot ride along."""
    h = hashlib.sha256()
    for root, dirs, files in os.walk(tree):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(root, name)
            rel = os.path.relpath(p, tree)
            h.update(rel.encode("utf-8", "replace"))
            try:
                with open(p, "rb") as f:
                    while True:
                        chunk = f.read(1 << 20)
                        if not chunk:
                            break
                        h.update(chunk)
            except OSError:
                h.update(b"<unreadable>")
    return h.hexdigest()


def repo_commit(tree):
    out = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(tree)) if False else tree,
                          "rev-parse", "HEAD"], capture_output=True, text=True)
    if out.returncode == 0:
        return out.stdout.strip()
    return os.environ.get("MYE_COMMIT", "")


def stamp_path(tree):
    return os.environ.get("MYE_STAMP") or (tree.rstrip("/") + ".gate-stamp.json")


def write(tree, commit, gates):
    data = {"commit": commit or repo_commit(tree),
            "tree_fpr": tree_fingerprint(tree),
            "tree_digest": tree_digest(tree),
            "gates": gates,
            "gated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "mode": os.environ.get("MYE_STAMP_MODE", "gates")}
    path = stamp_path(tree)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    print("gate stamp written: %s (%d gates, commit %s)" % (path, len(gates), data["commit"][:12]))
    return 0


def verify(tree, required_commit):
    path = stamp_path(tree)
    if not os.path.isfile(path):
        print("DEPLOY REFUSED: no gate stamp at %s." % path)
        print("  This tree was not put through publish.sh, so no gate has run on it.")
        print("  Run: MYE_MIRROR=%s bash tools/deploy/publish.sh check" % tree)
        return 1
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print("DEPLOY REFUSED: the gate stamp at %s cannot be read (%s)" % (path, e))
        return 1
    bad = [name for name, code in (data.get("gates") or {}).items() if str(code) != "0"]
    if bad:
        print("DEPLOY REFUSED: the gate stamp records failures: %s" % ", ".join(sorted(bad)))
        return 1
    if not data.get("gates"):
        print("DEPLOY REFUSED: the gate stamp records no gates, so nothing was proven")
        return 1
    if required_commit and data.get("commit") != required_commit:
        print("DEPLOY REFUSED: the stamp is for commit %s, this tree is %s"
              % (str(data.get("commit"))[:12], required_commit[:12]))
        return 1
    now = time.time()
    try:
        gated = time.mktime(time.strptime(data["gated_at"], "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    except Exception:
        gated = 0
    age = (now - gated) / 3600.0
    if age > MAX_AGE_HOURS:
        print("DEPLOY REFUSED: the stamp is %.1f hours old, older than the %d-hour limit"
              % (age, MAX_AGE_HOURS))
        return 1
    if data.get("tree_fpr") != tree_fingerprint(tree):
        print("DEPLOY REFUSED: the tree changed after the gates ran (fingerprint differs)")
        return 1
    if data.get("tree_digest") != tree_digest(tree):
        print("DEPLOY REFUSED: a file in the tree changed after the gates ran")
        return 1
    print("gate stamp ok: %d gates passed at %s on commit %s"
          % (len(data["gates"]), data["gated_at"], str(data.get("commit"))[:12]))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["write", "verify"])
    ap.add_argument("--tree", required=True)
    ap.add_argument("--commit", default="")
    ap.add_argument("--gate", action="append", default=[], help="name=exitcode, repeatable")
    a = ap.parse_args()
    if a.mode == "write":
        gates = {}
        for g in a.gate:
            name, _, code = g.partition("=")
            gates[name] = int(code or 0)
        sys.exit(write(a.tree, a.commit, gates))
    sys.exit(verify(a.tree, a.commit))
