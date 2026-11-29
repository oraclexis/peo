"""A4.2 round 2 and the mission question (research D9)."""

from peo.questions import ask

NONE = {"plugins": [], "mcp_servers": []}
ROUND_ONE = {"q.confirm_profile": "confirmed", "q.docs_drift": "fix"}


def test_a4_2_round_two_is_the_mission(real_catalog, split_stack, tmp_path):
    out = ask(real_catalog, split_stack, ROUND_ONE, NONE, tmp_path)
    assert out["round"] == 2 and [q["id"] for q in out["questions"]] == ["q.mission"]
    assert out["questions"][0]["kind"] == "text" and out["questions"][0]["options"] == []


def test_the_recommendation_is_the_readme_intro(real_catalog, split_stack, tmp_path):
    (tmp_path / "README.md").write_text("# Demo\n\nA small tool\nfor teams.\n\nMore.\n")
    question = ask(real_catalog, split_stack, ROUND_ONE, NONE, tmp_path)["questions"][0]
    assert question["recommendation"] == "A small tool for teams."
    assert str(tmp_path) not in str(question)


def test_without_a_readme_there_is_no_recommendation_and_no_error(real_catalog, split_stack,
                                                                  tmp_path):
    question = ask(real_catalog, split_stack, ROUND_ONE, NONE, tmp_path)["questions"][0]
    assert "recommendation" not in question
    assert "recommendation" not in ask(real_catalog, split_stack, ROUND_ONE, NONE,
                                       None)["questions"][0]


def test_everything_answered_means_no_question(real_catalog, split_stack, tmp_path):
    out = ask(real_catalog, split_stack, {**ROUND_ONE, "q.mission": "A tool."}, NONE, tmp_path)
    assert out == {"round": 0, "questions": [], "defaulted": [], "open": [], "inputs": out["inputs"]}


def test_an_answered_mission_is_not_asked_again(real_catalog, split_stack, tmp_path):
    out = ask(real_catalog, split_stack, {"q.mission": "Mine."}, NONE, tmp_path)
    assert "q.mission" not in [q["id"] for q in out["questions"]]


def test_round_two_waits_for_round_one(real_catalog, split_stack, tmp_path):
    out = ask(real_catalog, split_stack, {"q.confirm_profile": "confirmed"}, NONE, tmp_path)
    assert out["round"] == 1 and [q["id"] for q in out["questions"]] == ["q.docs_drift"]


def test_data_round_is_the_bank_round_even_when_round_one_is_empty(real_catalog, tmp_path):
    out = ask(real_catalog, {"docs_drift": []}, {}, NONE, tmp_path)
    assert [q["id"] for q in out["questions"]] == ["q.mission"]
    assert out["round"] == 2 == out["questions"][0]["round"]
