#!/bin/bash
# Install the pre-commit hook that runs the docs gate, once per clone.
#
# The hook is the only thing enforcing this today: it catches a lane before the commit exists,
# and `git commit --no-verify` skips it. A workflow would not be skippable; none exists yet.
#
#   bash tools/deploy/install_hooks.sh
set -u
REPO="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || { echo "not in a repository"; exit 1; }
HOOK="$REPO/.git/hooks/pre-commit"
if [ -f "$HOOK" ] && ! grep -q 'check_docs_gate' "$HOOK"; then
  cp "$HOOK" "$HOOK.bak.$(date +%s)"
  echo "kept the previous hook as a backup"
fi
cat > "$HOOK" <<'EOF'
#!/bin/bash
# Installed by tools/deploy/install_hooks.sh - fails a commit that changes app behaviour without
# touching docs/HAZARDS.md or docs/design-system-diff.md. There is no trailer: the documents
# have to be changed in the same commit.
exec python3 tools/deploy/check_docs_gate.py --staged
EOF
chmod +x "$HOOK"
echo "installed $HOOK"
python3 tools/deploy/check_docs_gate.py --staged
