"""Questionnaire (spec 13 section 7, F4). Standard library only; no I/O except the README.

Not imported by gate.py or context.py. `ask` picks the questions of the current round, `render`
resolves their texts, `validate_answers` checks the answers that `peo questions` and `peo select`
share. The caller (cli.py) reads the profile, the catalog and the answers.
"""

import hashlib
import json
import os
import re
import stat
import unicodedata
from pathlib import Path

from peo import expr, selector
from peo.catalog import BIDI_CONTROLS, Catalog

MAX_TEXT = 2000
MAX_INTRO = 300
MAX_README = 64 * 1024
MAX_QUESTIONS = 4
MAX_OPTIONS = 4
MAX_ROUNDS = 4
SCOPE = ("q.confirm_profile", "q.backbone_conflict", "q.docs_drift", "q.mission")
RESERVED = "_inputs"
TEMPLATE = re.compile(r"\{([a-z_]+)\}")
FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")
MAX_LIKELY = 10
MAX_PATH = 80


class AnswerError(Exception):
    """An answer the bank does not accept; names the question, never the value (exit code 2)."""

    code = "E_USAGE"

    def __init__(self, qid: str, reason: str):
        super().__init__(f"answer {qid!r}: {reason}")
        self.qid = qid


def clean_text(value: object, limit: int) -> str:
    """`value` without control or bidirectional characters (newlines stay), cut at `limit`."""
    if not isinstance(value, str):
        return ""
    kept = "".join(c for c in value if (c == "\n" or unicodedata.category(c) != "Cc")
                   and ord(c) not in BIDI_CONTROLS)
    return kept[:limit]


def _read_regular(path: Path) -> bytes | None:
    """Up to MAX_README bytes of a regular file, never following a link (no TOCTOU)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        with os.fdopen(fd, "rb", closefd=False) as f:
            return f.read(MAX_README)
    except OSError:
        return None
    finally:
        os.close(fd)


def readme_intro(project_dir: str | Path | None) -> str | None:
    """First paragraph of text of `<project>/README.md`, MAX_INTRO characters at most (D9)."""
    if project_dir is None:
        return None
    raw = _read_regular(Path(project_dir) / "README.md")
    if raw is None:
        return None
    paragraph: list[str] = []
    fence = comment = front = False
    lines = raw.decode("utf-8", errors="replace").replace("\t", " ").splitlines()
    if lines and lines[0].strip() == "---":
        front = True
        lines = lines[1:]
    for index, line in enumerate(lines):
        text = clean_text(line, MAX_README).strip()
        if front:
            front = text != "---"
            continue
        if comment:
            comment = "-->" not in text
            continue
        if fence:
            fence = not text.startswith("```")
            continue
        if not text:
            if paragraph:
                break
            continue
        if text.startswith("```"):
            fence = True
            continue
        if text.startswith("<!--"):
            comment = "-->" not in text
            continue
        following = lines[index + 1].strip() if index + 1 < len(lines) else ""
        if following and set(following) <= {"="} | {"-"} and len(following) >= 3 \
                and not paragraph:
            continue                                  # setext title: its underline follows
        if set(text) <= {"=", "-"}:
            continue                                  # the underline itself
        if text.startswith("#"):
            if paragraph:
                break
            continue
        if not paragraph and text.startswith(("[![", "![", "<")):
            continue
        paragraph.append(text)
    intro = " ".join(paragraph).strip()
    return intro[:MAX_INTRO] or None


def _decision_fields(node: object, path: tuple[str, ...] = ()):
    """(path, confidence) of each object that carries a `value` (spec 12, section 8)."""
    if isinstance(node, dict):
        if "value" in node and "confidence" in node:
            yield path, node["confidence"]
        for key, child in node.items():
            yield from _decision_fields(child, (*path, str(key)))
    elif isinstance(node, list):
        for child in node:
            yield from _decision_fields(child, path)


def _read_prefix(read: str) -> tuple[str, ...]:
    parts = read.split(".")[1:]                      # drop `profile`
    while parts and parts[-1] in ("value", "confidence"):
        parts.pop()
    return tuple(re.sub(r"\[.*$", "", p) for p in parts)


def likely_fields(catalog: Catalog, profile: dict) -> list[str]:
    """Dotted paths of the likely decision fields that a catalog expression reads (D1)."""
    prefixes = {p for p in map(_read_prefix, catalog.reads) if p}      # `profile` alone: skip
    found = {path for path, confidence in _decision_fields(profile)
             if confidence == "likely" and any(path[:len(p)] == p for p in prefixes)}
    shown = (clean_text(".".join(path), MAX_PATH).replace("\n", " ") for path in found)
    return sorted(shown)


def likely_influences(catalog: Catalog, profile: dict) -> bool:
    return bool(likely_fields(catalog, profile))


def _drift_summary(profile: dict) -> str | None:
    counts: dict[str, int] = {}
    for item in profile.get("docs_drift") or []:
        if isinstance(item, dict) and isinstance(item.get("rule"), str):
            counts[item["rule"]] = counts.get(item["rule"], 0) + 1
    return ", ".join(f"{rule}x{n}" for rule, n in sorted(counts.items())) or None


def _context(profile: dict, answers: dict) -> dict:
    return {"profile": profile, "answers": answers, "selection": {"selected": [], "covered": []}}


def _holds(text: object, ctx: dict) -> bool:
    if not isinstance(text, str):
        return False
    try:
        return expr.evaluate(expr.parse(text), ctx) is True
    except expr.ExprError:
        return False


def _fill(text: str, values: dict[str, str | None]) -> str:
    return TEMPLATE.sub(lambda m: values.get(m.group(1)) or "unknown", text)


def render(question: dict, profile: dict, answers: dict, catalog: Catalog | None = None) -> dict:
    """A question as `peo questions` shows it: templates resolved, recommended option first."""
    ctx = _context(profile, answers)
    values = {"drift_summary": _drift_summary(profile),
              "likely_fields": ", ".join(likely_fields(catalog, profile)[:MAX_LIKELY])
              if catalog is not None else None}
    options = []
    for option in question.get("options", []):
        item = {"value": str(option["value"]), "label": str(option["label"]),
                "recommended": _holds(option.get("recommend_if"), ctx)}
        if option.get("detail"):
            item["detail"] = _fill(str(option["detail"]), values)
        options.append(item)
    options.sort(key=lambda o: not o["recommended"])         # stable: the bank order otherwise
    return {"id": question["id"], "round": question["round"], "kind": question["kind"],
            "text": _fill(str(question["text"]), values), "feeds": list(question["feeds"]),
            "options": options[:MAX_OPTIONS]}


def _applicable(question: dict, catalog: Catalog, profile: dict, declared: dict, ctx: dict) -> bool:
    """The "asked if" of 13 section 7.2; two conditions need more than the profile (D1, D4)."""
    qid = question["id"]
    if qid == "q.confirm_profile":
        return likely_influences(catalog, profile)
    if qid == "q.backbone_conflict":
        return bool(selector.declared_backbones(catalog, declared, profile))
    return "ask_if" not in question or _holds(question["ask_if"], ctx)


def _fingerprint(question: dict, rendered: dict, ctx: dict, extra: object) -> str:
    """`sha256` of what the question shows and of the profile values its condition reads (D5)."""
    values: dict[str, object] = {}
    if isinstance(question.get("ask_if"), str):
        try:
            for path in sorted(expr.reads(expr.parse(question["ask_if"]))):
                values[path] = expr.evaluate(expr.parse(path), ctx)
        except expr.ExprError:
            pass
    shown = {"text": rendered["text"], "options": [(o["value"], o["label"], o.get("detail"))
                                                   for o in rendered["options"]]}
    blob = json.dumps({"shown": shown, "reads": values, "extra": extra}, sort_keys=True,
                      default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def _extra(question: dict, catalog: Catalog, profile: dict, declared: dict) -> object:
    if question["id"] == "q.confirm_profile":
        return likely_fields(catalog, profile)
    if question["id"] == "q.backbone_conflict":
        return selector.declared_backbones(catalog, declared, profile)
    return None


def _turns(questions: list[dict]) -> list[list[dict]]:
    """Rounds of the bank, cut into turns of at most MAX_QUESTIONS (13 section 7.3)."""
    turns: list[list[dict]] = []
    for rnd in sorted({q["round"] for q in questions}):
        same = [q for q in questions if q["round"] == rnd]
        turns += [same[i:i + MAX_QUESTIONS] for i in range(0, len(same), MAX_QUESTIONS)]
    return turns


def _revisit(shown: dict, previous: object) -> None:
    """A question that comes back keeps the old answer as its recommended value."""
    shown["previous"] = previous
    if shown["kind"] == "text" and isinstance(previous, str):
        shown["recommendation"] = previous
    for option in shown["options"]:
        option["recommended"] = option["value"] == previous
    shown["options"].sort(key=lambda o: not o["recommended"])


def _default(shown: dict) -> object | None:
    for option in shown["options"]:
        if option["recommended"]:
            return option["value"]
    return shown.get("recommendation")


def ask(catalog: Catalog, profile: dict, answers: dict, declared: dict,
        project_dir: str | Path | None, scope: tuple[str, ...] | None = SCOPE) -> dict:
    """The questions to ask now: `{round, questions, defaulted, open, inputs}` (13 section 7.3)."""
    validate_answers(catalog.questions, answers, catalog.answers)
    ctx = _context(profile, answers)
    bank = [q for q in catalog.questions if scope is None or q["id"] in scope]
    live = [q for q in bank if _applicable(q, catalog, profile, declared, ctx)]
    intro = readme_intro(project_dir) if any(q["kind"] == "text" for q in live) else None
    shown: dict[str, dict] = {}
    inputs: dict[str, str] = {}
    for q in live:
        shown[q["id"]] = render(q, profile, answers, catalog)
        extra = _extra(q, catalog, profile, declared)
        inputs[q["id"]] = _fingerprint(q, shown[q["id"]], ctx, extra)
        if q["kind"] == "text" and intro:
            shown[q["id"]]["recommendation"] = intro
    known = answers.get(RESERVED, {})
    stale = {i for i in inputs if i in answers and i in known and known[i] != inputs[i]}
    for qid in stale:
        _revisit(shown[qid], answers[qid])
    pending = {q["id"] for q in live if q["id"] not in answers or q["id"] in stale}
    turns = _turns(live)
    result = {"round": 0, "questions": [], "defaulted": [], "open": [], "inputs": inputs}
    for number, turn in enumerate(turns, start=1):
        todo = [q["id"] for q in turn if q["id"] in pending]
        if not todo:
            continue
        if number <= MAX_ROUNDS and turn[0]["round"] <= MAX_ROUNDS:
            if not result["questions"] and result["round"] == 0:
                result["round"] = turn[0]["round"]
                result["questions"] = [shown[i] for i in todo]
            continue
        for qid in todo:                        # after the fourth round: no more questions
            value = _default(shown[qid])
            if value is None:
                result["open"].append(qid)
            else:
                result["defaulted"].append({"id": qid, "value": value})
    return result


def _name(qid: object) -> str:
    return json.dumps(str(qid)[:80])[1:-1]            # escaped: a key cannot fake a message line


def validate_answers(bank, answers: dict, read: frozenset[str] | set[str] = frozenset()) -> None:
    """Raise AnswerError unless every answer fits the bank (research D7); never echoes a value.

    `read` holds the answer ids that catalog expressions read: a question of 13 section 7.2 that
    the bank does not carry yet is still a known identifier, checked as a boolean or a text.
    """
    by_id = {q["id"]: q for q in bank}
    for key, value in answers.items():
        if key == RESERVED:
            if not (isinstance(value, dict) and all(
                    k in by_id and isinstance(v, str) and FINGERPRINT.match(v)
                    for k, v in value.items())):
                raise AnswerError(RESERVED, "must map question identifiers to fingerprints")
            continue
        question = by_id.get(key)
        if question is None and key not in read:
            raise AnswerError(_name(key), "not a question of the catalog")
        kind = question["kind"] if question else ("confirm" if isinstance(value, bool) else "text")
        if kind == "confirm":
            ok = isinstance(value, bool)
        elif kind == "text":
            ok = (isinstance(value, str) and 0 < len(value) <= MAX_TEXT
                  and clean_text(value, MAX_TEXT + 1) == value)
        elif key == "q.backbone_conflict":      # the Selector decides which backbone exists
            ok = (isinstance(value, str) and 0 < len(value) <= 200 and "\n" not in value
                  and clean_text(value, 201) == value)
        else:
            ok = isinstance(value, str) and value in [str(o["value"]) for o in question["options"]]
        if not ok:
            raise AnswerError(_name(key), f"not a valid {kind} answer")
