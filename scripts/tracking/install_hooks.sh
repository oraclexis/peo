#!/bin/sh
# Install the backlog/ pre-commit guard (idempotent). Refuses to overwrite a foreign hook.
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"
hook=$(git rev-parse --git-path hooks/pre-commit)  # worktrees, core.hooksPath
line='python3 "$(git rev-parse --show-toplevel)/scripts/tracking/check_backlog_secrets.py" || exit 1'
if [ -f "$hook" ] && ! grep -qF 'check_backlog_secrets' "$hook"; then
  echo "pre-commit hook already exists; add this line yourself: $line" >&2
  exit 1
fi
[ -f "$hook" ] || printf '#!/bin/sh\n' > "$hook"
grep -qF 'check_backlog_secrets' "$hook" || printf '%s\n' "$line" >> "$hook"
chmod +x "$hook"
echo "installed: $hook"
