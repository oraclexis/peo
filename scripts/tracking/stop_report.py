#!/usr/bin/env python3
"""Stop hook: print task counts per status and warn about In Progress tasks without notes.

Never blocks: every path exits 0.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

NOTES = re.compile(r"<!-- SECTION:NOTES:BEGIN -->\s*(\S.*?)\s*<!-- SECTION:NOTES:END -->", re.S)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    counts, bare = Counter(), []
    for f in sorted((root / "backlog" / "tasks").glob("*.md")):
        text = f.read_text(encoding="utf-8")
        m = re.search(r"^status: (.*)$", text, re.M)
        if not m:
            continue
        status = m.group(1).strip("'\"")
        counts[status] += 1
        if status == "In Progress" and not NOTES.search(text):
            bare.append(re.search(r"^id: (.*)$", text, re.M).group(1))
    order = ("To Do", "In Progress", "Review", "Done")
    line = " | ".join(f"{s}: {counts.get(s, 0)}" for s in order)
    message = f"[tracking] {line}"
    if bare:
        message += f"\n[tracking] In Progress without notes: {', '.join(bare)}"
    print(json.dumps({"systemMessage": message}))  # a Stop hook's stderr is hidden on exit 0


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - a hook must never block the session
        print(f"[tracking] report skipped: {exc}", file=sys.stderr)
    sys.exit(0)
