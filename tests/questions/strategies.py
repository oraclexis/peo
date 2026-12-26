"""Generated banks for the questionnaire properties (A4.3)."""

from hypothesis import strategies as st

from peo.catalog import Catalog

KINDS = ("confirm", "choice", "text")


@st.composite
def options(draw):
    count = draw(st.integers(0, 6))
    recommended = draw(st.sets(st.integers(0, max(count - 1, 0)), max_size=2)) if count else set()
    return [{"value": f"v{i}", "label": f"L{i}", "detail": f"d{i}",
             **({"recommend_if": "true"} if i in recommended else {})} for i in range(count)]


@st.composite
def banks(draw):
    size = draw(st.integers(0, 12))
    questions = []
    for i in range(size):
        kind = draw(st.sampled_from(KINDS))
        questions.append({"id": f"q.g{i}", "round": draw(st.integers(1, 4)), "kind": kind,
                          "feeds": ["project.mission"], "ask_if": "true", "text": f"Question {i}?",
                          "options": draw(options()) if kind == "choice" else []})
    return Catalog(capabilities={}, rules=(), entries={}, questions=tuple(questions))
