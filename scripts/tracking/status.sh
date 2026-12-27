#!/bin/sh
# Done / in progress / to do per feature (label), from backlog/. Read-only, no backlog binary needed.
exec python3 - "$(git rev-parse --show-toplevel)" <<'PY'
import re, sys
from collections import Counter, defaultdict
from pathlib import Path

per, total = defaultdict(Counter), Counter()
for f in sorted(f for d in ("tasks", "completed") for f in (Path(sys.argv[1]) / "backlog" / d).glob("*.md")):
    head = re.match(r"---\n(.*?)\n---\n", f.read_text(encoding="utf-8"), re.S).group(1)
    status = re.search(r"^status: (.*)$", head, re.M).group(1).strip("'\"")
    block = re.search(r"^labels:\n((?:  - .*(?:\n|$))+)", head, re.M)
    label = re.findall(r"^  - (.*)$", block.group(1), re.M)[0] if block else "(no label)"
    per[label][status] += 1
    total[status] += 1

def row(name, c):
    n = sum(c.values())
    open_ = c["In Progress"] + c["Review"]
    return f"{name:<34} done {c['Done']:>3}  doing {open_:>2}  todo {c['To Do']:>3}  {100 * c['Done'] // max(n, 1):>3}%"

for name in sorted(per):
    print(row(name, per[name]))
print(row("TOTAL", total))
PY
