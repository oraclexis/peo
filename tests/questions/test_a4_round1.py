"""A4.1, A4.2 round 1 and the backbone question (spec 13 section 7.2)."""

import copy

from peo.catalog import Catalog
from peo.questions import SCOPE, ask, likely_fields

from .conftest import golden

NONE = {"plugins": [], "mcp_servers": []}


def ids(out: dict) -> list[str]:
    return [q["id"] for q in out["questions"]]


def test_a4_2_round_one_of_fx_split_stack(real_catalog, split_stack):
    out = ask(real_catalog, split_stack, {}, NONE, None)
    assert out["round"] == 1 and ids(out) == ["q.confirm_profile", "q.docs_drift"]
    assert out["defaulted"] == [] and out["open"] == []


def test_a4_2_there_is_no_backbone_question_on_fx_split_stack(real_catalog, split_stack):
    assert split_stack["present_tools"]            # cli:playwright: not a backbone
    assert "q.backbone_conflict" not in ids(ask(real_catalog, split_stack, {}, NONE, None))


def test_a_declared_alternative_backbone_asks_the_backbone_question(real_catalog, conflict):
    profile, declared = conflict
    out = ask(real_catalog, profile, {}, declared, None)
    question = next(q for q in out["questions"] if q["id"] == "q.backbone_conflict")
    assert question["options"][0] == {
        "value": "speckit-egm-mattpocock", "label": "PEO default backbone",
        "detail": question["options"][0]["detail"], "recommended": True}


def test_a_profile_without_drift_has_no_drift_question(real_catalog, split_stack):
    profile = {**split_stack, "docs_drift": []}
    assert "q.docs_drift" not in ids(ask(real_catalog, profile, {}, NONE, None))


def test_the_drift_findings_are_one_question(real_catalog, split_stack):
    assert len(split_stack["docs_drift"]) > 1
    assert ids(ask(real_catalog, split_stack, {}, NONE, None)).count("q.docs_drift") == 1


def test_without_a_likely_that_the_catalog_reads_there_is_no_confirmation(real_catalog, split_stack):
    profile = copy.deepcopy(split_stack)
    profile["signals"] = {k: {**v, "confidence": "fact"} if isinstance(v, dict) else v
                          for k, v in profile["signals"].items()}
    profile["components"] = [{**c, "commands": {}} for c in profile["components"]]
    assert "q.confirm_profile" not in ids(ask(real_catalog, profile, {}, NONE, None))


def test_a_path_missing_from_the_profile_is_false_without_error(real_catalog):
    out = ask(real_catalog, {}, {}, NONE, None)
    assert "q.confirm_profile" not in ids(out)


def test_a4_1_every_asked_question_rests_on_a_likely_or_unknown_input(real_catalog, split_stack):
    out = ask(real_catalog, split_stack, {}, NONE, None)
    assert likely_fields(real_catalog, split_stack)          # q.confirm_profile
    assert split_stack["docs_drift"] and all(
        d["confidence"] == "likely" for d in split_stack["docs_drift"])     # q.docs_drift
    assert set(ids(out)) <= {"q.confirm_profile", "q.docs_drift"}


def test_a_question_outside_the_scope_is_not_rendered(real_catalog, split_stack):
    extra = {"id": "q.extra", "round": 1, "kind": "text", "feeds": ["project.mission"],
             "ask_if": "true", "text": "Extra?"}
    catalog = Catalog(capabilities=real_catalog.capabilities, rules=real_catalog.rules,
                      entries=real_catalog.entries, questions=(*real_catalog.questions, extra),
                      reads=real_catalog.reads)
    assert "q.extra" not in ids(ask(catalog, split_stack, {}, NONE, None))
    assert "q.extra" in ids(ask(catalog, split_stack, {}, NONE, None, scope=None))
    assert SCOPE == ("q.confirm_profile", "q.backbone_conflict", "q.docs_drift", "q.mission")


def test_the_conflict_fixture_data_is_hand_written():
    assert golden("fx-conflict", "declared.json")["plugins"]
