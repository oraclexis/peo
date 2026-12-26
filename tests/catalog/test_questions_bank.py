"""The question bank of R4c (spec 13 section 7.2): the four questions of rounds 1 and 2."""

from datetime import date
from pathlib import Path

from peo.catalog import load, validate

ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2026, 11, 29)
BANK = [("q.confirm_profile", 1, "choice"), ("q.backbone_conflict", 1, "choice"),
        ("q.docs_drift", 1, "choice"), ("q.mission", 2, "text")]


def test_the_real_catalog_with_its_bank_validates():
    report = validate(ROOT / "catalog", today=TODAY)
    assert report.errors == [] and report.counts["questions"] == 4


def test_the_bank_has_the_four_questions_in_order():
    questions = load(ROOT / "catalog", today=TODAY).questions
    assert [(q["id"], q["round"], q["kind"]) for q in questions] == BANK


def test_options_are_at_most_four_with_the_recommended_one_first():
    for q in load(ROOT / "catalog", today=TODAY).questions:
        options = q.get("options", [])
        assert len(options) <= 4
        flagged = [i for i, o in enumerate(options) if o.get("recommend_if") == "true"]
        assert flagged in ([], [0]), q["id"]
        assert all(o["label"].isascii() for o in options) and q["text"].isascii()


def test_confirm_profile_has_the_two_options_confirmed_then_review():
    q = load(ROOT / "catalog", today=TODAY).questions[0]
    assert [o["value"] for o in q["options"]] == ["confirmed", "review"]


def test_the_backbone_question_has_no_condition_of_its_own():
    q = load(ROOT / "catalog", today=TODAY).questions[1]
    assert q["ask_if"] == "true" and q["feeds"] == ["backbone.id"]
