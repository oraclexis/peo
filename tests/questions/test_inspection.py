"""FR-014: standard library and PEO modules only; no process, no network, no dynamic code."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "peo"
ALLOWED = {"hashlib", "json", "os", "re", "stat", "unicodedata", "pathlib", "peo"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}


def modules(tree):
    found = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)
             for a in n.names}
    return found | {n.module.split(".")[0] for n in ast.walk(tree)
                    if isinstance(n, ast.ImportFrom) and n.module}


def test_questions_imports_only_the_standard_library_and_peo():
    tree = ast.parse((SRC / "questions.py").read_text())
    assert modules(tree) <= ALLOWED
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name)}
    assert not calls & FORBIDDEN_CALLS
    assert "shell=True" not in (SRC / "questions.py").read_text()


@pytest.mark.parametrize("name", ["gate.py", "context.py"])
def test_the_hooks_do_not_import_the_questionnaire(name):
    path = SRC / name
    if not path.exists():
        pytest.skip(f"{name} is not written yet")
    assert "questions" not in path.read_text()
