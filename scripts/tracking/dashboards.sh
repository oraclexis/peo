#!/bin/sh
# dashboards.sh up|down: backlog browser, spec-view and claude-code-kanban, all on 127.0.0.1.
set -eu
root=$(git rev-parse --show-toplevel)
run="$root/.git/tracking-run"
KANBAN_VERSION=7.40.0
mkdir -p "$run"

start() { # name, command...
  name=$1; shift
  if [ -f "$run/$name.pid" ] && kill -0 "$(cat "$run/$name.pid")" 2>/dev/null; then
    echo "$name already running"; return
  fi
  (cd "$root" && nohup "$@" >"$run/$name.log" 2>&1 & echo $! >"$run/$name.pid")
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
      pid=$(cat "$f")
      # npx and uv spawn children: stop the process group leader and its children.
      pkill -P "$pid" 2>/dev/null || true
      kill "$pid" 2>/dev/null || true
      rm -f "$f"
    done
    echo "stopped"
    ;;
  *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
