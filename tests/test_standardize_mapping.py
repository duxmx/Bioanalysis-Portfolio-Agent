"""Raw values map through tables a person can read, or not at all."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from portfolio_agent import generate
from portfolio_agent.standardize import reference
from portfolio_agent.standardize.mapping import day, look_up, study_key


def test_the_alias_table_covers_every_known_spelling():
    """The hand-kept table agrees with the spellings the generator uses.

    Covers: M2-REQ-02a
    """
    for cro in generate.CROS:
        assert reference.CROS[cro.cro_id][0] == cro.canonical_name
        assert {reference.ALIASES.get(v) for v in cro.variants} == {cro.cro_id}


def test_no_spelling_belongs_to_two_cros():
    """Covers: M2-REQ-02a"""
    spellings = [alias for _, aliases in reference.CROS.values() for alias in aliases]
    assert len(spellings) == len(set(spellings))


@pytest.mark.parametrize(
    "near_miss",
    [
        "Northbay Bioanalytic",
        "Northbay Bioanalytics Inc",
        "NORTHBAY BIOANALYTICS",
        "N. Bay Bioanalytic Services LLC",
        "Northbay",
    ],
)
def test_a_near_miss_is_not_matched(near_miss):
    """One letter or a change of case away is still a spelling nobody agreed to.

    Covers: M2-REQ-02b, ADR-0005
    """
    assert look_up(near_miss, reference.ALIASES) is None


def test_extra_whitespace_does_not_hide_a_known_value():
    """Covers: M2-REQ-02a"""
    assert look_up("  NorthBay   Bio ", reference.ALIASES) == "CRO-01"


def test_codes_with_no_agreed_meaning_are_not_mapped():
    """Covers: M2-REQ-02c"""
    assert {c for c in ("REQ", "APR", "REJ", "IDA") if c in reference.STUDY_STATUS} == set()
    assert {c for c in ("CPA", "CPI") if c in reference.MILESTONE_STATUS} == set()


@pytest.mark.parametrize("raw", ["ST-007", " st-007 ", "ST007", "st 7", "ST-7"])
def test_formatting_does_not_change_a_study_id(raw):
    """Covers: M2-REQ-05a"""
    assert study_key(raw) == "ST-007"


@pytest.mark.parametrize("raw", [None, "", "  ", "007", "ST-", "ST-07A", "XST-007", "ST-1/ST-2"])
def test_anything_else_is_not_made_into_a_study_id(raw):
    """Covers: M2-REQ-05a, ADR-0005"""
    assert study_key(raw) is None


def test_a_date_is_the_utc_day():
    """Covers: M2-REQ-01c"""
    late = datetime(2026, 1, 1, 23, tzinfo=timezone(timedelta(hours=-5)))
    assert day(late) == "2026-01-02"
    assert day(datetime(2026, 1, 1, tzinfo=UTC)) == day(datetime(2026, 1, 1)) == "2026-01-01"
    assert day(date(2026, 1, 1)) == "2026-01-01"
    assert day(None) is None
