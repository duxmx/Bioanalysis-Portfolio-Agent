"""In-memory connectors over the committed fixtures (ADR-0007).

They keep the same contract a live connector would, including returning a
record they cannot parse as a rejected record rather than raising, so a test
or a demo on them exercises the paths a real one would.

There is no live connector in this project, and these do not pretend to be
one. What they reproduce is the *shape* of the two source systems
(``docs/workfront-shape.md``), not their behavior over the network: no
authentication, no paging, no rate limit, no partial failure.

Adapted from Countersign's ``src/countersign/connectors/mock.py``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from portfolio_agent.connectors.models import (
    PortfolioBatch,
    PortfolioProject,
    PortfolioTask,
    RejectedRecord,
    SampleBatch,
    SampleRecord,
)
from portfolio_agent.generate import PORTFOLIO_FIXTURE, SAMPLES_FIXTURE


def _reason(error: ValidationError) -> str:
    """One readable line from a pydantic failure, for the rejected record."""
    first = error.errors()[0]
    location = ".".join(str(part) for part in first["loc"]) or "record"
    return f"{location}: {first['msg']}"


def _identify(raw: dict[str, Any], *keys: str) -> str:
    """Whatever identifier the unparseable record still has."""
    for key in keys:
        value = raw.get(key)
        if isinstance(value, str) and value:
            return value
    return "<no id>"


class MockPortfolioSource:
    """The Workfront-shaped project system, from a JSON fixture."""

    source = "mock-workfront"

    def __init__(self, fixtures: Path, *, payload: dict[str, Any] | None = None) -> None:
        self._payload = payload if payload is not None else _read(fixtures / PORTFOLIO_FIXTURE)

    def fetch_portfolio(self) -> PortfolioBatch:
        data = self._payload.get("data", {})
        projects: list[PortfolioProject] = []
        tasks: list[PortfolioTask] = []
        rejected: list[RejectedRecord] = []

        for raw in data.get("projects", []):
            try:
                projects.append(PortfolioProject.model_validate(raw))
            except ValidationError as error:
                rejected.append(
                    RejectedRecord(
                        source_id=_identify(raw, "ID"), reason=_reason(error), raw=dict(raw)
                    )
                )
        for raw in data.get("tasks", []):
            try:
                tasks.append(PortfolioTask.model_validate(raw))
            except ValidationError as error:
                rejected.append(
                    RejectedRecord(
                        source_id=_identify(raw, "ID"), reason=_reason(error), raw=dict(raw)
                    )
                )
        return PortfolioBatch(
            projects=tuple(projects), tasks=tuple(tasks), rejected=tuple(rejected)
        )


class MockSampleTracker:
    """The sample-tracking system, in its own shape, from a JSON fixture."""

    source = "mock-sample-tracker"

    def __init__(self, fixtures: Path, *, payload: dict[str, Any] | None = None) -> None:
        self._payload = payload if payload is not None else _read(fixtures / SAMPLES_FIXTURE)

    def fetch_samples(self) -> SampleBatch:
        records: list[SampleRecord] = []
        rejected: list[RejectedRecord] = []
        for raw in self._payload.get("records", []):
            try:
                records.append(SampleRecord.model_validate(raw))
            except ValidationError as error:
                rejected.append(
                    RejectedRecord(
                        source_id=_identify(raw, "record_id", "study_ref"),
                        reason=_reason(error),
                        raw=dict(raw),
                    )
                )
        return SampleBatch(records=tuple(records), rejected=tuple(rejected))


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
