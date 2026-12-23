"""Load both source systems into the store, as one transaction (M2-REQ-06b).

The rule throughout is ADR-0005: a value that cannot be mapped is left unset
and reported, a contradiction is reported with both sides kept, and nothing is
moved, inferred or matched by similarity. A person runs this; no tool can.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from portfolio_agent.connectors import (
    PortfolioProject,
    PortfolioSource,
    PortfolioTask,
    RejectedRecord,
    SampleRecord,
    SampleTracker,
)
from portfolio_agent.db import append_audit, transaction
from portfolio_agent.db.connection import utc_now
from portfolio_agent.standardize import reference
from portfolio_agent.standardize.mapping import day, look_up, study_key, tidy


class Problem(StrEnum):
    """Every kind of problem a load can report."""

    REJECTED_RECORD = "rejected_record"
    MISSING_VALUE = "missing_value"
    UNMAPPED_VALUE = "unmapped_value"
    UNUSABLE_STUDY_ID = "unusable_study_id"
    DUPLICATE_STUDY = "duplicate_study"
    STUDY_NOT_LOADED = "study_not_loaded"
    DUPLICATE_MILESTONE = "duplicate_milestone"
    COMPLETE_WITHOUT_END_DATE = "complete_without_end_date"
    END_DATE_BUT_NOT_COMPLETE = "end_date_but_not_complete"
    START_AFTER_FIRST_MILESTONE = "start_after_first_milestone"
    END_BEFORE_START = "end_before_start"
    DATED_AFTER_SNAPSHOT = "dated_after_snapshot"
    NO_SAMPLE_RECORD = "no_sample_record"
    UNKNOWN_STUDY = "unknown_study"
    DUPLICATE_SAMPLE_RECORD = "duplicate_sample_record"
    COUNTS_OUT_OF_ORDER = "counts_out_of_order"


@dataclass(frozen=True)
class LoadResult:
    portfolio_snapshot: int
    sample_snapshot: int
    studies: int
    milestones: int
    sample_counts: int
    issues: dict[str, int]


@dataclass(frozen=True)
class _Origin:
    """Which stored record a value came from, for the row and for any issue."""

    record_id: int | None
    source_id: str
    study_id: str | None = None


class _Snapshot:
    """One snapshot being written, and the problems found in it so far."""

    def __init__(
        self, conn: sqlite3.Connection, *, kind: str, source: str, as_of: date, count: int
    ) -> None:
        self.conn = conn
        self.as_of = as_of.isoformat()
        self.issues: Counter[str] = Counter()
        self.id: int = conn.execute(
            "INSERT INTO snapshots (kind, source, taken_at, as_of, record_count)"
            " VALUES (?, ?, ?, ?, ?) RETURNING snapshot_id",
            (kind, source, utc_now(), self.as_of, count),
        ).fetchone()[0]

    def keep(self, kind: str, source_id: str, raw: Mapping[str, object]) -> int:
        """Store the record as it arrived (ADR-0006)."""
        return self.conn.execute(
            "INSERT INTO source_records (snapshot_id, kind, source_id, raw)"
            " VALUES (?, ?, ?, ?) RETURNING record_id",
            (self.id, kind, source_id, json.dumps(raw, ensure_ascii=False)),
        ).fetchone()[0]

    def report(
        self, origin: _Origin, field: str, problem: Problem, raw: object, detail: str
    ) -> None:
        self.issues[problem] += 1
        self.conn.execute(
            "INSERT INTO quality_issues (snapshot_id, record_id, source_id, study_id, field,"
            " problem, raw_value, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.id,
                origin.record_id,
                origin.source_id,
                origin.study_id,
                field,
                problem,
                None if raw is None else str(raw),
                detail,
            ),
        )

    def reject(self, rejected: Iterable[RejectedRecord]) -> None:
        for record in rejected:
            record_id = self.keep("rejected", record.source_id, record.raw)
            origin = _Origin(record_id, record.source_id)
            self.report(origin, "record", Problem.REJECTED_RECORD, None, record.reason)

    def mapped(
        self, origin: _Origin, field: str, raw: str | None, table: Mapping[str, str]
    ) -> str | None:
        """The standard value, or None with the reason reported."""
        value = look_up(raw, table)
        if value is None:
            if tidy(raw) is None:
                self.report(origin, field, Problem.MISSING_VALUE, raw, "no value in the source")
            else:
                self.report(origin, field, Problem.UNMAPPED_VALUE, raw, "not a known value")
        return value

    def check_dates(
        self,
        origin: _Origin,
        record: Mapping[str, object],
        *,
        complete: bool,
        start: str | None,
        planned_end: str | None,
        actual_end: str | None,
    ) -> None:
        """Report missing and contradictory dates. Changes none of them."""
        for field, value in (("plannedStartDate", start), ("plannedCompletionDate", planned_end)):
            if value is None:
                raw = record.get(field)
                self.report(origin, field, Problem.MISSING_VALUE, raw, "no date in the source")
        actual = record.get("actualCompletionDate")
        if start and planned_end and planned_end < start:
            self.report(
                origin,
                "plannedCompletionDate",
                Problem.END_BEFORE_START,
                record.get("plannedCompletionDate"),
                f"planned to start {start}",
            )
        if complete and actual_end is None:
            self.report(
                origin,
                "actualCompletionDate",
                Problem.COMPLETE_WITHOUT_END_DATE,
                actual,
                f"status is {record.get('status')} but there is no completion date",
            )
        if actual_end and not complete:
            self.report(
                origin,
                "actualCompletionDate",
                Problem.END_DATE_BUT_NOT_COMPLETE,
                actual,
                f"has a completion date but status is {record.get('status')}",
            )
        if actual_end and actual_end > self.as_of:
            self.report(
                origin,
                "actualCompletionDate",
                Problem.DATED_AFTER_SNAPSHOT,
                actual,
                f"the data describes {self.as_of}",
            )


def load(
    conn: sqlite3.Connection,
    portfolio: PortfolioSource,
    tracker: SampleTracker,
    *,
    as_of: date,
    actor: str,
) -> LoadResult:
    """Read both systems and store what they say as of ``as_of``.

    Both are read before the transaction opens, so a source that fails leaves
    the store untouched and no write lock is held while waiting for one.
    """
    batch = portfolio.fetch_portfolio()
    samples = tracker.fetch_samples()

    with transaction(conn):
        _store_reference(conn)

        records = len(batch.projects) + len(batch.tasks) + len(batch.rejected)
        plan = _Snapshot(
            conn, kind="portfolio", source=portfolio.source, as_of=as_of, count=records
        )
        plan.reject(batch.rejected)
        loaded, not_loaded = _store_studies(plan, batch.projects, batch.tasks)
        milestones = _store_milestones(plan, batch.tasks, loaded, not_loaded)

        records = len(samples.records) + len(samples.rejected)
        counts = _Snapshot(conn, kind="samples", source=tracker.source, as_of=as_of, count=records)
        counts.reject(samples.rejected)
        matched = _store_samples(counts, samples.records, {o.study_id for o in loaded.values()})
        for origin in loaded.values():
            if origin.study_id not in matched:
                # The record that is missing is the tracker's, so there is no
                # stored record to point at.
                absent = _Origin(None, origin.source_id, origin.study_id)
                detail = f"{tracker.source} has no usable record for this study"
                counts.report(absent, "study_ref", Problem.NO_SAMPLE_RECORD, None, detail)

        stored = {
            plan.id: {"studies": len(loaded), "milestones": milestones},
            counts.id: {"sample_counts": len(matched)},
        }
        for snapshot in (plan, counts):
            append_audit(
                conn,
                actor=actor,
                action="standardize",
                entity_type="snapshot",
                entity_id=snapshot.id,
                detail={**stored[snapshot.id], "issues": dict(snapshot.issues)},
            )

    return LoadResult(
        portfolio_snapshot=plan.id,
        sample_snapshot=counts.id,
        studies=len(loaded),
        milestones=milestones,
        sample_counts=len(matched),
        issues=dict(plan.issues + counts.issues),
    )


def _store_reference(conn: sqlite3.Connection) -> None:
    for cro_id, (name, aliases) in reference.CROS.items():
        conn.execute(
            "INSERT INTO cros (cro_id, canonical_name) VALUES (?, ?)"
            " ON CONFLICT (cro_id) DO UPDATE SET canonical_name = excluded.canonical_name",
            (cro_id, name),
        )
        conn.executemany(
            "INSERT INTO cro_aliases (alias, cro_id) VALUES (?, ?)"
            " ON CONFLICT (alias) DO UPDATE SET cro_id = excluded.cro_id",
            [(alias, cro_id) for alias in aliases],
        )


def _store_studies(
    snap: _Snapshot,
    projects: Iterable[PortfolioProject],
    tasks: Iterable[PortfolioTask],
) -> tuple[dict[str, _Origin], dict[str, _Origin]]:
    """Store one row per study.

    Returns the projects that became studies and those that did not, both by
    project ID, so a milestone can be placed or reported.
    """
    by_project: dict[str, list[PortfolioTask]] = defaultdict(list)
    for task in tasks:
        by_project[task.project_id].append(task)

    candidates: dict[str, list[tuple[PortfolioProject, _Origin]]] = defaultdict(list)
    loaded: dict[str, _Origin] = {}
    not_loaded: dict[str, _Origin] = {}
    for project in projects:
        record_id = snap.keep("project", project.id, project.source_record)
        raw_id = project.parameter_values.get("DE:Study ID")
        study_id = study_key(raw_id)
        origin = _Origin(record_id, project.id, study_id)
        if study_id is None:
            not_loaded[project.id] = origin
            detail = "the record cannot be placed without a study ID"
            snap.report(origin, "DE:Study ID", Problem.UNUSABLE_STUDY_ID, raw_id, detail)
        else:
            candidates[study_id].append((project, origin))

    for group in candidates.values():
        # Most milestones first, then the lower source ID (M2-REQ-04a).
        group.sort(key=lambda pair: (-len(by_project[pair[0].id]), pair[0].id))
        (kept, kept_origin), *others = group
        _store_study(snap, kept, kept_origin, by_project[kept.id])
        loaded[kept.id] = kept_origin
        for other, origin in others:
            # The same project ID twice: its milestones belong to the kept one.
            if other.id != kept.id:
                not_loaded[other.id] = origin
            differing = ", ".join(_differences(kept, other)) or "nothing"
            detail = f"{kept.id} was kept; these fields differ: {differing}"
            snap.report(origin, "record", Problem.DUPLICATE_STUDY, other.id, detail)
    return loaded, not_loaded


def _differences(kept: PortfolioProject, other: PortfolioProject) -> list[str]:
    def flat(project: PortfolioProject) -> dict[str, object]:
        fields = {k: v for k, v in project.source_record.items() if k != "parameterValues"}
        return {**fields, **project.parameter_values}

    a, b = flat(kept), flat(other)
    return sorted(key for key in a.keys() | b.keys() if key != "ID" and a.get(key) != b.get(key))


def _store_study(
    snap: _Snapshot, project: PortfolioProject, origin: _Origin, tasks: list[PortfolioTask]
) -> None:
    custom = project.parameter_values
    raw = project.source_record
    start = day(project.planned_start_date)
    planned_end = day(project.planned_completion_date)
    actual_end = day(project.actual_completion_date)
    status = snap.mapped(origin, "status", project.status, reference.STUDY_STATUS)
    snap.check_dates(
        origin,
        raw,
        complete=status == "complete",
        start=start,
        planned_end=planned_end,
        actual_end=actual_end,
    )

    first_due = min((d for t in tasks if (d := day(t.planned_completion_date))), default=None)
    if start and first_due and start > first_due:
        # Impossible, and probably another field's date. Which one is a guess,
        # so the start is unset rather than moved.
        detail = f"its first milestone was due to finish {first_due}"
        snap.report(
            origin,
            "plannedStartDate",
            Problem.START_AFTER_FIRST_MILESTONE,
            raw.get("plannedStartDate"),
            detail,
        )
        start = None

    for field, value in (
        ("programID", project.program_id),
        ("DE:Therapeutic Area", custom.get("DE:Therapeutic Area")),
    ):
        if tidy(value) is None:
            snap.report(origin, field, Problem.MISSING_VALUE, value, "no value in the source")

    snap.conn.execute(
        "INSERT INTO studies (snapshot_id, study_id, record_id, source_id, program_id, phase,"
        " assay_type, therapeutic_area, cro_id, status, planned_start, planned_end, actual_end,"
        " percent_complete, untrusted_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            snap.id,
            origin.study_id,
            origin.record_id,
            project.id,
            tidy(project.program_id),
            snap.mapped(
                origin, "DE:Clinical Phase", custom.get("DE:Clinical Phase"), reference.PHASES
            ),
            snap.mapped(
                origin, "DE:Assay Type", custom.get("DE:Assay Type"), reference.ASSAY_TYPES
            ),
            tidy(custom.get("DE:Therapeutic Area")),
            snap.mapped(origin, "DE:CRO", custom.get("DE:CRO"), reference.ALIASES),
            status,
            start,
            planned_end,
            actual_end,
            project.percent_complete,
            project.name,
        ),
    )


def _store_milestones(
    snap: _Snapshot,
    tasks: Iterable[PortfolioTask],
    loaded: dict[str, _Origin],
    not_loaded: dict[str, _Origin],
) -> int:
    stored: set[str] = set()
    for task in tasks:
        record_id = snap.keep("task", task.id, task.source_record)
        study = loaded.get(task.project_id)
        if study is None:
            unplaced = not_loaded.get(task.project_id)
            origin = _Origin(record_id, task.id, unplaced.study_id if unplaced else None)
            detail = "its project record was not loaded as a study"
            snap.report(origin, "projectID", Problem.STUDY_NOT_LOADED, task.project_id, detail)
            continue

        origin = _Origin(record_id, task.id, study.study_id)
        if task.id in stored:
            detail = "an earlier record with this milestone ID was kept"
            snap.report(origin, "record", Problem.DUPLICATE_MILESTONE, task.id, detail)
            continue

        status = snap.mapped(origin, "status", task.status, reference.MILESTONE_STATUS)
        start = day(task.planned_start_date)
        planned_end = day(task.planned_completion_date)
        actual_end = day(task.actual_completion_date)
        snap.check_dates(
            origin,
            task.source_record,
            complete=status == "complete",
            start=start,
            planned_end=planned_end,
            actual_end=actual_end,
        )
        snap.conn.execute(
            "INSERT INTO milestones (snapshot_id, milestone_id, record_id, study_id, kind, status,"
            " planned_start, planned_end, actual_end, percent_complete, untrusted_note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                snap.id,
                task.id,
                record_id,
                study.study_id,
                snap.mapped(origin, "name", task.name, reference.MILESTONE_KINDS),
                status,
                start,
                planned_end,
                actual_end,
                task.percent_complete,
                task.untrusted_note,
            ),
        )
        stored.add(task.id)
    return len(stored)


def _store_samples(
    snap: _Snapshot, records: Iterable[SampleRecord], studies: set[str | None]
) -> set[str]:
    """Store counts for studies the portfolio has. Returns the studies matched."""
    matched: set[str] = set()
    for record in records:
        record_id = snap.keep("sample", record.record_id, record.source_record)
        study_id = study_key(record.study_ref)
        origin = _Origin(record_id, record.record_id, study_id)
        if study_id is None:
            detail = "the record cannot be matched without a study ID"
            snap.report(origin, "study_ref", Problem.UNUSABLE_STUDY_ID, record.study_ref, detail)
            continue
        if study_id not in studies:
            detail = "the portfolio has no such study"
            snap.report(origin, "study_ref", Problem.UNKNOWN_STUDY, record.study_ref, detail)
            continue
        if study_id in matched:
            detail = "an earlier record for this study was kept"
            snap.report(
                origin, "study_ref", Problem.DUPLICATE_SAMPLE_RECORD, record.study_ref, detail
            )
            continue

        expected, received, analyzed = (
            record.samples_expected,
            record.samples_received,
            record.samples_analyzed,
        )
        if not expected >= received >= analyzed:
            counts = f"expected {expected}, received {received}, analyzed {analyzed}"
            detail = "more received than expected, or more analyzed than received"
            snap.report(origin, "samples", Problem.COUNTS_OUT_OF_ORDER, counts, detail)
        shipped = day(record.last_shipment)
        if shipped and shipped > snap.as_of:
            detail = f"the data describes {snap.as_of}"
            snap.report(origin, "last_shipment", Problem.DATED_AFTER_SNAPSHOT, shipped, detail)
        snap.conn.execute(
            "INSERT INTO sample_counts (snapshot_id, study_id, record_id, source_id, expected,"
            " received, analyzed, last_shipment, tracking_state) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                snap.id,
                study_id,
                record_id,
                record.record_id,
                expected,
                received,
                analyzed,
                shipped,
                record.tracking_state,
            ),
        )
        matched.add(study_id)
    return matched
