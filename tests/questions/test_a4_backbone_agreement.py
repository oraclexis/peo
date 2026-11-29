"""D4: the backbone question follows the Selector's recognition, not `present_tools`."""

from peo import selector
from peo.questions import ask


def test_the_question_is_asked_exactly_when_the_selector_sees_a_conflict(real_catalog, conflict,
                                                                         split_stack):
    for profile, declared in (conflict, (split_stack, {"plugins": [], "mcp_servers": []})):
        asked = "q.backbone_conflict" in [q["id"] for q in
                                          ask(real_catalog, profile, {}, declared, None)["questions"]]
        assert asked == bool(selector.declared_backbones(real_catalog, declared, profile))


def test_the_bank_condition_is_true_so_the_decision_is_in_code(real_catalog):
    bank = {q["id"]: q for q in real_catalog.questions}
    assert bank["q.backbone_conflict"]["ask_if"] == "true"
