"""Same input, same bytes; schema verdicts agree; nothing from outside leaks (NF14)."""

import json
import re
import time

from jsonschema import Draft202012Validator

from peo.questions import ask
from peo.validate import load_schema
from peo.validate import validate as validate_schema

from .conftest import ROOT

SCHEMA = json.loads((ROOT / "docs/design/spec/schemas/questions.schema.json").read_text())
NONE = {"plugins": [], "mcp_servers": []}


def test_two_runs_give_the_same_bytes_and_the_schema_agrees(real_catalog, split_stack, tmp_path):
    (tmp_path / "README.md").write_text("# T\n\nIntro.\n")
    a = ask(real_catalog, split_stack, {"q.confirm_profile": "confirmed", "q.docs_drift": "fix"},
            NONE, tmp_path)
    b = ask(real_catalog, split_stack, {"q.confirm_profile": "confirmed", "q.docs_drift": "fix"},
            NONE, tmp_path)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert list(Draft202012Validator(SCHEMA).iter_errors(a)) == []        # A2.6
    assert validate_schema(a, load_schema("questions")) == []


def test_the_output_has_no_absolute_path_date_or_stray_file_content(real_catalog, split_stack,
                                                                    tmp_path):
    decoy = "fixture-not-a-secret-q4"
    (tmp_path / "README.md").write_text(f"# T\n\nIntro.\n\n{decoy}\n")
    (tmp_path / ".env").write_text(f"KEY={decoy}\n")
    out = json.dumps(ask(real_catalog, {**split_stack}, {"q.confirm_profile": "confirmed",
                                                         "q.docs_drift": "fix"}, NONE, tmp_path))
    assert decoy not in out and str(tmp_path) not in out
    assert not re.search(r"\d{4}-\d{2}-\d{2}", out)


def test_it_is_fast_on_fx_split_stack(real_catalog, split_stack):
    start = time.perf_counter()
    ask(real_catalog, split_stack, {}, NONE, None)
    assert time.perf_counter() - start < 1
