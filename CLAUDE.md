# PEO

Python CLI + thin Claude Code plugin. Specification: `docs/design/spec/` (French). It is the source of truth.

## Rules

- Change the spec before the code. If code and spec disagree, stop and ask.
- Tests first. Acceptance test IDs (A1.x, A2.x…) come from `docs/design/spec/16-test-plan.md`; name tests after them.
- Runtime: Python ≥ 3.11 standard library only. Dev dependencies: pytest, hypothesis, jsonschema, ruff.
- Never `shell=True`, anywhere. In `src/peo/`, every subprocess goes through the injectable command runner (spec 14, section 4.1); tests and maintenance scripts may call `subprocess.run` with an argument list.
- Outputs are deterministic: sorted keys, stable order, no timestamps in plans.
- Code, identifiers, messages and catalog entries in English. Design docs stay in French.
- `src/peo/gate.py` and `src/peo/context.py` import only json, os, pathlib, fnmatch, tomllib and flow (latency < 100 ms).
- Never commit files from a real project. Fixtures are hand-written (spec 16, section 2).
- Contribution rules and the seven principles: `CONTRIBUTING.md`.

## Progress tracking (mandatory)

Status lives in `backlog/` (Backlog.md, tracked in git, public repo). Spec Kit `tasks.md` stays the detailed plan; `scripts/tracking/sync_specs_to_backlog.py` mirrors it one way (features 012 and later; earlier ones are finished and untracked).

- Before starting a task, move it to In Progress in Backlog.md.
- Once it is validated (tests green), tick its box in `tasks.md` and move it to Done (or run the sync script).
- Never end a session with an In Progress task lacking a note on where you stopped and the next step.
- One In Progress task at a time, unless the user asks for parallel work.
- Never put hosts, IPs, internal URLs, tokens or absolute paths in Backlog tasks or notes. `scripts/tracking/install_hooks.sh` installs a pre-commit guard limited to `backlog/`.

## Commands

- `uv run pytest` — tests
- `uv run ruff check .` — lint
- `uv run python docs/design/spec/schemas/check_examples.py docs/design/spec/schemas` — schema examples
