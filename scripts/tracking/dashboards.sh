#!/bin/sh
# dashboards.sh up|down: backlog browser, spec-view and claude-code-kanban, all on 127.0.0.1.
set -eu
root=$(git rev-parse --show-toplevel)
run=$(cd "$root" && cd "$(git rev-parse --git-dir)" && pwd)/tracking-run
KANBAN_VERSION=7.40.0
mkdir -p "$run"

# A pid file holds the pid and its start time: a reused pid does not match.
ours() { # pidfile
  pid=$(sed -n 1p "$1")
  [ -n "$pid" ] && [ -n "$(sed -n 2p "$1")" ] && [ "$(ps -o lstart= -p "$pid" 2>/dev/null)" = "$(sed -n 2p "$1")" ]
}

tree() { # pid -> pid and all its descendants
  echo "$1"
  for child in $(pgrep -P "$1"); do tree "$child"; done
}

start() { # name, command...
  name=$1; shift
  if [ -f "$run/$name.pid" ] && ours "$run/$name.pid"; then
    echo "$name already running"; return
  fi
  (cd "$root" && nohup "$@" >"$run/$name.log" 2>&1 & { echo $!; ps -o lstart= -p $! || :; } >"$run/$name.pid")
}

case "${1:-}" in
  up)
    start backlog backlog browser --port 6420 --no-open --non-interactive
    # spec-view 0.5.2 hard-codes host 0.0.0.0 in its CLI; serve the same app on loopback only.
    py="$(uv tool dir)/spec-view/bin/python"
    start spec-view "$py" -c "
import uvicorn
from pathlib import Path
from spec_view.cli import _resolve_config
from spec_view.web.server import create_app
root = Path('.').resolve()
uvicorn.run(create_app(root, _resolve_config(root)), host='127.0.0.1', port=8080, log_level='warning')"
    start kanban npx --yes "claude-code-kanban@$KANBAN_VERSION" --port 3541
    echo "backlog   http://127.0.0.1:6420"
    echo "spec-view http://127.0.0.1:8080"
    echo "kanban    http://127.0.0.1:3541"
    echo "logs: $run/*.log"
    ;;
  down)
    for f in "$run"/*.pid; do
      [ -f "$f" ] || continue
      # collect the whole tree before killing: children of a dead parent are reparented
      if ours "$f"; then kill $(tree "$pid") 2>/dev/null || true; fi
      rm -f "$f"
    done
    echo "stopped"
    ;;
  *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
