"""A4.4: previous answers are kept, only questions whose input changed come back (research D5)."""

import copy

from peo.questions import ask

NONE = {"plugins": [], "mcp_servers": []}
ANSWERS = {"q.confirm_profile": "confirmed", "q.docs_drift": "ignore", "q.mission": "Mine."}


def inputs_of(catalog, profile):
    return ask(catalog, profile, {}, NONE, None)["inputs"]


def test_every_asked_question_has_a_fingerprint(real_catalog, split_stack):
    out = ask(real_catalog, split_stack, {}, NONE, None)
    assert set(out["inputs"]) >= {"q.confirm_profile", "q.docs_drift", "q.mission"}
    assert all(len(v) == 64 for v in out["inputs"].values())


def test_unchanged_inputs_keep_every_answer(real_catalog, split_stack):
    answers = {**ANSWERS, "_inputs": inputs_of(real_catalog, split_stack)}
    out = ask(real_catalog, split_stack, answers, NONE, None)
    assert out["questions"] == [] and out["round"] == 0


def test_a_changed_profile_brings_back_only_the_affected_question(real_catalog, split_stack):
    answers = {**ANSWERS, "_inputs": inputs_of(real_catalog, split_stack)}
    changed = copy.deepcopy(split_stack)
    changed["docs_drift"] = changed["docs_drift"][:1]
    out = ask(real_catalog, changed, answers, NONE, None)
    assert [q["id"] for q in out["questions"]] == ["q.docs_drift"]
    question = out["questions"][0]
    assert question["previous"] == "ignore"
    assert [o["value"] for o in question["options"] if o["recommended"]] == ["ignore"]
    assert question["options"][0]["value"] == "ignore"


def test_without_inputs_no_answer_is_stale(real_catalog, split_stack):
    changed = copy.deepcopy(split_stack)
    changed["docs_drift"] = []
    out = ask(real_catalog, changed, dict(ANSWERS), NONE, None)
    assert out["questions"] == []


def test_a_stale_text_answer_comes_back_as_the_recommendation(real_catalog, split_stack, tmp_path):
    answers = {**ANSWERS, "_inputs": {**inputs_of(real_catalog, split_stack),
                                      "q.mission": "f" * 64}}
    out = ask(real_catalog, split_stack, answers, NONE, tmp_path)
    question = out["questions"][0]
    assert question["id"] == "q.mission" and question["recommendation"] == "Mine."
    assert question["previous"] == "Mine."
