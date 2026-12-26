"""A5.3 end to end: question, answer, selection (spec 13 section 8.1, step 1)."""

import io
import json

from jsonschema import Draft202012Validator

from peo import cli

from .conftest import CATALOG, GOLDEN, ROOT

SCHEMA = json.loads((ROOT / "docs/design/spec/schemas/selection.schema.json").read_text())
PROFILE = str(GOLDEN / "fx-conflict" / "profile.json")
DECLARED = str(GOLDEN / "fx-conflict" / "declared.json")


def run(capsys, monkeypatch, command, answers):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(answers)))
    code = cli.main(["--json", "--catalog", str(CATALOG), command, "--profile", PROFILE,
                     "--declared", DECLARED, "--answers", "-"])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_a5_3_from_the_conflict_to_a_selection(capsys, monkeypatch):
    code, _, err = run(capsys, monkeypatch, "select", {})
    assert code == 6 and "E_BACKBONE_CONFLICT" in err

    code, out, _ = run(capsys, monkeypatch, "questions", {})
    assert code == 0
    assert "q.backbone_conflict" in [q["id"] for q in json.loads(out)["data"]["questions"]]

    answer = {"q.backbone_conflict": "speckit-egm-mattpocock"}
    code, out, _ = run(capsys, monkeypatch, "select", answer)
    data = json.loads(out)["data"]
    assert code == 0 and list(Draft202012Validator(SCHEMA).iter_errors(data)) == []

    code, out, _ = run(capsys, monkeypatch, "questions", answer)
    assert "q.backbone_conflict" not in [q["id"] for q in json.loads(out)["data"]["questions"]]


def test_an_unknown_backbone_is_the_selectors_error_not_the_questionnaires(capsys, monkeypatch):
    code, _, err = run(capsys, monkeypatch, "select", {"q.backbone_conflict": "superpowers"})
    assert code == 2 and "E_BACKBONE_UNKNOWN" in err
    code, _, _ = run(capsys, monkeypatch, "questions", {"q.backbone_conflict": "superpowers"})
    assert code == 0
