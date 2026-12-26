#!/usr/bin/env python3
"""Pre-commit guard: refuse staged backlog/ content with hosts, IPs, URLs, tokens or absolute paths.

Stand-in for gitleaks (not installed), limited to backlog/. Install with install_hooks.sh.
"""
import re
import subprocess
import sys

RULES = {
    "absolute path": r"/(?:Users|home|root|var|etc|opt|private)/[\w.-]+\S*",
    "URL": r"https?://\S+",
    "host": r"\b[\w-]+(?:\.[\w-]+)*\.(?:internal|corp|local|lan|intra)(?!\w|\.\w)",
    "user@host": r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b",
    "IPv4": r"\b(?!127\.0\.0\.1\b)\d{1,3}(?:\.\d{1,3}){3}\b",
    "token": r"\b(?:ghp|gho|ghs|github_pat|glpat|sk|xox[abp])[-_][A-Za-z0-9_-]{8,}",
    "cloud key": r"\bAKIA[0-9A-Z]{16}\b",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "credential assignment": r"(?i:\b(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,})",
}


def git(*args: str) -> str:
    return subprocess.run(  # noqa: S603 - argument list, no shell
        ["git", *args],  # noqa: S607 - resolved from PATH on purpose
        check=True, capture_output=True, text=True,
    ).stdout


def main() -> int:
    bad = []
    staged = git(
        "diff", "--cached", "--name-only", "-z", "--no-renames", "--diff-filter=d", "--", "backlog/"
    )
    for path in staged.split("\0"):
        if not path:
            continue
        for n, line in enumerate(git("show", f":{path}").splitlines(), 1):
            bad += [f"{path}:{n}: {why}" for why, rx in RULES.items() if re.search(rx, line)]
    for item in bad:
        print(f"backlog guard: {item}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
