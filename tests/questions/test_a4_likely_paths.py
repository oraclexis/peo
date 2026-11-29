"""`likely_influences` (research D1): a likely decision field read by the catalog."""

from peo.catalog import Catalog
from peo.questions import likely_influences


def catalog(*reads: str) -> Catalog:
    return Catalog(capabilities={}, rules=(), entries={}, questions=(), reads=frozenset(reads))


def profile(**fields) -> dict:
    return {"signals": {"auth": {"value": True, "confidence": "likely", "evidence": "x"}},
            "docs_drift": [{"rule": "D1", "confidence": "likely"}], "gaps": [], **fields}


def test_a_likely_field_read_with_value_counts():
    assert likely_influences(catalog("profile.signals.auth.value"), profile())


def test_a_likely_field_read_with_confidence_counts():
    assert likely_influences(catalog("profile.signals.auth.confidence"), profile())


def test_a_read_of_an_ancestor_covers_its_descendants_and_list_indices():
    prof = {"components": [{"commands": {"test": {"value": "npm test", "confidence": "likely",
                                                   "evidence": "x"}}}]}
    assert likely_influences(catalog("profile.components"), prof)
    assert not likely_influences(catalog("profile.signals"), prof)


def test_a_likely_field_that_nothing_reads_does_not_count():
    assert not likely_influences(catalog("profile.metrics.loc_total"), profile())


def test_a_fact_field_does_not_count():
    prof = profile(signals={"auth": {"value": True, "confidence": "fact", "evidence": "x"}})
    assert not likely_influences(catalog("profile.signals.auth.value"), prof)


def test_entries_that_are_not_decision_fields_do_not_count():
    assert not likely_influences(catalog("profile.docs_drift", "profile.gaps"), profile(
        signals={}))


def test_on_fx_split_stack_the_real_catalog_asks(real_catalog, split_stack):
    assert likely_influences(real_catalog, split_stack)


def test_a_bare_profile_read_does_not_cover_everything():
    assert not likely_influences(catalog("profile"), profile())
