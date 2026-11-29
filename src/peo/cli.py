"""Command-line entry point (spec 11).

The envelope, exit codes and command names exist for every command. Each command is
implemented in its phase (P1: discover, catalog, status; P2: questions, select; ...).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from shutil import which
from typing import Any

from peo import SCHEMA_VERSION, __version__, runner

# Exit codes (spec 11, section 1.3)
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_STATUS_FINDINGS = 3
EXIT_CONSENT_OR_STALE_PLAN = 4
EXIT_PREREQUISITE = 5
EXIT_SELECTION_IMPOSSIBLE = 6

# Command name -> phase that implements it (docs/design/07-mvp-et-roadmap.md, section 4)
COMMANDS: dict[str, str] = {
    "discover": "P1",
    "catalog": "P1",
    "status": "P1",
    "questions": "P2",
    "select": "P2",
    "plan": "P3",
    "apply": "P3",
    "render-doc": "P3",
    "tools": "P3",
    "flow": "P4",
    "gate": "P4",
    "context": "P4",
}


def envelope(command: str, ok: bool, data: Any = None,
             warnings: list[dict] | None = None, errors: list[dict] | None = None) -> dict:
    """JSON envelope shared by every command (spec 11, section 1.2)."""
    return {
        "schema": SCHEMA_VERSION,
        "command": command,
        "ok": ok,
        "data": data if data is not None else {},
        "warnings": warnings or [],
        "errors": errors or [],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="peo", description="Project Engineering Orchestrator")
    parser.add_argument("--version", action="version", version=f"peo {__version__}")
    parser.add_argument("--project", metavar="DIR", help="project root (default: git root of cwd)")
    parser.add_argument("--json", action="store_true", help="print the JSON envelope on stdout")
    parser.add_argument("--catalog", metavar="SOURCE", help="local path or URL@ref of the catalog")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    for name, phase in COMMANDS.items():
        if name == "discover":
            p = sub.add_parser(name, help="detect the project profile (spec 11, section 2.1)")
            # SUPPRESS: without it the subparser default overwrites the global option.
            p.add_argument("--project", metavar="DIR", default=argparse.SUPPRESS,
                           help="project root")
            p.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                           help="print the JSON envelope on stdout")
            p.add_argument("--write", action="store_true", help="write .peo/profile.json")
            continue
        if name == "status":
            p = sub.add_parser(name, help="health and exposure findings (spec 11, section 2.2)")
            p.add_argument("--project", metavar="DIR", default=argparse.SUPPRESS,
                           help="project root")
            p.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                           help="print the JSON envelope on stdout")
            p.add_argument("--exposure", action="store_true", help="add the exposure audit")
            p.add_argument("--ci", action="store_true", help="exit 3 on an error finding")
            continue
        if name == "select":
            p = sub.add_parser(name, help="justified selection of tools (spec 11, section 2.1)")
            p.add_argument("--project", metavar="DIR", default=argparse.SUPPRESS,
                           help="project root")
            p.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                           help="print the JSON envelope on stdout")
            p.add_argument("--profile", metavar="FILE",
                           help="profile JSON (default: <project>/.peo/profile.json)")
            p.add_argument("--answers", metavar="-", help="answers as a JSON object on stdin")
            p.add_argument("--declared", metavar="FILE",
                           help="tracked declarations as JSON (output of inventory.declared)")
            continue
        if name == "questions":
            p = sub.add_parser(name, help="questions still to ask (spec 11, section 2.1)")
            p.add_argument("--project", metavar="DIR", default=argparse.SUPPRESS,
                           help="project root (also gives README.md for q.mission)")
            p.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                           help="print the JSON envelope on stdout")
            p.add_argument("--profile", metavar="FILE",
                           help="profile JSON (default: <project>/.peo/profile.json)")
            p.add_argument("--answers", metavar="-", help="answers as a JSON object on stdin")
            p.add_argument("--declared", metavar="FILE",
                           help="tracked declarations as JSON (output of inventory.declared)")
            continue
        if name == "catalog":
            p = sub.add_parser(name, help="validate a catalog (spec 11, section 2.4)")
            actions = p.add_subparsers(dest="catalog_command", metavar="ACTION")
            check = actions.add_parser("validate", help="validate a catalog folder")
            check.add_argument("path", nargs="?",
                               help="catalog folder (default: --catalog, else catalog/)")
            check.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                               help="print the JSON envelope on stdout")
            actions.add_parser("show", help="(not implemented yet, phase P1)").add_argument(
                "ref", nargs="?", help=argparse.SUPPRESS)
            continue
        p = sub.add_parser(name, help=f"(not implemented yet, phase {phase})")
        p.add_argument("rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return parser


def _oneline(text: str) -> str:
    """Control characters escaped as in JSON: a file name cannot break or fake a stderr line."""
    return json.dumps(text, ensure_ascii=False)[1:-1]


def _emit(args: argparse.Namespace, env: dict, human: str | None) -> None:
    """The envelope on stdout with --json, else the human text; one stderr line per message."""
    for w in env["warnings"]:
        where = _oneline(w.get("path") or w.get("ref") or "")
        print(f"{w['code']} {where}: {_oneline(w['message'])}", file=sys.stderr)
    for error in env["errors"]:
        print(f"{error['code']}: {_oneline(error['message'])}", file=sys.stderr)
    if args.json:
        print(json.dumps(env, sort_keys=True))
    elif env["ok"]:
        print(human)


def _project_root(project: str | None) -> Path | None:
    """--project as given if it is a directory; otherwise the git root of cwd, else cwd."""
    if project is not None:
        return Path(project) if Path(project).is_dir() else None
    done = runner.run([*runner.GIT, "rev-parse", "--show-toplevel"], Path.cwd())
    return Path(os.fsdecode(done.stdout.rstrip(b"\n"))) if done.returncode == 0 else Path.cwd()


def _write_profile(root: Path, profile: dict) -> Path:
    """Write .peo/profile.json atomically, with generated in UTC (spec 11, section 2.1)."""
    peo_dir = root / ".peo"
    if peo_dir.is_symlink():   # outside the root, a loop, or a directory Discovery does not skip
        raise OSError(f"{peo_dir} is a symbolic link")
    peo_dir.mkdir(exist_ok=True)
    generated = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    # ASCII: a file name that is not UTF-8 (lone surrogate) stays valid and lossless.
    text = json.dumps(profile | {"generated": generated}, sort_keys=True, indent=2) + "\n"
    target = peo_dir / "profile.json"
    tmp = peo_dir / f".profile.{os.getpid()}.{os.urandom(4).hex()}.tmp"
    # O_EXCL with mode 0666: the kernel applies the umask, which stays untouched.
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with open(fd, "wb") as f:
            f.write(text.encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    finally:
        # Ours only; gone after a successful replace, removed on any failure, Ctrl-C included.
        tmp.unlink(missing_ok=True)
    try:
        dir_fd = os.open(peo_dir, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:   # best effort: some file systems refuse it; the profile is already in place
        pass
    return target


def _summary(profile: dict, warnings: list[dict], written: Path | None) -> str:
    lines = [f"kind: {profile['kind']['value']}"]
    lines += [f"component {c['id']} ({c['path']}) runtime {c['runtime']['value']}"
              for c in profile["components"]]
    lines += [f"docs drift: {len(profile['docs_drift'])}", f"warnings: {len(warnings)}"]
    if written is not None:
        lines.append(f"written: {written}")
    return "\n".join(lines)


def discover_command(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    if root is None:
        error = {"code": "E_PROJECT_NOT_FOUND",
                 "message": f"project directory not found: {args.project}"}
        _emit(args, envelope("discover", False, errors=[error]), None)
        return EXIT_USAGE
    # Imported here: Discovery costs 30-60 ms, too much for peo gate and peo context (NF4).
    from peo.discovery import discover

    warnings: list[dict] = []
    # runner.run looked up at call time so tests can record the commands (A1.6).
    profile = discover(root, run=runner.run, which=which, warnings=warnings)
    written = None
    if args.write:
        try:
            written = _write_profile(root, profile)
        except OSError as exc:
            error = {"code": "E_WRITE_FAILED", "message": f"cannot write .peo/profile.json: {exc}"}
            _emit(args, envelope("discover", False, warnings=warnings, errors=[error]), None)
            return EXIT_ERROR
    _emit(args, envelope("discover", True, profile, warnings), _summary(profile, warnings, written))
    return EXIT_OK


def status_command(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    if root is None:
        error = {"code": "E_PROJECT_NOT_FOUND",
                 "message": f"project directory not found: {args.project}"}
        _emit(args, envelope("status", False, errors=[error]), None)
        return EXIT_ERROR
    from peo.inventory import default_managed
    from peo.status import render, status

    # The only place that reads the machine for status (research R5).
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    user_config = Path(config) if config else Path.home() / ".claude"
    try:
        data = status(Path(os.path.realpath(root)), exposure=args.exposure, run=runner.run,
                      user_config=user_config, managed=default_managed(), home=Path.home(),
                      platform=platform.system())
    except Exception as exc:  # noqa: BLE001 - reported in the envelope, exit 1 (spec 11 §1.3)
        error = {"code": "E_STATUS_FAILED", "message": f"status failed: {type(exc).__name__}"}
        _emit(args, envelope("status", False, errors=[error]), None)
        return EXIT_ERROR
    _emit(args, envelope("status", True, data), render(data))
    found = data["findings"] + data.get("exposure", {}).get("findings", [])
    failing = any(f["severity"] == "error" and f["status"] == "applied" for f in found)
    return EXIT_STATUS_FINDINGS if args.ci and failing else EXIT_OK


def catalog_command(args: argparse.Namespace) -> int:
    if args.catalog_command != "validate":
        return _not_implemented("catalog", args)
    command = "catalog validate"
    source = args.path or args.catalog or "catalog"
    if "://" in source:     # URL@ref: the network is forbidden outside adapters (spec 11, NF5)
        error = {"code": "E_USAGE",
                 "message": "a remote catalog is not supported yet; give a local folder"}
        _emit(args, envelope(command, False, errors=[error]), None)
        return EXIT_USAGE
    from peo.catalog import CatalogNotFound, validate

    try:
        report = validate(source)
    except CatalogNotFound as exc:
        error = {"code": "E_CATALOG_NOT_FOUND", "message": str(exc)}
        _emit(args, envelope(command, False, errors=[error]), None)
        return EXIT_USAGE

    def line(e) -> str:
        return f"{e.file}#{e.location}: {e.message}" if e.location else f"{e.file}: {e.message}"

    errors = [{"code": "E_CATALOG_INVALID", "message": line(e)} for e in report.errors]
    warnings = [{"code": w.code, "message": line(w)} for w in report.warnings]
    data = {"counts": report.counts, "root": report.root}
    c = report.counts
    summary = f"{c['entries']} entries, {c['capabilities']} capabilities, {c['rules']} rules: valid"
    _emit(args, envelope(command, not errors, data, warnings, errors), summary)
    return EXIT_ERROR if errors else EXIT_OK


MAX_JSON = 8 * 1024 * 1024


def _read_object(raw: bytes, what: str) -> dict:
    """A JSON object from bounded bytes; ValueError with a short message otherwise."""
    if len(raw) > MAX_JSON:
        raise ValueError(f"{what} larger than {MAX_JSON // (1024 * 1024)} MiB")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ValueError(f"{what} is not valid JSON") from None
    if not isinstance(value, dict):
        raise ValueError(f"{what} must be a JSON object")
    return value


def _read_file(path: Path, what: str) -> dict:
    try:
        with path.open("rb") as f:
            return _read_object(f.read(MAX_JSON + 1), what)
    except OSError:
        raise ValueError(f"{what} cannot be read: {path.name}") from None


def _check_lists(doc: dict, keys: tuple[str, ...], what: str) -> None:
    """Each key, when present, is a list of objects; ValueError otherwise (spec 11, 2.1)."""
    for key in keys:
        value = doc.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
            raise ValueError(f"{what}: {key} must be a list of objects")


def _check_profile(profile: dict) -> None:
    """13 section 8.1: a profile that breaks its schema never reaches the Selector (exit 2)."""
    from peo.validate import load_schema
    from peo.validate import validate as validate_schema
    errors = validate_schema(profile, load_schema("profile"))
    if errors:
        first = errors[0]
        raise ValueError(f"invalid profile at {first.path or '/'}: {first.message}"
                         + (f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""))


def select_command(args: argparse.Namespace) -> int:
    return _selection_command(args, "select")


def questions_command(args: argparse.Namespace) -> int:
    return _selection_command(args, "questions")


def _selection_command(args: argparse.Namespace, command: str) -> int:
    """`peo select` and `peo questions` read the same inputs (spec 11, section 2.1)."""

    def fail(code: str, message: str, exit_code: int, data: dict | None = None) -> int:
        error = {"code": code, "message": message}
        _emit(args, envelope(command, False, data, errors=[error]), None)
        return exit_code

    source = args.catalog or "catalog"
    if "://" in source:     # URL@ref: the network is forbidden outside adapters (spec 11, NF5)
        return fail("E_USAGE", "a remote catalog is not supported yet; give a local folder",
                    EXIT_USAGE)
    root = _project_root(args.project)
    if root is None:
        return fail("E_PROJECT_NOT_FOUND", f"project directory not found: {args.project}",
                    EXIT_USAGE)
    profile_path = Path(args.profile) if args.profile else root / ".peo" / "profile.json"
    if not profile_path.is_file():
        return fail("E_PROFILE_NOT_FOUND", f"profile not found: {profile_path.name}; "
                    "run 'peo discover --write' first", EXIT_USAGE)
    try:
        profile = _read_file(profile_path, "profile")
        declared = _read_file(Path(args.declared), "declarations") if args.declared else {}
        if args.answers not in (None, "-"):
            raise ValueError("--answers only reads standard input: use '-'")
        answers = _read_object(sys.stdin.read(MAX_JSON + 1).encode(), "answers") \
            if args.answers == "-" else {}
        _check_lists(profile, ("present_tools", "components"), "profile")
        _check_profile(profile)
        _check_lists(declared, ("plugins", "mcp_servers"), "declarations")
    except ValueError as exc:
        return fail("E_USAGE", str(exc), EXIT_USAGE)
    from peo import selector
    from peo.catalog import CatalogInvalid, CatalogNotFound, load

    try:
        catalog = load(source)
    except CatalogNotFound as exc:
        return fail("E_CATALOG_NOT_FOUND", str(exc), EXIT_USAGE)
    except CatalogInvalid as exc:
        errors = [{"code": "E_CATALOG_INVALID",
                   "message": f"{e.file}#{e.location}: {e.message}" if e.location
                   else f"{e.file}: {e.message}"} for e in exc.report.errors]
        _emit(args, envelope(command, False, errors=errors), None)
        return EXIT_ERROR
    from peo import questions
    try:
        questions.validate_answers(catalog.questions, answers, catalog.answers)
    except questions.AnswerError as exc:
        return fail(exc.code, str(exc), EXIT_USAGE)
    if command == "questions":
        data = questions.ask(catalog, profile, answers, declared, root)
        count = len(data["questions"])
        _emit(args, envelope(command, True, data), f"round {data['round']}: {count} question(s)")
        return EXIT_OK
    try:
        selection = selector.select(catalog, profile, answers, declared)
    except selector.BackboneConflict as exc:
        return fail(exc.code, str(exc), EXIT_SELECTION_IMPOSSIBLE)
    except selector.BackboneUnknown as exc:
        return fail(exc.code, str(exc), EXIT_USAGE)
    except selector.BackboneToolMissing as exc:
        return fail(exc.code, str(exc), EXIT_ERROR)
    except selector.TooManyCandidates as exc:
        return fail(exc.code, str(exc), EXIT_ERROR)
    if not selection["ok"]:
        hard = ", ".join(u["capability"] for u in selection["uncovered"] if u["strength"] == "hard")
        return fail("E_REQUIREMENT_UNCOVERED", f"hard requirement not covered: {hard}",
                    EXIT_SELECTION_IMPOSSIBLE, selection)
    summary = (f"{len(selection['selected'])} selected, {len(selection['reused'])} reused, "
               f"{len(selection['rejected'])} rejected, cost {selection['cost_total']}")
    _emit(args, envelope(command, True, selection), summary)
    return EXIT_OK


def _not_implemented(command: str, args: argparse.Namespace) -> int:
    message = f"'peo {command}' is specified but not implemented yet (phase {COMMANDS[command]})"
    error = {"code": "E_NOT_IMPLEMENTED", "message": message}
    _emit(args, envelope(command, False, errors=[error]), None)
    return EXIT_ERROR


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):   # file names that are not UTF-8 print escaped
            stream.reconfigure(errors="backslashreplace")
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help(sys.stderr)
        return EXIT_USAGE
    if args.command == "discover":
        return discover_command(args)
    if args.command == "status":
        return status_command(args)
    if args.command == "catalog":
        return catalog_command(args)
    if args.command == "select":
        return select_command(args)
    if args.command == "questions":
        return questions_command(args)
    return _not_implemented(args.command, args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
