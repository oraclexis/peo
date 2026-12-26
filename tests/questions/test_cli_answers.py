"""The same answers, the same validation, for `peo questions` and `peo select`."""

import io
import json

import pytest

from peo import cli

from .conftest import CATALOG, GOLDEN


def run(capsys, monkeypatch, command, stdin, *extra, profile="fx-split-stack"):
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    argv = ["--json", "--catalog", str(CATALOG), command, "--profile",
            str(GOLDEN / profile / "profile.json"), "--answers", "-", *extra]
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.mark.parametrize("command", ["questions", "select"])
@pytest.mark.parametrize("answers", [
    '{"q.unknown": "x"}', '{"q.confirm_profile": "nope"}', '{"q.mission": ""}',
    '{"q.mission": "a\\u0007b"}', '{"q.docs_drift": true}', '{"_inputs": []}'])
def test_an_invalid_answer_exits_2_without_the_value(capsys, monkeypatch, command, answers):
    code, out, err = run(capsys, monkeypatch, command, answers)
    assert code == 2 and "E_USAGE" in err and out.strip().startswith("{")
    assert "nope" not in err


@pytest.mark.parametrize("command", ["questions", "select"])
def test_the_same_valid_answers_pass_both_commands(capsys, monkeypatch, command):
    answers = json.dumps({"q.confirm_profile": "confirmed", "q.docs_drift": "fix",
                          "q.mission": "A tool."})
    assert run(capsys, monkeypatch, command, answers)[0] == 0
