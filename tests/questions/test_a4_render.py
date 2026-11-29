"""`render` (research D2, D3): gabarits, recommended option first, at most 4 options."""

from peo.catalog import Catalog
from peo.questions import render

CATALOG = Catalog(capabilities={}, rules=(), entries={}, questions=(),
                  reads=frozenset({"profile.signals.auth.value"}))

PROFILE = {"signals": {"auth": {"value": True, "confidence": "likely", "evidence": "x"}},
           "docs_drift": [{"rule": "D3"}, {"rule": "D1"}, {"rule": "D1"}]}


def question(**changes):
    base = {"id": "q.t", "round": 1, "kind": "choice", "feeds": ["answers['q.t']"], "ask_if": "true",
            "text": "Docs ({drift_summary}); {likely_fields}; {other}.",
            "options": [{"value": "a", "label": "A", "detail": "d {nothing}"},
                        {"value": "b", "label": "B", "recommend_if": "true"}]}
    return base | changes


def test_templates_are_resolved_from_the_profile():
    out = render(question(), PROFILE, {}, CATALOG)
    assert out["text"] == "Docs (D1x2, D3x1); signals.auth; unknown."


def test_a_template_without_value_stays_readable():
    out = render(question(text="{drift_summary}/{likely_fields}"), {}, {}, CATALOG)
    assert out["text"] == "unknown/unknown"
    assert {o["value"]: o.get("detail") for o in out["options"]}["a"] == "d unknown"


def test_the_recommended_option_comes_first_and_only_it_is_flagged():
    out = render(question(), PROFILE, {})
    assert [(o["value"], o["recommended"]) for o in out["options"]] == [("b", True), ("a", False)]


def test_the_options_are_cut_at_four():
    options = [{"value": str(i), "label": str(i)} for i in range(6)]
    assert len(render(question(options=options), PROFILE, {})["options"]) == 4


def test_the_output_has_the_documented_keys():
    out = render(question(), PROFILE, {})
    assert set(out) == {"id", "round", "kind", "text", "feeds", "options"}
    assert set(out["options"][0]) <= {"value", "label", "detail", "recommended"}
