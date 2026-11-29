"""Hand-written profiles and banks for the questionnaire tests (spec 16 section 2)."""

import json
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
CATALOG = ROOT / "catalog"
TODAY = date(2026, 11, 29)


def golden(name: str, file: str = "profile.json") -> dict:
    return json.loads((GOLDEN / name / file).read_text())


@pytest.fixture
def real_catalog():
    from peo.catalog import load
    return load(CATALOG, today=TODAY)


@pytest.fixture
def split_stack():
    return golden("fx-split-stack")


@pytest.fixture
def conflict():
    return golden("fx-conflict"), golden("fx-conflict", "declared.json")
