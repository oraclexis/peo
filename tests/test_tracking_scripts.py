"""Maintenance scripts in scripts/tracking/ (not shipped in src/peo), run on throwaway repositories."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/tracking"


def run(cwd, *args, check=True):
    return subprocess.run([str(a) for a in args], cwd=cwd, check=check, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(SCRIPTS, root / "scripts/tracking", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "backlog/tasks").mkdir(parents=True)
    run(root, "git", "init", "-q")
    run(root, "git", "config", "user.email", "t@example.invalid")
    run(root, "git", "config", "user.name", "t")
    run(root, "git", "config", "core.hooksPath", ".git/hooks")
    return root


def task(root, name, label="012-x", tid="T001", status="To Do", folder="tasks", extra=""):
    path = root / "backlog" / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nid: TASK-1\ntitle: {tid} thing\nstatus: {status}\n{extra}labels:\n  - {label}\n---\n")
    return path


def spec(root, feature, line):
    (root / "specs" / feature).mkdir(parents=True)
    (root / "specs" / feature / "tasks.md").write_text(line + "\n")


def guard(root):
    return run(root, sys.executable, "scripts/tracking/check_backlog_secrets.py", check=False)


def sync(root):
    return run(root, sys.executable, "scripts/tracking/sync_specs_to_backlog.py", "--dry-run").stdout


def test_guard_accepts_a_non_ascii_file_name(repo):
    task(repo, "task-1 - Écrire.md")
    run(repo, "git", "add", "backlog")
    result = guard(repo)
    assert result.returncode == 0, result.stderr


def test_guard_scans_a_renamed_file(repo):
    old = task(repo, "old.md", extra="x: 1\n" * 30)
    run(repo, "git", "add", "backlog")
    run(repo, "git", "commit", "-qm", "c")
    new = old.with_name("new.md")
    old.rename(new)
    new.write_text(new.read_text() + "see https://h.example/p\n")
    run(repo, "git", "add", "-A", "backlog")
    assert "URL" in guard(repo).stderr


@pytest.mark.parametrize("line", ["deploy on db01.corp.internal.", "ssh alice@db.example.org"])
def test_guard_refuses_a_bare_host(repo, line):
    task(repo, "t.md").write_text(line + "\n")
    run(repo, "git", "add", "backlog")
    assert guard(repo).returncode == 1


def test_guard_accepts_local_file_names_and_versions(repo):
    task(repo, "t.md").write_text("docs/dogfooding.local.md .claude/settings.local.json backlog.md@1.57.4\n")
    run(repo, "git", "add", "backlog")
    result = guard(repo)
    assert result.returncode == 0, result.stderr


def test_sync_redacts_the_whole_value(repo):
    spec(repo, "012-x", "- [ ] T001 /Users/alice/x https://git.corp.internal/p db01.corp.internal")
    out = sync(repo)
    assert "<redacted>" in out
    assert "alice" not in out and "corp" not in out


def test_sync_reads_the_feature_from_labels_not_assignee(repo):
    spec(repo, "012-x", "- [ ] T001 thing")
    task(repo, "t.md", extra="assignee:\n  - alice\n")
    assert "create=0" in sync(repo)


@pytest.mark.parametrize("folder", ["completed", "archive/tasks"])
def test_sync_does_not_recreate_a_moved_task(repo, folder):
    spec(repo, "012-x", "- [x] T001 thing")
    task(repo, "t.md", status="Done", folder=folder)
    assert "create=0 done=0" in sync(repo)


def test_sync_closes_a_ticked_task_of_an_old_feature(repo):
    spec(repo, "008-x", "- [x] T040 thing")
    task(repo, "t.md", label="008-x", tid="T040")
    assert "create=0 done=1" in sync(repo)


def test_sync_does_not_create_ticked_tasks_of_old_features(repo):
    spec(repo, "008-x", "- [x] T001 thing")
    assert "create=0 done=0" in sync(repo)


def test_stop_report_is_a_system_message_on_stdout(repo):
    task(repo, "t.md", status="In Progress")
    out = run(repo, sys.executable, "scripts/tracking/stop_report.py").stdout
    assert "In Progress without notes: TASK-1" in json.loads(out)["systemMessage"]


def test_status_without_tasks(repo):
    assert "TOTAL" in run(repo, "sh", "scripts/tracking/status.sh").stdout


def test_status_counts_completed_tasks(repo):
    task(repo, "t.md", status="Done", folder="completed")
    assert "done   1" in run(repo, "sh", "scripts/tracking/status.sh").stdout


def test_hook_installs_in_a_linked_worktree(repo, tmp_path):
    run(repo, "git", "config", "--unset", "core.hooksPath")
    run(repo, "git", "add", "scripts")
    run(repo, "git", "commit", "-qm", "c")
    tree = tmp_path / "tree"
    run(repo, "git", "worktree", "add", "-q", tree)
    run(tree, "sh", "scripts/tracking/install_hooks.sh")
    assert "check_backlog_secrets" in (repo / ".git/hooks/pre-commit").read_text()


def alive(pid):
    state = run(".", "ps", "-o", "stat=", "-p", pid, check=False).stdout.strip()
    return bool(state) and not state.startswith("Z")


def test_down_stops_the_whole_tree(repo):
    leaf = repo / "leaf.pid"
    parent = subprocess.Popen(["sh", "-c", f"sh -c 'sleep 60 & echo $! > {leaf}; wait' & wait"])
    try:
        while not (leaf.exists() and leaf.read_text().strip()):
            time.sleep(0.05)
        started = run(repo, "ps", "-o", "lstart=", "-p", parent.pid).stdout
        (repo / ".git/tracking-run").mkdir()
        (repo / ".git/tracking-run/kanban.pid").write_text(f"{parent.pid}\n{started}")
        run(repo, "sh", "scripts/tracking/dashboards.sh", "down")
        time.sleep(0.5)
        parent.poll()
        assert not alive(leaf.read_text().strip()) and not alive(parent.pid)
    finally:
        parent.kill()
        if leaf.exists() and alive(leaf.read_text().strip()):
            run(repo, "kill", leaf.read_text().strip(), check=False)


def test_down_spares_a_process_that_reused_the_pid(repo):
    other = subprocess.Popen(["sleep", "60"])
    try:
        (repo / ".git/tracking-run").mkdir()
        (repo / ".git/tracking-run/kanban.pid").write_text(f"{other.pid}\nThu Jan  1 00:00:00 1970\n")
        run(repo, "sh", "scripts/tracking/dashboards.sh", "down")
        time.sleep(0.3)
        assert other.poll() is None
    finally:
        other.kill()


def test_guard_accepts_loopback(repo):
    task(repo, "t.md").write_text('browser_hostname: "127.0.0.1"\n')
    run(repo, "git", "add", "backlog")
    result = guard(repo)
    assert result.returncode == 0, result.stderr


def test_up_does_not_take_a_dead_old_pid_file_for_a_running_server(repo, monkeypatch, tmp_path):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name in ("backlog", "npx", "uv"):
        (stubs / name).write_text("#!/bin/sh\nexec true\n")
        (stubs / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{stubs}:{os.environ['PATH']}")
    dead = subprocess.Popen(["true"])
    dead.wait()
    (repo / ".git/tracking-run").mkdir()
    (repo / ".git/tracking-run/backlog.pid").write_text(f"{dead.pid}\n")
    assert "backlog already running" not in run(repo, "sh", "scripts/tracking/dashboards.sh", "up").stdout


def test_up_survives_a_server_that_exits_at_once(repo, monkeypatch, tmp_path):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    # ps fails as it does on Linux once the process is gone
    for name, code in (("backlog", 0), ("npx", 0), ("uv", 0), ("ps", 1)):
        (stubs / name).write_text(f"#!/bin/sh\nexit {code}\n")
        (stubs / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{stubs}:{os.environ['PATH']}")
    result = run(repo, "sh", "scripts/tracking/dashboards.sh", "up", check=False)
    assert result.returncode == 0, result.stderr
