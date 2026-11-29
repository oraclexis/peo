"""A4.3: at most 4 questions per round and 4 options per question; overflow and defaults."""

from hypothesis import HealthCheck, given, settings

from peo.catalog import Catalog
from peo.questions import MAX_OPTIONS, MAX_QUESTIONS, MAX_ROUNDS, ask

from .strategies import banks

CONFIG = settings(max_examples=60, deadline=None, suppress_health_check=list(HealthCheck))
NONE = {"plugins": [], "mcp_servers": []}


def run(catalog, answers=None):
    return ask(catalog, {}, answers or {}, NONE, None, scope=None)


@CONFIG
@given(banks())
def test_a4_3_caps_on_any_generated_bank(catalog):
    out = run(catalog)
    assert len(out["questions"]) <= MAX_QUESTIONS and out["round"] <= MAX_ROUNDS
    for question in out["questions"]:
        assert len(question["options"]) <= MAX_OPTIONS
        flagged = [o["recommended"] for o in question["options"]]
        assert flagged == sorted(flagged, reverse=True)       # recommended first
    ids = [q["id"] for q in out["questions"]] + [d["id"] for d in out["defaulted"]] + out["open"]
    assert len(ids) == len(set(ids))


def bank(count, rnd=1, kind="text"):
    return Catalog(capabilities={}, rules=(), entries={}, questions=tuple(
        {"id": f"q.s{i}", "round": rnd, "kind": kind, "feeds": ["project.mission"], "ask_if": "true",
         "text": f"Q{i}", "options": []} for i in range(count)))


def test_six_questions_in_one_round_make_four_then_two():
    catalog = bank(6)
    first = run(catalog)
    assert first["round"] == 1 and [q["id"] for q in first["questions"]] == [f"q.s{i}" for i in range(4)]
    answered = {q["id"]: "x" for q in first["questions"]}
    second = run(catalog, answered)
    assert second["round"] == 2 and [q["id"] for q in second["questions"]] == ["q.s4", "q.s5"]


def test_questions_past_the_fourth_round_take_their_recommended_value():
    questions = tuple({"id": f"q.s{i}", "round": 1, "kind": "choice", "feeds": ["project.mission"],
                       "ask_if": "true", "text": f"Q{i}",
                       "options": [{"value": "a", "label": "A"},
                                   {"value": "b", "label": "B", "recommend_if": "true"}]}
                      for i in range(18)) + ({"id": "q.free", "round": 1, "kind": "text",
                                              "feeds": ["project.mission"], "ask_if": "true",
                                              "text": "Free?", "options": []},)
    catalog = Catalog(capabilities={}, rules=(), entries={}, questions=questions)
    answered = {f"q.s{i}": "a" for i in range(16)}                 # rounds 1 to 4 are answered
    out = run(catalog, answered)
    assert out["questions"] == [] and out["round"] == 0
    assert out["defaulted"] == [{"id": "q.s16", "value": "b"}, {"id": "q.s17", "value": "b"}]
    assert out["open"] == ["q.free"]                    # no recommended value: nothing invented
