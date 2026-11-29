"""`peo questions` (contract in specs/012-questionnaire/contracts/questions.md)."""

import io
import json
import shutil

from jsonschema import Draft202012Validator

from peo import cli
from peo.validate import load_schema
from peo.validate import validate as validate_schema

from .conftest import CATALOG, GOLDEN, ROOT

SCHEMA = json.loads((ROOT / "docs/design/spec/schemas/questions.schema.json").read_text())
PROFILE = str(GOLDEN / "fx-split-stack" / "profile.json")


def run(capsys, monkeypatch, *argv, stdin=""):
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def base(*extra):
    return ("--json", "--catalog", str(CATALOG), "questions", "--profile", PROFILE, *extra)


def test_round_one_is_a_valid_envelope(capsys, monkeypatch):
    code, out, err = run(capsys, monkeypatch, *base())
    env = json.loads(out)
    assert code == 0 and env["command"] == "questions" and env["ok"] is True and err == ""
    assert [q["id"] for q in env["data"]["questions"]] == ["q.confirm_profile", "q.docs_drift"]
    assert list(Draft202012Validator(SCHEMA).iter_errors(env["data"])) == []
    assert validate_schema(env["data"], load_schema("questions")) == []
    assert out.strip() == json.dumps(env, sort_keys=True) and str(ROOT) not in out


def test_two_runs_give_the_same_bytes(capsys, monkeypatch):
    assert run(capsys, monkeypatch, *base()) == run(capsys, monkeypatch, *base())


def test_a_missing_profile_exits_2(capsys, monkeypatch, tmp_path):
    code, _, err = run(capsys, monkeypatch, "--json", "--catalog", str(CATALOG), "questions",
                       "--project", str(tmp_path))
    assert code == 2 and "E_PROFILE_NOT_FOUND" in err


def test_a_remote_catalog_exits_2(capsys, monkeypatch):
    code, _, err = run(capsys, monkeypatch, "--json", "--catalog", "https://x/y@main", "questions",
                       "--profile", PROFILE)
    assert code == 2 and "E_USAGE" in err


def test_an_invalid_catalog_exits_1(capsys, monkeypatch, tmp_path):
    bad = tmp_path / "catalog"
    shutil.copytree(CATALOG, bad)
    (bad / "questions.toml").write_text('[[questions]]\nid = "q.x"\n')
    code, _, err = run(capsys, monkeypatch, "--json", "--catalog", str(bad), "questions",
                       "--profile", PROFILE)
    assert code == 1 and "E_CATALOG_INVALID" in err


def test_fx_conflict_with_declarations_asks_the_backbone_question(capsys, monkeypatch):
    argv = ("--json", "--catalog", str(CATALOG), "questions", "--profile",
            str(GOLDEN / "fx-conflict" / "profile.json"), "--declared",
            str(GOLDEN / "fx-conflict" / "declared.json"))
    code, out, _ = run(capsys, monkeypatch, *argv)
    assert code == 0
    assert "q.backbone_conflict" in [q["id"] for q in json.loads(out)["data"]["questions"]]
