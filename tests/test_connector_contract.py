"""One contract, every implementation (M1-REQ-01b).

Each source is wrapped in a harness, so the tests use only the protocol. An
implementation that passes here behaves like the mock wherever the contract
reaches. There is only one implementation of each protocol today; the
parametrization is the point, so a live connector added later inherits these
checks rather than getting its own.

Adapted from Countersign's ``tests/test_connector_contract.py``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from portfolio_agent.connectors import (
    PortfolioBatch,
    PortfolioSource,
    ProjectStatus,
    SampleBatch,
    SampleTracker,
    TaskStatus,
)
from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker

# The field names and status codes verified in docs/workfront-shape.md. The
# test reads them from here and the document records where they came from, so
# a change to the mock's shape has to change both (M1-REQ-02d).
VERIFIED_PROJECT_FIELDS = (
    "ID",
    "name",
    "status",
    "plannedStartDate",
    "plannedCompletionDate",
    "actualCompletionDate",
    "percentComplete",
    "portfolioID",
    "programID",
)
VERIFIED_TASK_FIELDS = (
    "ID",
    "name",
    "status",
    "projectID",
    "plannedStartDate",
    "plannedCompletionDate",
    "actualCompletionDate",
    "percentComplete",
    "milestoneID",
)
VERIFIED_PROJECT_STATUSES = ("PLN", "CUR", "ONH", "CPL", "DED", "REQ", "APR", "REJ", "IDA")
VERIFIED_TASK_STATUSES = ("NEW", "INP", "CPL", "CPA", "CPI")


@dataclass
class PortfolioHarness:
    source: PortfolioSource
    with_payload: Callable[[dict[str, Any]], PortfolioSource]


@dataclass
class SampleHarness:
    source: SampleTracker
    with_payload: Callable[[dict[str, Any]], SampleTracker]


def mock_portfolio(fixtures: Path) -> PortfolioHarness:
    return PortfolioHarness(
        MockPortfolioSource(fixtures),
        lambda payload: MockPortfolioSource(fixtures, payload=payload),
    )


def mock_samples(fixtures: Path) -> SampleHarness:
    return SampleHarness(
        MockSampleTracker(fixtures),
        lambda payload: MockSampleTracker(fixtures, payload=payload),
    )


PORTFOLIO_BACKENDS: dict[str, Callable[[Path], PortfolioHarness]] = {"mock": mock_portfolio}
SAMPLE_BACKENDS: dict[str, Callable[[Path], SampleHarness]] = {"mock": mock_samples}


@pytest.fixture(params=list(PORTFOLIO_BACKENDS))
def portfolio(request, fixtures: Path) -> PortfolioHarness:
    return PORTFOLIO_BACKENDS[request.param](fixtures)


@pytest.fixture(params=list(SAMPLE_BACKENDS))
def samples(request, fixtures: Path) -> SampleHarness:
    return SAMPLE_BACKENDS[request.param](fixtures)


# Portfolio source -------------------------------------------------------------


def test_the_portfolio_returns_projects_and_tasks(portfolio):
    """Covers: M1-REQ-01a"""
    batch = portfolio.source.fetch_portfolio()
    assert isinstance(batch, PortfolioBatch)
    assert batch.projects
    assert batch.tasks
    assert portfolio.source.source


def test_every_task_belongs_to_a_project_in_the_batch(portfolio):
    """A milestone with no study is a broken read, not a usable record.

    Covers: M1-REQ-01a
    """
    batch = portfolio.source.fetch_portfolio()
    project_ids = {p.id for p in batch.projects}
    orphans = sorted({t.id for t in batch.tasks if t.project_id not in project_ids})
    assert not orphans, f"tasks with no project: {orphans}"


def test_every_project_uses_the_verified_workfront_fields(portfolio, fixtures: Path):
    """The raw records carry the field names Adobe's metadata confirms.

    Read from the fixture rather than the model, because the model's Python
    names are snake_case: what has to match Workfront is the wire shape.

    Covers: M1-REQ-02a, M1-REQ-02d
    """
    raw = json.loads((fixtures / "workfront.json").read_text(encoding="utf-8"))
    for project in raw["data"]["projects"]:
        missing = [f for f in VERIFIED_PROJECT_FIELDS if f not in project]
        assert not missing, f"{project.get('ID')} is missing {missing}"
    for task in raw["data"]["tasks"]:
        missing = [f for f in VERIFIED_TASK_FIELDS if f not in task]
        assert not missing, f"{task.get('ID')} is missing {missing}"


def test_statuses_are_verified_codes(portfolio):
    """Every status is one of Workfront's documented codes.

    Covers: M1-REQ-02b, M1-REQ-02d
    """
    batch = portfolio.source.fetch_portfolio()
    assert {s.value for s in ProjectStatus} == set(VERIFIED_PROJECT_STATUSES)
    assert {s.value for s in TaskStatus} == set(VERIFIED_TASK_STATUSES)
    for project in batch.projects:
        assert project.status.value in VERIFIED_PROJECT_STATUSES
    for task in batch.tasks:
        assert task.status.value in VERIFIED_TASK_STATUSES


def test_custom_fields_use_de_prefixed_keys(portfolio):
    """Custom form data arrives under DE: keys.

    Recorded in docs/workfront-shape.md as inferred, not verified. The test
    pins this project's assumption so a change to it is deliberate.

    Covers: M1-REQ-02c
    """
    batch = portfolio.source.fetch_portfolio()
    for project in batch.projects:
        assert project.parameter_values, f"{project.id} has no custom fields"
        assert all(key.startswith("DE:") for key in project.parameter_values), project.id
        assert project.parameter_values.get("DE:Study ID")


def test_an_unparseable_project_is_rejected_with_a_reason(portfolio):
    """A bad record comes back as rejected, and the good ones still arrive.

    Raising would let one malformed record hide the other forty.

    Covers: M1-REQ-01d
    """
    payload = {
        "data": {
            "projects": [
                {"ID": "PROJ-0001", "name": "fine", "status": "CUR"},
                {"ID": "PROJ-0002", "name": "bad status", "status": "NOPE"},
                {"name": "no id at all", "status": "CUR"},
            ],
            "tasks": [],
        }
    }
    batch = portfolio.with_payload(payload).fetch_portfolio()
    assert [p.id for p in batch.projects] == ["PROJ-0001"]
    assert len(batch.rejected) == 2
    by_id = {r.source_id: r for r in batch.rejected}
    assert "status" in by_id["PROJ-0002"].reason
    assert "<no id>" in by_id
    # The raw record is kept, so the rejection can be reviewed (ADR-0006).
    assert by_id["PROJ-0002"].raw["status"] == "NOPE"


def test_an_unexpected_field_is_rejected_rather_than_ignored(portfolio):
    """An extra key means the source shape changed; that is news, not noise.

    Covers: M1-REQ-01d
    """
    payload = {
        "data": {
            "projects": [
                {"ID": "PROJ-0001", "name": "n", "status": "CUR", "surpriseField": 1},
            ],
            "tasks": [],
        }
    }
    batch = portfolio.with_payload(payload).fetch_portfolio()
    assert batch.projects == ()
    assert len(batch.rejected) == 1
    assert "surpriseField" in batch.rejected[0].reason


# Sample tracker ---------------------------------------------------------------


def test_the_tracker_returns_sample_records(samples):
    """Covers: M1-REQ-01a, M1-REQ-05a"""
    batch = samples.source.fetch_samples()
    assert isinstance(batch, SampleBatch)
    assert batch.records
    assert samples.source.source


def test_the_tracker_uses_its_own_shape(samples):
    """snake_case fields, its own identifier, its own status words.

    Covers: M1-REQ-05a, M1-REQ-05c
    """
    batch = samples.source.fetch_samples()
    record = batch.records[0]
    assert record.record_id.startswith("SMP-")
    assert record.study_ref
    # Its vocabulary is words, never a Workfront three-letter code.
    states = {r.tracking_state for r in batch.records if r.tracking_state}
    assert states
    assert not states & set(VERIFIED_PROJECT_STATUSES) | states & set(VERIFIED_TASK_STATUSES)
    assert all(" " in state or state.islower() for state in states)


def test_sample_counts_never_exceed_what_was_expected(samples):
    """received and analyzed stay within expected, so a backlog is real.

    Covers: M1-REQ-05a
    """
    for record in samples.source.fetch_samples().records:
        assert record.samples_received <= record.samples_expected, record.record_id
        assert record.samples_analyzed <= record.samples_received, record.record_id


def test_an_unparseable_sample_record_is_rejected_with_a_reason(samples):
    """Covers: M1-REQ-01d"""
    payload = {
        "records": [
            {
                "record_id": "SMP-0001",
                "study_ref": "ST-001",
                "samples_expected": 10,
                "samples_received": 5,
                "samples_analyzed": 1,
            },
            {
                "record_id": "SMP-0002",
                "study_ref": "ST-002",
                "samples_expected": -5,
                "samples_received": 0,
                "samples_analyzed": 0,
            },
        ]
    }
    batch = samples.with_payload(payload).fetch_samples()
    assert [r.record_id for r in batch.records] == ["SMP-0001"]
    assert len(batch.rejected) == 1
    assert batch.rejected[0].source_id == "SMP-0002"


def test_every_record_keeps_what_the_source_sent(portfolio, samples, fixtures: Path):
    """Parsing rewrites dates, so the original travels with the parsed record.

    Covers: M2-REQ-06a, ADR-0006
    """
    sent = json.loads((fixtures / "workfront.json").read_text(encoding="utf-8"))["data"]
    batch = portfolio.source.fetch_portfolio()
    assert [p.source_record for p in batch.projects] == sent["projects"]
    assert [t.source_record for t in batch.tasks] == sent["tasks"]
    counts = json.loads((fixtures / "samples.json").read_text(encoding="utf-8"))["records"]
    assert [r.source_record for r in samples.source.fetch_samples().records] == counts


def test_neither_source_can_write(portfolio, samples):
    """The protocols declare no method that changes anything (ADR-0001).

    Structural, not conventional: there is nothing for a caller to call.

    Covers: M1-REQ-01a, ADR-0001
    """
    for source in (portfolio.source, samples.source):
        changing = [
            name
            for name in dir(source)
            if not name.startswith("_")
            and any(verb in name for verb in ("create", "update", "delete", "write", "set", "save"))
        ]
        assert not changing, f"{type(source).__name__} exposes {changing}"
