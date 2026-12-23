"""Finding studies, their samples and their quality issues."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from portfolio_agent.generate import INJECTION_NOTE
from portfolio_agent.query import (
    MismatchError,
    UnknownValueError,
    data_quality_report,
    get_study,
    list_studies,
    sample_status,
)
from portfolio_agent.query import models as m


def _studies(store):
    return [dict(r) for r in store.execute("SELECT * FROM current_studies ORDER BY study_id")]


def test_all_studies_are_listed_when_nothing_is_filtered(store):
    """Covers: M3-REQ-02a"""
    result = list_studies(store)
    assert result.count == len(result.studies) == 40
    assert result.as_of.isoformat() == "2026-12-01"


@pytest.mark.parametrize(
    ("argument", "column"),
    [
        ("program", "program_id"),
        ("phase", "phase"),
        ("cro", "cro_id"),
        ("assay_type", "assay_type"),
        ("status", "status"),
    ],
)
def test_each_filter_returns_exactly_the_matching_studies(store, argument, column):
    """Covers: M3-REQ-02a"""
    rows = _studies(store)
    for value in {r[column] for r in rows} - {None}:
        found = list_studies(store, **{argument: value})
        assert [s.study_id for s in found.studies] == [
            r["study_id"] for r in rows if r[column] == value
        ]


def test_filters_combine(store):
    """Covers: M3-REQ-02a"""
    found = list_studies(store, assay_type="PK", status="complete")
    expected = [
        r["study_id"]
        for r in _studies(store)
        if r["assay_type"] == "PK" and r["status"] == "complete"
    ]
    assert expected
    assert [s.study_id for s in found.studies] == expected


@pytest.mark.parametrize(
    "spelling", ["CRO-01", "Northbay Bioanalytics", "NorthBay Bio", " northbay bioanalytics inc. "]
)
def test_a_cro_is_found_by_id_or_known_spelling(store, spelling):
    """Covers: M3-REQ-02d"""
    assert {s.cro_id for s in list_studies(store, cro=spelling).studies} == {"CRO-01"}


@pytest.mark.parametrize(
    ("ask", "names"),
    [
        (lambda c: list_studies(c, cro="Northbey Bioanalytics"), "Northbay Bioanalytics"),
        (lambda c: list_studies(c, cro="N. Bay Bioanalytic Services LLC"), "Northbay"),
        (lambda c: list_studies(c, status="paused"), "on_hold"),
        (lambda c: list_studies(c, phase="Phase 9"), "Phase 1b"),
        (lambda c: list_studies(c, assay_type="pk"), "Biomarker"),
        (lambda c: list_studies(c, program="PRG-99"), "PRG-01"),
        (lambda c: list_studies(c, status=""), "on_hold"),
        (lambda c: get_study(c, "ST-914"), "ST-001"),
        (lambda c: sample_status(c, study_id="nonsense"), "ST-001"),
        (lambda c: data_quality_report(c, snapshot_id=99), "1, 2"),
    ],
)
def test_an_unknown_value_is_an_error_that_names_the_valid_ones(store, ask, names):
    """An empty list would read as a fact about the portfolio.

    Covers: M3-REQ-02c, M3-REQ-02d, ADR-0005
    """
    with pytest.raises(UnknownValueError, match=names):
        ask(store)
    assert not store.in_transaction


def test_an_unexpected_argument_is_refused(store):
    """Covers: M3-REQ-02c"""
    with pytest.raises(ValidationError):
        list_studies(store, sponsor="x")


def test_sql_in_an_argument_is_only_a_value(store):
    """Covers: M3-REQ-02c"""
    with pytest.raises(UnknownValueError):
        list_studies(store, status="active' OR '1'='1")


@pytest.mark.parametrize("asked", ["ST-005", "st5"])
def test_a_study_comes_with_its_milestones(store, asked):
    """Covers: M3-REQ-02b"""
    detail = get_study(store, asked)
    rows = store.execute("SELECT milestone_id FROM current_milestones WHERE study_id = 'ST-005'")
    assert detail.study.study_id == "ST-005"
    assert {x.milestone_id for x in detail.milestones} == {r[0] for r in rows}
    assert [x.planned_end for x in detail.milestones] == sorted(
        x.planned_end for x in detail.milestones
    )


def test_a_study_comes_with_what_could_not_be_mapped(store):
    """Covers: M3-REQ-02b, M3-REQ-06a"""
    detail = get_study(store, "ST-022")
    assert detail.study.cro is None
    assert "N. Bay Bioanalytic Services LLC" in {
        i.untrusted_raw_value for i in detail.quality_issues
    }


def test_the_injection_note_is_only_ever_in_an_untrusted_field(store):
    """Covers: M3-REQ-06a, ADR-0003"""
    study_id = store.execute(
        "SELECT study_id FROM current_milestones WHERE untrusted_note = ?", (INJECTION_NOTE,)
    ).fetchone()[0]
    detail = get_study(store, study_id)
    assert INJECTION_NOTE in {x.untrusted_note for x in detail.milestones}
    listed = list_studies(store).model_dump_json()
    assert INJECTION_NOTE not in listed


def test_typed_in_text_is_never_returned_under_a_trusted_name():
    """A field that holds text a person typed has to say so.

    Covers: M3-REQ-06a, ADR-0003
    """
    typed_in = {"note", "raw_value", "detail", "study_name", "description"}
    results = [c for c in vars(m).values() if isinstance(c, type) and issubclass(c, BaseModel)]
    names = {name for result in results for name in result.model_fields}
    assert not names & typed_in
    assert {"untrusted_note", "untrusted_name", "untrusted_raw_value"} <= names


def test_sample_totals_match_the_records(store):
    """Covers: M3-REQ-03c, M3-REQ-05a"""
    result = sample_status(store)
    rows = [dict(r) for r in store.execute("SELECT * FROM current_sample_counts")]
    assert result.count == len(rows) == 37
    assert result.totals.received == sum(r["received"] for r in rows)
    assert result.totals.awaiting_analysis == sum(r["received"] - r["analyzed"] for r in rows)
    assert result.totals.awaiting_receipt == sum(r["expected"] - r["received"] for r in rows)
    assert len(result.studies_without_a_record) == 3


def test_a_study_with_no_sample_record_is_named_not_counted_as_zero(store):
    """Covers: M3-REQ-03c"""
    missing = sample_status(store).studies_without_a_record[0]
    result = sample_status(store, study_id=missing)
    assert (result.count, result.studies_without_a_record) == (0, [missing])


def test_impossible_counts_do_not_hide_another_studys_backlog(loaded, store):
    """Covers: M3-REQ-03c"""
    before = sample_status(store).totals.awaiting_analysis
    first = sample_status(store).records[0]
    loaded.execute(
        "UPDATE sample_counts SET analyzed = received + 500 WHERE study_id = ?", (first.study_id,)
    )
    after = sample_status(store).totals.awaiting_analysis
    assert after == before - first.awaiting_analysis


def test_the_quality_report_covers_both_sources(store):
    """Covers: M3-REQ-04b"""
    report = data_quality_report(store)
    assert report.snapshot_ids == [1, 2]
    assert report.count == len(report.issues) == sum(report.by_problem.values()) == 13
    one = data_quality_report(store, snapshot_id=2)
    assert one.by_problem == {"no_sample_record": 3, "unknown_study": 2}


def test_a_study_and_a_cro_that_do_not_match_are_an_error(loaded, store):
    """An empty result would read as a study with no samples.

    Covers: M6-REQ-01b
    """
    study = sample_status(store, cro="CRO-01").records[0].study_id
    assert sample_status(store, study_id=study, cro="CRO-01").count == 1
    with pytest.raises(MismatchError, match="not by CRO-02"):
        sample_status(store, study_id=study, cro="CRO-02")
    loaded.execute("UPDATE studies SET cro_id = NULL WHERE study_id = ?", (study,))
    with pytest.raises(MismatchError, match="is not known"):
        sample_status(store, study_id=study, cro="CRO-01")
