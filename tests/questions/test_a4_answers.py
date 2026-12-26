"""Answer validation (research D7, spec 13 section 7.1)."""

import pytest

from peo.questions import AnswerError, validate_answers

BANK = (
    {"id": "q.c", "kind": "confirm", "options": []},
    {"id": "q.o", "kind": "choice", "options": [{"value": "a"}, {"value": "b"}]},
    {"id": "q.backbone_conflict", "kind": "choice", "options": [{"value": "x"}]},
    {"id": "q.t", "kind": "text", "options": []},
)
FP = "0" * 64


@pytest.mark.parametrize("answers", [
    {}, {"q.c": True}, {"q.c": False}, {"q.o": "a"}, {"q.t": "ok"}, {"q.t": "line\nbreak"},
    {"q.backbone_conflict": "anything-the-selector-decides"}, {"q.t": "x" * 2000},
    {"_inputs": {"q.t": FP}}, {"q.t": "a", "_inputs": {}},
])
def test_valid_answers_are_accepted(answers):
    validate_answers(BANK, answers)


@pytest.mark.parametrize("answers", [
    {"q.unknown": "x"}, {"q.c": "yes"}, {"q.c": 1}, {"q.o": "z"}, {"q.o": True}, {"q.t": ""},
    {"q.t": "x" * 2001}, {"q.t": "a\x00b"}, {"q.t": "a‮b"}, {"q.t": 5},
    {"q.backbone_conflict": ""}, {"q.backbone_conflict": True},
    {"_inputs": "x"}, {"_inputs": {"q.t": "short"}}, {"_inputs": {"q.t": 1}},
])
def test_invalid_answers_name_the_identifier_and_never_the_value(answers):
    with pytest.raises(AnswerError) as raised:
        validate_answers(BANK, answers)
    assert raised.value.code == "E_USAGE"
    for value in answers.values():
        if isinstance(value, str) and len(value) > 3:
            assert value not in str(raised.value)


def test_the_identifier_in_the_message_is_cut_and_escaped():
    with pytest.raises(AnswerError) as raised:
        validate_answers(BANK, {"q.\x1b" + "z" * 200: "v"})
    assert len(str(raised.value)) < 200 and "\x1b" not in str(raised.value)


def test_an_answer_to_a_question_not_asked_yet_is_accepted(real_catalog):
    validate_answers(real_catalog.questions, {"q.mission": "Early."})


def test_a_known_answer_the_bank_does_not_carry_yet_is_checked_as_boolean_or_text():
    validate_answers(BANK, {"q.refactoring": True}, {"q.refactoring"})
    validate_answers(BANK, {"q.refactoring": "yes"}, {"q.refactoring"})
    with pytest.raises(AnswerError):
        validate_answers(BANK, {"q.refactoring": 3}, {"q.refactoring"})
    with pytest.raises(AnswerError):
        validate_answers(BANK, {"q.refactoring": True})


def test_an_inputs_key_that_is_not_a_question_is_rejected():
    with pytest.raises(AnswerError) as raised:
        validate_answers(BANK, {"_inputs": {"q.nope": FP}})
    assert raised.value.code == "E_USAGE" and "q.nope" not in str(raised.value)
    validate_answers(BANK, {"_inputs": {"q.t": FP}})


@pytest.mark.parametrize("value", ["x\u202e", "a\nb", "a\x1b", "y" * 201])
def test_the_backbone_answer_is_clean_text_on_one_line(value):
    with pytest.raises(AnswerError):
        validate_answers(BANK, {"q.backbone_conflict": value})
