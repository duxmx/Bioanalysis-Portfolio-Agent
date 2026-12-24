"""CRO oversight and portfolio figures, checked against plain Python.

The expected values are worked out here from the rows, with no SQL
aggregation, so a mistake in a query cannot agree with itself.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median

import pytest

from portfolio_agent.query import (
    DateNotCoveredError,
    cro_scorecard,
    overdue_milestones,
    portfolio_summary,
)

AS_OF = date(2026, 12, 1)
DATES = [AS_OF, date(2026, 6, 1)]
CROS = [f"CRO-0{n}" for n in range(1, 9)]


def _day(value):
    return None if value is None else date.fromisoformat(value)


@pytest.fixture
def data(store):
    studies = {r["study_id"]: dict(r) for r in store.execute("SELECT * FROM current_studies")}
    milestones = [dict(r) for r in store.execute("SELECT * FROM current_milestones")]
    for row in milestones:
        for column in ("planned_start", "planned_end", "actual_end"):
            row[column] = _day(row[column])
        row["study"] = studies[row["study_id"]]
    return studies, milestones


def _finished(milestones, as_of):
    return [
        x
        for x in milestones
        if x["status"] == "complete"
        and x["actual_end"]
        and x["actual_end"] <= as_of
        and x["planned_end"]
    ]


def _overdue(milestones, as_of):
    return [
        x
        for x in milestones
        if x["planned_end"]
        and x["planned_end"] < as_of
        and (x["actual_end"] > as_of if x["actual_end"] else x["status"] != "complete")
        and x["study"]["status"] != "stopped"
    ]


def _slip(x):
    return (x["actual_end"] - x["planned_end"]).days


def _rate(part, whole):
    return pytest.approx(part / whole, abs=0.00051) if whole else None


def _check(performance, milestones, as_of):
    finished = _finished(milestones, as_of)
    due = [x for x in finished if x["planned_end"] < as_of]
    on_time = sum(_slip(x) <= 0 for x in due)
    due_count = len(due) + len(_overdue(milestones, as_of))
    assert (performance.due, performance.on_time) == (due_count, on_time)
    assert performance.on_time_rate == _rate(on_time, due_count)

    slips = [_slip(x) for x in finished]
    finished_on_time = sum(s <= 0 for s in slips)
    assert (performance.finished, performance.finished_on_time) == (len(slips), finished_on_time)
    assert performance.on_time_rate_of_finished == _rate(finished_on_time, len(slips))
    assert performance.average_slip_days == (
        pytest.approx(mean(slips), abs=0.051) if slips else None
    )


@pytest.mark.parametrize("as_of", DATES)
def test_overdue_milestones_match_an_independent_count(store, data, as_of):
    """Covers: M3-REQ-03a, M3-REQ-05a, M3-REQ-05c"""
    result = overdue_milestones(store, as_of=as_of)
    expected = {
        x["milestone_id"]: (as_of - x["planned_end"]).days for x in _overdue(data[1], as_of)
    }
    assert expected
    assert {x.milestone_id: x.days_overdue for x in result.milestones} == expected
    assert (result.as_of, result.count) == (as_of, len(expected))
    days = [x.days_overdue for x in result.milestones]
    assert days == sorted(days, reverse=True)


def test_overdue_leaves_out_stopped_studies_and_marks_those_on_hold(store, data):
    """Covers: M3-REQ-03a"""
    statuses = {x.study_status for x in overdue_milestones(store).milestones}
    assert statuses == {"active", "on_hold"}
    late_and_open = [x for x in data[1] if x["status"] != "complete" and x["planned_end"] < AS_OF]
    assert "stopped" in {x["study"]["status"] for x in late_and_open}


def test_a_milestone_due_on_the_date_itself_is_not_overdue(store, data):
    """Covers: M3-REQ-03a"""
    due = next(x for x in _overdue(data[1], AS_OF) if x["actual_end"] is None)
    for offset, expected in ((0, False), (1, True)):
        asked = due["planned_end"] + timedelta(days=offset)
        found = {x.milestone_id for x in overdue_milestones(store, as_of=asked).milestones}
        assert (due["milestone_id"] in found) is expected


def test_complete_without_an_end_date_is_not_called_overdue(loaded, store):
    """It is a contradiction, and the quality report already says so.

    Covers: M3-REQ-03a
    """
    found = overdue_milestones(store)
    loaded.execute(
        "UPDATE milestones SET status = 'complete' WHERE milestone_id = ?",
        (found.milestones[0].milestone_id,),
    )
    assert overdue_milestones(store).count == found.count - 1


def test_an_unmapped_status_still_counts_as_overdue(loaded, store):
    """Covers: M3-REQ-03a, ADR-0005"""
    found = overdue_milestones(store)
    loaded.execute(
        "UPDATE milestones SET status = NULL WHERE milestone_id = ?",
        (found.milestones[0].milestone_id,),
    )
    assert overdue_milestones(store).count == found.count


@pytest.mark.parametrize("as_of", DATES)
@pytest.mark.parametrize("cro", CROS)
def test_a_scorecard_matches_an_independent_calculation(store, data, cro, as_of):
    """Covers: M3-REQ-03b, M3-REQ-05a"""
    studies, milestones = data
    card = cro_scorecard(store, cro, as_of=as_of)
    own = [x for x in milestones if x["study"]["cro_id"] == cro]
    ids = {s["study_id"] for s in studies.values() if s["cro_id"] == cro}
    finished = _finished(own, as_of)

    assert card.studies == sum(card.studies_by_status.values()) == len(ids)
    _check(card.performance, own, as_of)
    by_kind = defaultdict(list)
    for x in finished:
        by_kind[x["kind"]].append(x)
    late_kinds = {x["kind"] for x in _overdue(own, as_of)}
    assert {row.kind for row in card.by_kind} == set(by_kind) | late_kinds
    for row in card.by_kind:
        _check(row, [x for x in own if x["kind"] == row.kind], as_of)
        durations = [(x["actual_end"] - x["planned_start"]).days for x in by_kind[row.kind]]
        assert row.median_days_from_planned_start == (
            pytest.approx(median(durations), abs=0.051) if durations else None
        )
    assert {x.milestone_id for x in card.overdue} == {
        x["milestone_id"] for x in _overdue(own, as_of)
    }
    assert card.overdue_count == len(card.overdue)

    counts = [
        r for r in store.execute("SELECT * FROM current_sample_counts") if r["study_id"] in ids
    ]
    assert card.samples.awaiting_analysis == sum(r["received"] - r["analyzed"] for r in counts)
    assert len(card.studies_without_a_sample_record) == len(ids) - len(counts)
    issues = [r for r in store.execute("SELECT * FROM quality_issues") if r["study_id"] in ids]
    assert sum(card.quality_issues.values()) == len(issues)


@pytest.mark.parametrize("as_of", DATES)
@pytest.mark.parametrize(
    ("group_by", "column"),
    [("program", "program_id"), ("cro", "cro_id"), ("assay_type", "assay_type")],
)
def test_a_summary_matches_an_independent_calculation(store, data, group_by, column, as_of):
    """Covers: M3-REQ-04a, M3-REQ-05a"""
    studies, milestones = data
    result = portfolio_summary(store, group_by, as_of=as_of)
    counts = {r["study_id"]: r for r in store.execute("SELECT * FROM current_sample_counts")}
    issues = [r["study_id"] for r in store.execute("SELECT study_id FROM quality_issues")]
    assert {row.group for row in result.rows} == {s[column] for s in studies.values()}
    for row in result.rows:
        own = [s for s in studies.values() if s[column] == row.group]
        ids = {s["study_id"] for s in own}
        mine = [x for x in milestones if x["study_id"] in ids]
        assert row.studies == len(own)
        assert row.active_studies == sum(s["status"] == "active" for s in own)
        _check(row, mine, as_of)
        assert row.overdue_milestones == len(_overdue(mine, as_of))
        assert row.samples_awaiting_analysis == sum(
            counts[i]["received"] - counts[i]["analyzed"] for i in ids if i in counts
        )
        assert row.quality_issues == sum(i in ids for i in issues)


def test_a_study_with_no_cro_is_counted_and_not_dropped(store):
    """Covers: M3-REQ-04a, ADR-0005"""
    result = portfolio_summary(store, "cro")
    assert sum(row.studies for row in result.rows) == result.studies == 40
    (unmapped,) = [row for row in result.rows if row.group is None]
    assert (unmapped.studies, unmapped.name) == (1, None)


def test_overdue_work_lowers_the_headline_rate_and_not_the_other(store):
    """Nobody improves a rate by leaving late work unfinished.

    Covers: M3-REQ-05b
    """
    rows = portfolio_summary(store, "cro").rows
    late = [row for row in rows if row.overdue_milestones]
    assert late
    for row in late:
        assert row.due == row.finished + row.overdue_milestones
        assert row.on_time_rate < row.on_time_rate_of_finished


def test_work_finished_before_it_was_due_is_not_yet_in_the_headline_rate(loaded, store):
    """Covers: M3-REQ-05b"""
    before = cro_scorecard(store, "CRO-01").performance
    loaded.execute(
        "UPDATE milestones SET status = 'complete', actual_end = '2026-11-30' WHERE milestone_id ="
        " (SELECT milestone_id FROM current_milestones JOIN current_studies s USING (study_id)"
        "  WHERE s.cro_id = 'CRO-01' AND current_milestones.planned_end > '2026-12-01' LIMIT 1)"
    )
    after = cro_scorecard(store, "CRO-01").performance
    assert (after.due, after.on_time) == (before.due, before.on_time)
    assert after.finished_on_time == before.finished_on_time + 1


def test_a_milestone_with_an_unknown_outcome_is_not_counted_either_way(loaded, store):
    """Complete, but nobody recorded when.

    Covers: M3-REQ-05b, ADR-0005
    """
    before = cro_scorecard(store, "CRO-01").performance
    loaded.execute(
        "UPDATE milestones SET actual_end = NULL WHERE milestone_id ="
        " (SELECT milestone_id FROM current_milestones JOIN current_studies s USING (study_id)"
        "  WHERE s.cro_id = 'CRO-01' AND current_milestones.status = 'complete' LIMIT 1)"
    )
    after = cro_scorecard(store, "CRO-01").performance
    assert (after.due, after.finished) == (before.due - 1, before.finished - 1)


def _first_day(store):
    (first,) = store.execute(
        "SELECT min(planned_start) FROM (SELECT planned_start FROM current_milestones"
        " UNION ALL SELECT planned_start FROM current_studies)"
    ).fetchone()
    return date.fromisoformat(first)


def test_a_date_before_the_data_is_refused(store):
    """Every count would be zero, as if nothing were late.

    Covers: M6-REQ-01a
    """
    first = _first_day(store)
    for ask in (
        lambda day: overdue_milestones(store, as_of=day),
        lambda day: cro_scorecard(store, "CRO-01", as_of=day),
        lambda day: portfolio_summary(store, "cro", as_of=day),
    ):
        assert ask(first).as_of == first
        with pytest.raises(DateNotCoveredError, match=f"covers {first} to 2026-12-01"):
            ask(first - timedelta(days=1))


def test_a_rate_is_empty_when_nothing_has_finished(store):
    """Zero would say every milestone was late.

    Covers: M3-REQ-05b
    """
    long_ago = _first_day(store)
    card = cro_scorecard(store, "CRO-01", as_of=long_ago)
    assert (card.performance.due, card.performance.on_time_rate) == (0, None)
    assert card.performance.on_time_rate_of_finished is None
    assert card.by_kind == []
    for row in portfolio_summary(store, "program", as_of=long_ago).rows:
        assert (row.due, row.on_time_rate, row.average_slip_days) == (0, None, None)


def test_answers_default_to_the_datas_own_date(store):
    """Covers: M3-REQ-05c"""
    assert overdue_milestones(store) == overdue_milestones(store, as_of=AS_OF)
    assert portfolio_summary(store, "cro").as_of == cro_scorecard(store, "CRO-01").as_of == AS_OF


def test_a_date_after_the_data_is_refused(store):
    """Covers: M3-REQ-05c"""
    tomorrow = AS_OF + timedelta(days=1)
    for ask in (
        lambda: overdue_milestones(store, as_of=tomorrow),
        lambda: cro_scorecard(store, "CRO-01", as_of=tomorrow),
        lambda: portfolio_summary(store, "cro", as_of=tomorrow),
    ):
        with pytest.raises(DateNotCoveredError, match="to 2026-12-01 and says nothing"):
            ask()
