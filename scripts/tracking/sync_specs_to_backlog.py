#!/usr/bin/env python3
"""One-way, idempotent sync: Spec Kit tasks.md -> Backlog.md (stdlib only).

Key = (feature label, task id). A checked box sets Done; a backlog status is never
moved back (In Progress / Review live only in Backlog). Features before FIRST_FEATURE
are finished and out of tracking: only their still-open tasks are synced.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_backlog_secrets import RULES  # noqa: E402 - sibling script, one rule list for both

FIRST_FEATURE = 12
LINE = re.compile(r"^- \[([ xX])\] (T\d{3}[a-z]?)\b\s*(.*)$")
SENSITIVE = re.compile("|".join(RULES.values()))
TITLE_MAX = 100


def clean(text: str) -> str:
    text = re.sub(r"^(\[[^\]]*\]\s*)+", "", text)  # drop [P] [US1] markers
    text = SENSITIVE.sub("<redacted>", text.strip())
    return text if len(text) <= TITLE_MAX else text[: TITLE_MAX - 1].rstrip() + "…"


def recent(feature: str) -> bool:
    number = feature.split("-")[0]
    return number.isdigit() and int(number) >= FIRST_FEATURE


def spec_tasks(root: Path):
    for tasks in sorted(root.glob("specs/*/tasks.md")):
        feature = tasks.parent.name
        for raw in tasks.read_text(encoding="utf-8").splitlines():
            m = LINE.match(raw)
            if not m:
                continue
            yield feature, m.group(2), clean(m.group(3)), m.group(1) != " "


def existing(root: Path):
    found = {}
    # moved tasks still exist; tasks/ is read last so it wins
    live = root / "backlog" / "tasks"
    folders = ("archive/tasks", "completed", "tasks")
    for f in (f for d in folders for f in (root / "backlog" / d).glob("*.md")):
        head = re.match(r"---\n(.*?)\n---\n", f.read_text(encoding="utf-8"), re.S).group(1)
        title = re.search(r"^title:[ \t]*(?:>-?[ \t]*\n[ \t]+)?(.*)$", head, re.M)  # folded scalars
        status = re.search(r"^status: (.*)$", head, re.M)
        tid = re.search(r"^id: (.*)$", head, re.M)
        block = re.search(r"^labels:\n((?:  - .*(?:\n|$))+)", head, re.M)
        labels = re.findall(r"^  - (.*)$", block.group(1), re.M) if block else []
        if title and status and tid and labels:
            key = (labels[0].strip("'\""), title.group(1).strip("'\"").split(" ")[0])
            # a moved task is closed for the sync: never edited, never recreated
            state = status.group(1).strip("'\"") if f.parent == live else "Done"
            found[key] = (tid.group(1).strip(), state)
    return found


def backlog(*args):
    subprocess.run(  # noqa: S603 - argument list, no shell
        ["backlog", *args, "--plain"],  # noqa: S607 - resolved from PATH on purpose
        check=True,
        stdout=subprocess.DEVNULL,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    root = Path(__file__).resolve().parents[2]
    have = existing(root)
    n = {"create": 0, "done": 0, "same": 0}
    for feature, tid, text, done in spec_tasks(root):
        status = "Done" if done else "To Do"
        cur = have.get((feature, tid))
        if cur is None and done and not recent(feature):
            continue  # finished before tracking started
        if cur is None:
            print(f"create {feature} {tid} [{status}] {text}")
            n["create"] += 1
            if not dry:
                backlog("task", "create", f"{tid} {text}", "-l", feature, "-s", status)
        elif done and cur[1] != "Done":
            print(f"done   {feature} {tid} ({cur[0]})")
            n["done"] += 1
            if not dry:
                backlog("task", "edit", cur[0].replace("TASK-", ""), "-s", "Done")
        else:
            n["same"] += 1
    prefix = "dry-run: " if dry else ""
    print(f"{prefix}create={n['create']} done={n['done']} unchanged={n['same']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
