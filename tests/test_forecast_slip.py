"""``forecast_slip``: the forecasts, their evidence, and what has none."""

from __future__ import annotations

from datetime import date

import pytest

from portfolio_agent.forecast.history import State
from portfolio_agent.query import (
    StoreNotReadyError,
    UnknownValueError,
    forecast_slip,
    overdue_milestones,
)

AS_OF = date(2026, 12, 1)


def _by_id(result):
    return {f.milestone_id: f for f in result.forecasts}


def test_every_open_milestone_is_forecast_or_explained(store):
    """Covers: M4-REQ-03a, M4-REQ-03d"""
    result = forecast_slip(store)
    still_open = {
        r[0]
        for r in store.execute(
            "SELECT milestone_id FROM current_milestones WHERE actual_end IS NULL"
        )
    }
    explained = {n.milestone_id for n in result.not_forecast}
    assert set(_by_id(result)) | explained == still_open
    assert not set(_by_id(result)) & explained
    assert result.count == len(result.forecasts)
    stalled = {f.milestone_id for f in result.forecasts if f.stalled}
    assert result.stalled_count == len(stalled) == 8
    reasons = {n.reason for n in result.not_forecast}
    assert "its study is stopped" in reasons
    waits = {r.split()[3].rstrip(",") for r in reasons if r.startswith("it waits on")}
    assert waits <= stalled


def test_forecasts_are_dated_ahead_and_ordered_by_risk(store):
    """Covers: M4-REQ-03a, M4-REQ-03b"""
    everything = forecast_slip(store).forecasts
    forecasts = [f for f in everything if not f.stalled]
    assert everything[-len(forecasts) :] == forecasts
    for f in forecasts:
        assert AS_OF < f.range_low <= f.predicted_end <= f.range_high
        assert f.predicted_slip_days == (f.predicted_end - f.planned_end).days
        assert 0 <= f.late_chance <= 1
    chances = [f.late_chance for f in forecasts]
    assert chances == sorted(chances, reverse=True)


def test_a_milestone_already_overdue_is_certain_to_be_late(store):
    """Covers: M4-REQ-03a"""
    forecasts = _by_id(forecast_slip(store))
    overdue = overdue_milestones(store).milestones
    assert overdue
    found = [forecasts[m.milestone_id] for m in overdue if m.milestone_id in forecasts]
    assert found
    assert {(f.late_chance, f.already_overdue) for f in found} == {(1.0, True)}


def test_stalled_work_is_named_with_a_reason_and_no_date(store):
    """History says nothing about work that has taken 12 times its plan.

    Covers: M4-REQ-05b
    """
    result = forecast_slip(store, study_id="ST-006")
    (stalled,) = result.forecasts
    assert stalled.stalled
    assert "11.9 times its planned 20 days" in stalled.stalled_reason
    assert stalled.predicted_end is stalled.range_low is stalled.range_high is None
    assert stalled.predicted_slip_days is None
    assert result.not_forecast
    for waiting in result.not_forecast:
        assert f"waits on {stalled.milestone_id}" in waiting.reason
    assert all(f.stalled_reason is None for f in forecast_slip(store).forecasts if not f.stalled)


def test_stalled_work_not_yet_due_has_no_chance_of_being_late(loaded, store):
    """No prediction is made, so no number is given either.

    Covers: M4-REQ-05b
    """
    loaded.execute(
        "UPDATE milestones SET actual_end = date(planned_start, '+' || CAST("
        " (julianday(planned_end) - julianday(planned_start)) * 0.2 AS INTEGER) || ' days')"
        " WHERE status = 'complete'"
    )
    found = [f for f in forecast_slip(store).forecasts if f.stalled and not f.already_overdue]
    assert found
    assert {f.late_chance for f in found} == {None}


def test_a_late_milestone_delays_the_ones_after_it(loaded, store):
    """Covers: M4-REQ-03b"""
    before = forecast_slip(store, study_id="ST-020")
    first, *later = sorted(before.forecasts, key=lambda f: f.planned_end)
    assert first.state is State.UNDER_WAY
    loaded.execute(
        "UPDATE milestones SET planned_start = date(planned_start, '-40 days'),"
        " planned_end = date(planned_end, '+60 days') WHERE milestone_id = ?",
        (first.milestone_id,),
    )
    after = _by_id(forecast_slip(store, study_id="ST-020"))
    assert after[first.milestone_id].predicted_end > first.predicted_end
    assert all(after[f.milestone_id].predicted_end > f.predicted_end for f in later)


def test_a_forecast_shows_what_it_rests_on(store):
    """Covers: M4-REQ-03c"""
    result = forecast_slip(store, cro="CRO-01")
    finished = store.execute(
        "SELECT count(*) FROM current_milestones JOIN current_studies s USING (study_id)"
        " WHERE s.cro_id = 'CRO-01' AND current_milestones.actual_end IS NOT NULL"
    ).fetchone()[0]
    assert result.forecasts
    for f in result.forecasts:
        assert f.evidence.cro_effect.finished == finished
        assert f.evidence.kind_effect.finished > 0
        assert f.evidence.pair_effect.finished <= f.evidence.kind_effect.finished
        assert f.evidence.planned_days > 0
        assert (f.evidence.days_so_far > 0) == (f.state is State.UNDER_WAY)
    assert (result.trained_on_finished, result.trained_on_under_way) == (118, 8)


def test_stopped_studies_teach_nothing_and_get_no_forecast(loaded, store):
    """Covers: M4-REQ-02b, M4-REQ-03d"""
    before = forecast_slip(store)
    study = next(
        f.study_id for f in before.forecasts if f.state is State.UNDER_WAY and not f.stalled
    )
    loaded.execute("UPDATE studies SET status = 'stopped' WHERE study_id = ?", (study,))
    after = forecast_slip(store)
    assert after.trained_on_under_way == before.trained_on_under_way - 1
    assert after.trained_on_finished == before.trained_on_finished
    assert study not in {f.study_id for f in after.forecasts}
    assert study in {n.study_id for n in after.not_forecast}


def test_studies_on_hold_are_forecast_and_marked(store):
    """Covers: M4-REQ-02b"""
    assert "on_hold" in {f.study_status for f in forecast_slip(store).forecasts}


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("planned_end = NULL", "planned dates are missing"),
        ("planned_end = planned_start", "planned dates are missing"),
        ("planned_start = NULL", "no planned start"),
        ("status = 'complete'", "contradict each other"),
    ],
)
def test_a_milestone_that_cannot_be_forecast_says_why(loaded, store, change, reason):
    """Covers: M4-REQ-03d, ADR-0005"""
    chosen = next(
        f.milestone_id for f in forecast_slip(store).forecasts if f.state is State.UNDER_WAY
    )
    loaded.execute(f"UPDATE milestones SET {change} WHERE milestone_id = ?", (chosen,))
    result = forecast_slip(store, milestone_id=chosen)
    assert result.count == 0
    assert reason in result.not_forecast[0].reason


def test_milestones_after_one_that_cannot_be_forecast_are_not_guessed(loaded, store):
    """Covers: M4-REQ-03d"""
    first = min(forecast_slip(store, study_id="ST-020").forecasts, key=lambda f: f.planned_end)
    loaded.execute(
        "UPDATE milestones SET planned_end = NULL WHERE milestone_id = ?", (first.milestone_id,)
    )
    result = forecast_slip(store, study_id="ST-020")
    assert result.count == 0
    assert "an earlier milestone in the study cannot be forecast" in {
        n.reason for n in result.not_forecast
    }


def test_a_finished_milestone_is_explained_only_when_asked_for(store):
    """Covers: M4-REQ-03d"""
    (asked,) = forecast_slip(store, milestone_id="TASK-00001").not_forecast
    assert asked.reason == "it is already finished"
    assert "TASK-00001" not in {n.milestone_id for n in forecast_slip(store).not_forecast}


def test_an_unknown_name_is_an_error(store):
    """Covers: M4-REQ-03a"""
    for arguments in ({"milestone_id": "TASK-9"}, {"study_id": "ST-999"}, {"cro": "Nobody"}):
        with pytest.raises(UnknownValueError):
            forecast_slip(store, **arguments)


def test_no_history_is_refused_rather_than_guessed(loaded, store):
    """Covers: M4-REQ-03a, ADR-0005"""
    loaded.execute("UPDATE milestones SET status = 'in_progress', actual_end = NULL")
    with pytest.raises(StoreNotReadyError, match="nothing to forecast"):
        forecast_slip(store)
