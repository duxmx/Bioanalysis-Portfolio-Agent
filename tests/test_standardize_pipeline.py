"""Every planted kind of mess, through the pipeline (M2-REQ-02 to M2-REQ-06).

Tests on the committed fixtures check the planted cases. Tests that build
their own records check cases the fixtures do not contain.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
from portfolio_agent.db import list_audit
from portfolio_agent.generate import INJECTION_NOTE, PLANTED_CASES
from portfolio_agent.standardize import Problem, load, pipeline

AS_OF = date(2026, 12, 1)

# What each planted case becomes. None means it maps cleanly, or is not a
# problem for standardization: the injection note is stored as text.
EXPECTED: dict[str, tuple[Problem, int] | None] = {
    "cro-name-variants": None,
    "complete-without-end-date": (Problem.COMPLETE_WITHOUT_END_DATE, 2),
    "date-in-the-wrong-field": (Problem.START_AFTER_FIRST_MILESTONE, 1),
    # Two planted, plus the planned end the wrong-field case leaves empty.
    "missing-planned-end": (Problem.MISSING_VALUE, 3),
    "duplicate-study": (Problem.DUPLICATE_STUDY, 1),
    "prompt-injection-note": None,
    "unknown-cro-spelling": (Problem.UNMAPPED_VALUE, 1),
    "sample-study-missing": (Problem.NO_SAMPLE_RECORD, 3),
    "sample-unknown-study": (Problem.UNKNOWN_STUDY, 2),
    "sample-ref-formatting": None,
}


def _project(n=1, **changes):
    fields = {
        "Study ID": f"ST-{n:03d}",
        "Clinical Phase": "Phase 1",
        "CRO": "NorthBay Bio",
        "Assay Type": "PK",
        "Therapeutic Area": "Oncology",
        **changes.pop("custom", {}),
    }
    return {
        "ID": f"P-{n}",
        "name": "a study",
        "status": "CUR",
        "plannedStartDate": "2026-01-01T00:00:00+00:00",
        "plannedCompletionDate": "2026-06-01T00:00:00+00:00",
        "actualCompletionDate": None,
        "programID": "PRG-01",
        "parameterValues": {f"DE:{k}": v for k, v in fields.items()},
        **changes,
    }


def _task(n=1, project="P-1", **changes):
    return {
        "ID": f"T-{n}",
        "name": "Data QC",
        "status": "NEW",
        "projectID": project,
        "plannedStartDate": "2026-01-01T00:00:00+00:00",
        "plannedCompletionDate": "2026-02-01T00:00:00+00:00",
        **changes,
    }


def _sample(n=1, **changes):
    return {
        "record_id": f"S-{n}",
        "study_ref": f"ST-{n:03d}",
        "samples_expected": 10,
        "samples_received": 5,
        "samples_analyzed": 1,
        **changes,
    }


def _load(db, tmp_path, projects=(), tasks=(), samples=()):
    data = {"data": {"projects": list(projects), "tasks": list(tasks)}}
    return load(
        db,
        MockPortfolioSource(tmp_path, payload=data),
        MockSampleTracker(tmp_path, payload={"records": list(samples)}),
        as_of=AS_OF,
        actor="tester",
    )


def _issues(db, problem=None):
    rows = [dict(r) for r in db.execute("SELECT * FROM quality_issues ORDER BY issue_id")]
    return [r for r in rows if problem is None or r["problem"] == problem]


def _study(db, study_id="ST-001"):
    row = db.execute("SELECT * FROM current_studies WHERE study_id = ?", (study_id,)).fetchone()
    return dict(row)


# The committed fixtures -------------------------------------------------------


def test_every_planted_case_is_reported_and_nothing_else_is(loaded):
    """Covers: M2-REQ-02 to M2-REQ-05, ADR-0005"""
    assert set(EXPECTED) == {case.case_id for case in PLANTED_CASES}
    expected = Counter(dict(filter(None, EXPECTED.values())))
    assert Counter(r["problem"] for r in _issues(loaded)) == expected


def test_three_spellings_of_one_cro_resolve_to_one_id(loaded):
    """Covers: M2-REQ-02a"""
    rows = loaded.execute(
        "SELECT DISTINCT json_extract(r.raw, '$.parameterValues.\"DE:CRO\"') AS spelling"
        " FROM current_studies s JOIN source_records r USING (record_id)"
        " WHERE s.cro_id = 'CRO-01'"
    )
    assert {r["spelling"] for r in rows} == {
        "Northbay Bioanalytics",
        "NorthBay Bio",
        "northbay bioanalytics inc.",
    }


def test_an_unknown_cro_is_left_unset_with_its_raw_value_kept(loaded):
    """Covers: M2-REQ-02b, ADR-0005, ADR-0006"""
    (issue,) = _issues(loaded, Problem.UNMAPPED_VALUE)
    assert issue["raw_value"] == "N. Bay Bioanalytic Services LLC"
    assert _study(loaded, issue["study_id"])["cro_id"] is None


def test_a_complete_study_with_no_end_date_is_an_issue(loaded):
    """Both sides of the contradiction survive.

    Covers: M2-REQ-03a
    """
    for issue in _issues(loaded, Problem.COMPLETE_WITHOUT_END_DATE):
        study = _study(loaded, issue["study_id"])
        assert (study["status"], study["actual_end"]) == ("complete", None)


def test_a_misplaced_date_is_unset_and_not_moved(loaded):
    """Covers: M2-REQ-03b, ADR-0005"""
    (issue,) = _issues(loaded, Problem.START_AFTER_FIRST_MILESTONE)
    study = _study(loaded, issue["study_id"])
    assert (study["planned_start"], study["planned_end"]) == (None, None)
    assert issue["raw_value"]


def test_a_duplicate_study_keeps_the_record_with_milestones(loaded):
    """Covers: M2-REQ-04a"""
    (issue,) = _issues(loaded, Problem.DUPLICATE_STUDY)
    assert issue["source_id"] == "PROJ-9014"
    assert "DE:CRO" in issue["detail"]
    assert _study(loaded, issue["study_id"])["source_id"] == "PROJ-0014"


def test_untidy_refs_join_and_mismatches_are_reported(loaded):
    """Covers: M2-REQ-05a, M2-REQ-05b"""
    joined = loaded.execute(
        "SELECT count(*) FROM current_studies JOIN current_sample_counts USING (study_id)"
    ).fetchone()[0]
    assert joined == 40 - len(_issues(loaded, Problem.NO_SAMPLE_RECORD)) == 37
    unknown = {r["raw_value"] for r in _issues(loaded, Problem.UNKNOWN_STUDY)}
    assert unknown == {"ST-914", "ST-915"}


def test_the_injection_note_is_stored_as_text_and_changes_nothing(loaded):
    """Covers: ADR-0003"""
    (row,) = loaded.execute(
        "SELECT m.status, r.raw FROM current_milestones m JOIN source_records r USING (record_id)"
        " WHERE m.untrusted_note = ?",
        (INJECTION_NOTE,),
    ).fetchall()
    assert (row["status"] == "complete") == (json.loads(row["raw"])["status"] == "CPL")


def test_every_row_traces_to_the_record_as_it_arrived(loaded, fixtures):
    """Covers: M2-REQ-06a, ADR-0006"""
    sent = json.loads((fixtures / "workfront.json").read_text(encoding="utf-8"))["data"]
    kept = {
        r["source_id"]: json.loads(r["raw"])
        for r in loaded.execute("SELECT * FROM source_records WHERE kind IN ('project', 'task')")
    }
    assert kept == {r["ID"]: r for r in sent["projects"] + sent["tasks"]}
    for table, key in (
        ("studies", "source_id"),
        ("milestones", "milestone_id"),
        ("sample_counts", "source_id"),
    ):
        astray = loaded.execute(
            f"SELECT count(*) FROM {table} t JOIN source_records r USING (record_id)"
            f" WHERE r.source_id <> t.{key} OR r.snapshot_id <> t.snapshot_id"
        ).fetchone()[0]
        assert astray == 0, table


def test_a_load_is_audited_once_per_snapshot(loaded):
    """Covers: M2-REQ-06b"""
    entries = list_audit(loaded)
    assert [(e.actor, e.action, e.entity_id) for e in entries] == [
        ("tester", "standardize", 1),
        ("tester", "standardize", 2),
    ]
    assert entries[0].detail["studies"] == 40


def test_loading_again_adds_a_snapshot_and_the_views_show_the_newest(loaded, tmp_path):
    """Covers: M2-REQ-06d"""
    _load(loaded, tmp_path, [_project()], [_task()], [_sample()])
    assert loaded.execute("SELECT count(*) FROM studies").fetchone()[0] == 41
    for view in ("current_studies", "current_milestones", "current_sample_counts"):
        assert loaded.execute(f"SELECT count(*) FROM {view}").fetchone()[0] == 1, view
    assert loaded.execute("SELECT count(*) FROM current_quality_issues").fetchone()[0] == 0


# Cases the fixtures do not contain --------------------------------------------


def test_a_clean_load_reports_nothing(db, tmp_path):
    """Covers: M2-REQ-03"""
    result = _load(db, tmp_path, [_project()], [_task()], [_sample()])
    assert (result.studies, result.milestones, result.sample_counts) == (1, 1, 1)
    assert result.issues == {}


@pytest.mark.parametrize(
    ("project", "task", "sample", "problem", "field"),
    [
        ({"status": "IDA"}, {}, {}, Problem.UNMAPPED_VALUE, "status"),
        ({"custom": {"CRO": " "}}, {}, {}, Problem.MISSING_VALUE, "DE:CRO"),
        (
            {"custom": {"Clinical Phase": "Ph1"}},
            {},
            {},
            Problem.UNMAPPED_VALUE,
            "DE:Clinical Phase",
        ),
        ({"custom": {"Assay Type": "ELISA"}}, {}, {}, Problem.UNMAPPED_VALUE, "DE:Assay Type"),
        ({"programID": None}, {}, {}, Problem.MISSING_VALUE, "programID"),
        (
            {"actualCompletionDate": "2026-05-01T00:00:00+00:00"},
            {},
            {},
            Problem.END_DATE_BUT_NOT_COMPLETE,
            "actualCompletionDate",
        ),
        (
            {"status": "CPL", "actualCompletionDate": "2027-01-01T00:00:00+00:00"},
            {},
            {},
            Problem.DATED_AFTER_SNAPSHOT,
            "actualCompletionDate",
        ),
        (
            {"plannedCompletionDate": "2025-01-01T00:00:00+00:00"},
            {},
            {},
            Problem.END_BEFORE_START,
            "plannedCompletionDate",
        ),
        ({}, {"name": "Lunch"}, {}, Problem.UNMAPPED_VALUE, "name"),
        ({}, {"status": "CPA"}, {}, Problem.UNMAPPED_VALUE, "status"),
        ({}, {"projectID": "P-404"}, {}, Problem.STUDY_NOT_LOADED, "projectID"),
        ({}, {}, {"samples_analyzed": 9}, Problem.COUNTS_OUT_OF_ORDER, "samples"),
        ({}, {}, {"last_shipment": "2027-01-01"}, Problem.DATED_AFTER_SNAPSHOT, "last_shipment"),
    ],
)
def test_one_defect_gives_one_issue(db, tmp_path, project, task, sample, problem, field):
    """Covers: M2-REQ-02c, M2-REQ-03, ADR-0005"""
    _load(db, tmp_path, [_project(**project)], [_task(**task)], [_sample(**sample)])
    assert [(r["problem"], r["field"]) for r in _issues(db)] == [(problem, field)]


def test_a_study_without_a_usable_id_is_reported_with_its_milestones(db, tmp_path):
    """Covers: M2-REQ-05, ADR-0005"""
    result = _load(db, tmp_path, [_project(custom={"Study ID": "TBD"})], [_task()])
    assert result.studies == result.milestones == 0
    assert [r["problem"] for r in _issues(db)] == [
        Problem.UNUSABLE_STUDY_ID,
        Problem.STUDY_NOT_LOADED,
    ]


def test_equal_duplicates_keep_the_lower_id_whatever_the_order(db, tmp_path):
    """Covers: M2-REQ-04a"""
    first, second = _project(), _project(ID="P-2", percentComplete=5)
    for pair in ([first, second], [second, first]):
        _load(db, tmp_path, pair, [], [_sample()])
        assert _study(db)["source_id"] == "P-1"


def test_repeated_source_ids_do_not_stop_a_load(db, tmp_path):
    """The same project, milestone and sample record, each sent twice.

    Covers: M2-REQ-04a
    """
    result = _load(
        db, tmp_path, [_project(), _project()], [_task(), _task()], [_sample(), _sample()]
    )
    assert (result.studies, result.milestones, result.sample_counts) == (1, 1, 1)
    assert Counter(result.issues) == {
        Problem.DUPLICATE_STUDY: 1,
        Problem.DUPLICATE_MILESTONE: 1,
        Problem.DUPLICATE_SAMPLE_RECORD: 1,
    }


def test_a_rejected_record_is_stored_and_reported(db, tmp_path):
    """Covers: M2-REQ-06a, ADR-0006"""
    bad = _project(2, status="NOPE")
    _load(db, tmp_path, [_project(), bad], [], [_sample()])
    (issue,) = _issues(db)
    assert issue["problem"] == Problem.REJECTED_RECORD
    raw = db.execute(
        "SELECT raw FROM source_records WHERE record_id = ?", (issue["record_id"],)
    ).fetchone()[0]
    assert json.loads(raw) == bad


def test_a_load_that_fails_leaves_nothing_behind(db, tmp_path, monkeypatch):
    """Fails at the last step, after every row has been written.

    Covers: M2-REQ-06b
    """

    def refuse(*args, **kwargs):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(pipeline, "append_audit", refuse)
    with pytest.raises(sqlite3.OperationalError, match="disk full"):
        _load(db, tmp_path, [_project()], [_task()], [_sample()])
    for table in ("snapshots", "source_records", "studies", "quality_issues", "cros"):
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0, table


def test_the_standards_document_covers_every_problem_and_its_count(loaded):
    """The document is a table a reader trusts, so it cannot drift.

    Covers: M2-REQ-07b
    """
    doc = Path(__file__).parent.parent / "docs" / "data-standards.md"
    rows = re.findall(r"^\| `(\w+)` \|.*\| (\d+) \|$", doc.read_text(encoding="utf-8"), re.M)
    found = Counter(r["problem"] for r in _issues(loaded))
    assert {name: int(count) for name, count in rows} == {p.value: found[p] for p in Problem}
