"""Every question the store can answer, each one a function over SQL.

Numbers are computed here and nowhere later (ADR-0002). The definitions of
due, finished, on time, overdue and backlog are in
``specs/m3-query-layer/design.md``.

Arguments are validated on the way in, because from M5 a model supplies them.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from datetime import date
from typing import Any, Literal

from pydantic import ConfigDict, validate_call

from portfolio_agent.query import models as m
from portfolio_agent.query.connection import one_state
from portfolio_agent.query.errors import (
    DateNotCoveredError,
    MismatchError,
    StoreNotReadyError,
    UnknownValueError,
)
from portfolio_agent.standardize.mapping import study_key, tidy

GroupBy = Literal["program", "cro", "assay_type"]

checked = validate_call(config=ConfigDict(arbitrary_types_allowed=True))

_STUDY = """
SELECT s.study_id, s.program_id, s.phase, s.assay_type, s.therapeutic_area, s.cro_id,
       c.canonical_name AS cro, s.status, s.planned_start, s.planned_end, s.actual_end,
       s.percent_complete
FROM current_studies s LEFT JOIN cros c USING (cro_id)
"""

# "IS NOT" rather than "<>", so a milestone or study whose status could not be
# mapped is included. A milestone marked complete with no end date is a quality
# issue, not an overdue one.
_OVERDUE = """
SELECT mi.milestone_id, mi.study_id, s.status AS study_status, s.cro_id,
       c.canonical_name AS cro, mi.kind, mi.status, mi.planned_end,
       CAST(julianday(:as_of) - julianday(mi.planned_end) AS INTEGER) AS days_overdue
FROM current_milestones mi
JOIN current_studies s USING (study_id)
LEFT JOIN cros c USING (cro_id)
WHERE mi.planned_end < :as_of
  AND (mi.actual_end > :as_of OR (mi.actual_end IS NULL AND mi.status IS NOT 'complete'))
  AND s.status IS NOT 'stopped'
"""

# Every milestone with a known outcome: finished, or overdue. One whose
# outcome is unknown, such as complete with no end date, is a quality issue
# and in neither half.
_OUTCOMES = f"""
SELECT study_id, kind, planned_end < :as_of AS due,
       julianday(actual_end) - julianday(planned_end) AS slip,
       julianday(actual_end) - julianday(planned_start) AS duration
FROM current_milestones
WHERE status = 'complete' AND actual_end <= :as_of AND planned_end IS NOT NULL
UNION ALL
SELECT study_id, kind, 1, NULL, NULL FROM ({_OVERDUE})
"""

# slip is NULL for overdue work, so it counts as due and never as on time.
_PERFORMANCE = """
       count(CASE WHEN due THEN 1 END) AS due,
       count(CASE WHEN due AND slip <= 0 THEN 1 END) AS on_time,
       round(avg(CASE WHEN due THEN coalesce(slip <= 0, 0) END), 3) AS on_time_rate,
       count(slip) AS finished,
       count(CASE WHEN slip <= 0 THEN 1 END) AS finished_on_time,
       round(avg(slip <= 0), 3) AS on_time_rate_of_finished,
       round(avg(slip), 1) AS average_slip_days
"""

# max(0, ...) so that one study with impossible counts, which is reported as a
# quality issue, does not cancel another study's real backlog.
_SAMPLES = """
SELECT s.study_id, s.cro_id, c.canonical_name AS cro, n.expected, n.received, n.analyzed,
       max(0, n.expected - n.received) AS awaiting_receipt,
       max(0, n.received - n.analyzed) AS awaiting_analysis,
       n.last_shipment, n.tracking_state
FROM current_sample_counts n
JOIN current_studies s USING (study_id)
LEFT JOIN cros c USING (cro_id)
"""

_ISSUE = """
SELECT source_id, study_id, field, problem, raw_value AS untrusted_raw_value,
       detail AS untrusted_detail
"""


def _rows(conn: sqlite3.Connection, sql: str, **values: object) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(sql, values)]


def data_date(conn: sqlite3.Connection) -> date:
    """The date the portfolio data describes."""
    row = conn.execute("SELECT as_of FROM current_snapshots WHERE kind = 'portfolio'").fetchone()
    if row is None:
        raise StoreNotReadyError("the store holds no data; run `bpa standardize` first")
    return date.fromisoformat(row["as_of"])


def _measured_at(conn: sqlite3.Connection, asked: date | None) -> date:
    """The date to measure at, refused outside what the data covers.

    Before the first planned start every count is zero, which would read as a
    portfolio with nothing late.
    """
    last = data_date(conn)
    if asked is None:
        return last
    first = conn.execute(
        "SELECT min(planned_start) FROM (SELECT planned_start FROM current_studies"
        " UNION ALL SELECT planned_start FROM current_milestones)"
    ).fetchone()[0]
    if asked > last or (first is not None and asked < date.fromisoformat(first)):
        raise DateNotCoveredError(asked.isoformat(), first or last.isoformat(), last.isoformat())
    return asked


def find_cro(conn: sqlite3.Connection, value: str) -> str:
    """The ID for a CRO given by ID or known spelling. Never the nearest one."""
    wanted = tidy(value)
    row = conn.execute(
        "SELECT cro_id FROM cros WHERE cro_id = :v"
        " UNION SELECT cro_id FROM cro_aliases WHERE alias = :v",
        {"v": wanted},
    ).fetchone()
    if row is None:
        names = [r["canonical_name"] for r in conn.execute("SELECT canonical_name FROM cros")]
        raise UnknownValueError("CRO", value, names)
    return row["cro_id"]


def find_study(conn: sqlite3.Connection, value: str) -> str:
    known = [r["study_id"] for r in conn.execute("SELECT study_id FROM current_studies")]
    study_id = study_key(value)
    if study_id not in known:
        raise UnknownValueError("study", value, known)
    return study_id


def check_study_cro(conn: sqlite3.Connection, study_id: str, cro_id: str) -> None:
    """Refuse a study and a CRO that do not belong together."""
    own_id, own_name = conn.execute(
        "SELECT s.cro_id, c.canonical_name FROM current_studies s LEFT JOIN cros c USING (cro_id)"
        " WHERE s.study_id = ?",
        (study_id,),
    ).fetchone()
    if own_id is None:
        raise MismatchError(
            f"the CRO of study {study_id} is not known, so it cannot be matched to {cro_id};"
            " ask about the study without a CRO"
        )
    if own_id != cro_id:
        raise MismatchError(f"study {study_id} is run by {own_name} ({own_id}), not by {cro_id}")


# Column names come from this table and never from the caller.
_FILTERS = {
    "program": "program_id",
    "phase": "phase",
    "assay_type": "assay_type",
    "status": "status",
}


def _check_filter(conn: sqlite3.Connection, name: str, value: str) -> None:
    column = _FILTERS[name]
    known = [
        r[0]
        for r in conn.execute(
            f"SELECT DISTINCT {column} FROM current_studies WHERE {column} IS NOT NULL"
        )
    ]
    if value not in known:
        raise UnknownValueError(name.replace("_", " "), value, known)


@checked
def list_studies(
    conn: sqlite3.Connection,
    *,
    program: str | None = None,
    phase: str | None = None,
    cro: str | None = None,
    assay_type: str | None = None,
    status: str | None = None,
) -> m.StudyList:
    """Studies matching every filter given, or all of them."""
    with one_state(conn):
        as_of = data_date(conn)
        filters = {"program": program, "phase": phase, "assay_type": assay_type, "status": status}
        for name, value in filters.items():
            if value is not None:
                _check_filter(conn, name, value)
        found = _rows(
            conn,
            _STUDY + " WHERE (:program IS NULL OR s.program_id = :program)"
            " AND (:phase IS NULL OR s.phase = :phase)"
            " AND (:assay_type IS NULL OR s.assay_type = :assay_type)"
            " AND (:status IS NULL OR s.status = :status)"
            " AND (:cro IS NULL OR s.cro_id = :cro) ORDER BY s.study_id",
            **filters,
            cro=None if cro is None else find_cro(conn, cro),
        )
    return m.StudyList(as_of=as_of, count=len(found), studies=found)


@checked
def get_study(conn: sqlite3.Connection, study_id: str) -> m.StudyDetail:
    """One study with its milestones and what could not be mapped in it."""
    with one_state(conn):
        as_of = data_date(conn)
        found = find_study(conn, study_id)
        (study,) = _rows(conn, _STUDY + " WHERE s.study_id = :id", id=found)
        (source,) = _rows(
            conn,
            "SELECT source_id, untrusted_name FROM current_studies WHERE study_id = :id",
            id=found,
        )
        milestones = _rows(
            conn,
            "SELECT milestone_id, kind, status, planned_start, planned_end, actual_end,"
            " percent_complete, untrusted_note FROM current_milestones"
            " WHERE study_id = :id ORDER BY planned_end, milestone_id",
            id=found,
        )
        issues = _rows(
            conn,
            _ISSUE + " FROM current_quality_issues WHERE study_id = :id ORDER BY issue_id",
            id=found,
        )
    return m.StudyDetail(
        as_of=as_of, study=study, **source, milestones=milestones, quality_issues=issues
    )


def _overdue(conn: sqlite3.Connection, as_of: date, cro_id: str | None) -> list[m.OverdueMilestone]:
    found = _rows(
        conn,
        _OVERDUE + " AND (:cro IS NULL OR s.cro_id = :cro)"
        " ORDER BY days_overdue DESC, mi.milestone_id",
        as_of=as_of.isoformat(),
        cro=cro_id,
    )
    return [m.OverdueMilestone(**row) for row in found]


@checked
def overdue_milestones(
    conn: sqlite3.Connection, *, as_of: date | None = None, cro: str | None = None
) -> m.OverdueList:
    """Unfinished milestones past their planned end, longest overdue first."""
    with one_state(conn):
        measured = _measured_at(conn, as_of)
        found = _overdue(conn, measured, None if cro is None else find_cro(conn, cro))
    return m.OverdueList(as_of=measured, count=len(found), milestones=found)


def _samples(
    conn: sqlite3.Connection, *, study_id: str | None = None, cro_id: str | None = None
) -> tuple[m.SampleTotals, list[m.SampleCount], list[str]]:
    where = " WHERE (:study IS NULL OR s.study_id = :study) AND (:cro IS NULL OR s.cro_id = :cro)"
    chosen = {"study": study_id, "cro": cro_id}
    records = _rows(conn, _SAMPLES + where + " ORDER BY s.study_id", **chosen)
    (totals,) = _rows(
        conn,
        "SELECT total(expected) AS expected, total(received) AS received,"
        " total(analyzed) AS analyzed, total(awaiting_receipt) AS awaiting_receipt,"
        f" total(awaiting_analysis) AS awaiting_analysis FROM ({_SAMPLES + where})",
        **chosen,
    )
    missing = _rows(
        conn,
        "SELECT s.study_id FROM current_studies s"
        + where
        + " AND s.study_id NOT IN (SELECT study_id FROM current_sample_counts)"
        " ORDER BY s.study_id",
        **chosen,
    )
    return (
        m.SampleTotals(**totals),
        [m.SampleCount(**row) for row in records],
        [row["study_id"] for row in missing],
    )


@checked
def sample_status(
    conn: sqlite3.Connection, *, study_id: str | None = None, cro: str | None = None
) -> m.SampleStatus:
    """Sample counts and backlog for a study, a CRO, or everything."""
    with one_state(conn):
        as_of = data_date(conn)
        chosen_study = None if study_id is None else find_study(conn, study_id)
        chosen_cro = None if cro is None else find_cro(conn, cro)
        if chosen_study is not None and chosen_cro is not None:
            check_study_cro(conn, chosen_study, chosen_cro)
        totals, records, missing = _samples(conn, study_id=chosen_study, cro_id=chosen_cro)
    return m.SampleStatus(
        as_of=as_of,
        count=len(records),
        totals=totals,
        records=records,
        studies_without_a_record=missing,
    )


@checked
def cro_scorecard(conn: sqlite3.Connection, cro: str, *, as_of: date | None = None) -> m.Scorecard:
    """Everything an oversight conversation with one CRO would start from."""
    with one_state(conn):
        measured = _measured_at(conn, as_of)
        cro_id = find_cro(conn, cro)
        chosen = {"cro": cro_id, "as_of": measured.isoformat()}
        name = conn.execute(
            "SELECT canonical_name FROM cros WHERE cro_id = ?", (cro_id,)
        ).fetchone()[0]
        statuses = _rows(
            conn,
            "SELECT coalesce(status, 'not mapped') AS status, count(*) AS n"
            " FROM current_studies WHERE cro_id = :cro GROUP BY 1 ORDER BY 1",
            cro=cro_id,
        )
        outcomes = (
            f"WITH outcomes AS (SELECT o.* FROM ({_OUTCOMES}) o"
            " JOIN current_studies s USING (study_id) WHERE s.cro_id = :cro)"
        )
        (performance,) = _rows(conn, f"{outcomes} SELECT {_PERFORMANCE} FROM outcomes", **chosen)
        # The median is the mean of the middle one or two durations.
        by_kind = _rows(
            conn,
            f"{outcomes}, ranked AS ("
            " SELECT kind, duration, row_number() OVER (PARTITION BY kind ORDER BY duration) AS r,"
            " count(*) OVER (PARTITION BY kind) AS n FROM outcomes WHERE duration IS NOT NULL"
            "), medians AS ("
            " SELECT kind, round(avg(duration), 1) AS days FROM ranked"
            " WHERE r IN ((n + 1) / 2, (n + 2) / 2) GROUP BY kind)"
            f" SELECT kind, {_PERFORMANCE},"
            " (SELECT days FROM medians WHERE medians.kind IS outcomes.kind)"
            " AS median_days_from_planned_start"
            " FROM outcomes GROUP BY kind ORDER BY kind",
            **chosen,
        )
        overdue = _overdue(conn, measured, cro_id)
        totals, _, missing = _samples(conn, cro_id=cro_id)
        issues = _rows(
            conn,
            "SELECT problem, count(*) AS n FROM current_quality_issues"
            " JOIN current_studies s USING (study_id) WHERE s.cro_id = :cro"
            " GROUP BY problem ORDER BY problem",
            cro=cro_id,
        )
    by_status = {row["status"]: row["n"] for row in statuses}
    return m.Scorecard(
        as_of=measured,
        cro_id=cro_id,
        cro=name,
        studies=sum(by_status.values()),
        studies_by_status=by_status,
        performance=performance,
        by_kind=by_kind,
        overdue_count=len(overdue),
        overdue=overdue,
        samples=totals,
        studies_without_a_sample_record=missing,
        quality_issues={row["problem"]: row["n"] for row in issues},
    )


_GROUPS: dict[GroupBy, str] = {
    "program": "program_id",
    "cro": "cro_id",
    "assay_type": "assay_type",
}


@checked
def portfolio_summary(
    conn: sqlite3.Connection, group_by: GroupBy, *, as_of: date | None = None
) -> m.Summary:
    """The portfolio by program, CRO or assay type, one row each.

    Each measure is totaled per study before studies are grouped, so joining
    several of them cannot count a study twice.
    """
    column = _GROUPS[group_by]
    name = "max(c.canonical_name)" if group_by == "cro" else f"s.{column}"
    with one_state(conn):
        measured = _measured_at(conn, as_of)
        rows = _rows(
            conn,
            f"""
            WITH per_study AS (
                SELECT study_id, total(due) AS due, count(slip) AS finished,
                       count(CASE WHEN due AND slip <= 0 THEN 1 END) AS on_time,
                       count(CASE WHEN slip <= 0 THEN 1 END) AS finished_on_time,
                       total(slip) AS slip
                FROM ({_OUTCOMES}) GROUP BY study_id
            ),
            late AS (SELECT study_id, count(*) AS n FROM ({_OVERDUE}) GROUP BY study_id),
            backlog AS (SELECT study_id, awaiting_analysis AS n FROM ({_SAMPLES})),
            issues AS (
                SELECT study_id, count(*) AS n FROM current_quality_issues GROUP BY study_id
            )
            SELECT s.{column} AS "group", {name} AS name,
                   count(*) AS studies,
                   count(CASE WHEN s.status = 'active' THEN 1 END) AS active_studies,
                   total(p.due) AS due,
                   total(p.on_time) AS on_time,
                   round(sum(p.on_time) / total(p.due), 3) AS on_time_rate,
                   total(p.finished) AS finished,
                   total(p.finished_on_time) AS finished_on_time,
                   round(sum(p.finished_on_time) / total(p.finished), 3)
                       AS on_time_rate_of_finished,
                   round(sum(p.slip) / total(p.finished), 1) AS average_slip_days,
                   total(late.n) AS overdue_milestones,
                   total(backlog.n) AS samples_awaiting_analysis,
                   total(issues.n) AS quality_issues
            FROM current_studies s
            LEFT JOIN cros c USING (cro_id)
            LEFT JOIN per_study p USING (study_id)
            LEFT JOIN late USING (study_id)
            LEFT JOIN backlog USING (study_id)
            LEFT JOIN issues USING (study_id)
            GROUP BY s.{column}
            ORDER BY s.{column} IS NULL, s.{column}
            """,
            as_of=measured.isoformat(),
        )
        studies = conn.execute("SELECT count(*) FROM current_studies").fetchone()[0]
    return m.Summary(as_of=measured, group_by=group_by, studies=studies, rows=rows)


@checked
def data_quality_report(
    conn: sqlite3.Connection, *, snapshot_id: int | None = None
) -> m.QualityReport:
    """What standardization could not map, in the newest load or one snapshot."""
    with one_state(conn):
        as_of = data_date(conn)
        snapshots = _rows(conn, "SELECT snapshot_id FROM current_snapshots ORDER BY snapshot_id")
        chosen = [row["snapshot_id"] for row in snapshots]
        if snapshot_id is not None:
            known = {
                row["snapshot_id"]: row["as_of"]
                for row in conn.execute("SELECT snapshot_id, as_of FROM snapshots")
            }
            if snapshot_id not in known:
                raise UnknownValueError("snapshot", str(snapshot_id), map(str, known))
            chosen, as_of = [snapshot_id], date.fromisoformat(known[snapshot_id])
        where = (
            " FROM quality_issues WHERE snapshot_id IN (SELECT value FROM json_each(:snapshots))"
        )
        within = {"snapshots": json.dumps(chosen)}
        issues = _rows(conn, _ISSUE + where + " ORDER BY issue_id", **within)
        counts = _rows(
            conn,
            "SELECT problem, count(*) AS n" + where + " GROUP BY problem ORDER BY problem",
            **within,
        )
    return m.QualityReport(
        as_of=as_of,
        snapshot_ids=chosen,
        count=len(issues),
        by_problem={row["problem"]: row["n"] for row in counts},
        issues=issues,
    )


# The questions answered in SQL. The package adds forecast_slip.
SQL_QUERIES: dict[str, Callable[..., m.Result]] = {
    f.__name__: f
    for f in (
        list_studies,
        get_study,
        cro_scorecard,
        sample_status,
        overdue_milestones,
        portfolio_summary,
        data_quality_report,
    )
}
