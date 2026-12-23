"""The backtest sees only what was known at each cutoff (M4-REQ-04)."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from portfolio_agent.cli import main
from portfolio_agent.forecast.backtest import (
    FULL,
    PLAN,
    Forecast,
    _score,
    cutoffs,
    forecasts_at,
    run_backtest,
)
from portfolio_agent.forecast.history import read_milestones
from portfolio_agent.forecast.report import as_markdown

AS_OF = date(2026, 12, 1)


@pytest.fixture
def milestones(store):
    return read_milestones(store)


def _figures(forecasts):
    return [
        (f.milestone.milestone_id, f.method, f.predicted, f.low, f.high, f.late_chance)
        for f in forecasts
    ]


@pytest.mark.parametrize("cutoff", [date(2025, 7, 1), date(2026, 2, 1), date(2026, 9, 1)])
def test_changing_everything_after_a_cutoff_changes_no_forecast(milestones, cutoff):
    """Later finishes, later plans and today's statuses are scrambled.

    A later milestone's planned start is the day the one before it finished,
    so using that plan would give the answer away.

    Covers: M4-REQ-04a, ADR-0010
    """
    rng = random.Random(3)
    scrambled = []
    for m in milestones:
        m = replace(m, study_status=rng.choice(["active", "stopped", "on_hold", None]))
        if m.planned_start > cutoff:
            m = replace(
                m,
                planned_start=cutoff + timedelta(days=rng.randrange(1, 900)),
                planned_end=None,
                actual_end=None,
            )
        elif m.actual_end is None or m.actual_end > cutoff:
            later = cutoff + timedelta(days=rng.randrange(1, 900))
            m = replace(m, actual_end=rng.choice([later, None]))
        scrambled.append(m)
    assert scrambled != milestones
    before = _figures(forecasts_at(milestones, cutoff))
    assert before
    assert _figures(forecasts_at(scrambled, cutoff)) == before


def test_no_forecast_is_for_a_date_already_past(milestones):
    """Covers: M4-REQ-03b, M4-REQ-04b"""
    for cutoff in cutoffs(milestones, AS_OF):
        for f in forecasts_at(milestones, cutoff):
            assert f.predicted > cutoff
            if f.method != PLAN:
                assert cutoff < f.low <= f.predicted <= f.high


def test_every_method_is_scored_on_the_same_milestones(milestones):
    """Covers: M4-REQ-04b"""
    made = forecasts_at(milestones, date(2026, 5, 1))
    by_method = {}
    for f in made:
        by_method.setdefault(f.method, []).append(f.milestone.milestone_id)
    assert len(by_method) == 3
    assert len({tuple(ids) for ids in by_method.values()}) == 1


def test_the_score_matches_one_worked_by_hand(milestones):
    """Errors of 4 late and 2 early, and one unfinished 10 days past its date.

    Covers: M4-REQ-04b, M4-REQ-04c
    """
    base = replace(milestones[0], planned_start=date(2026, 10, 1), planned_end=date(2026, 11, 1))
    day = date(2026, 11, 10)

    def forecast(actual, predicted, chance):
        return Forecast(
            date(2026, 10, 15),
            replace(base, actual_end=actual),
            FULL,
            predicted,
            predicted - timedelta(days=3),
            predicted + timedelta(days=3),
            chance,
        )

    score = _score(
        FULL,
        [
            forecast(day + timedelta(days=4), day, 0.5),
            forecast(day - timedelta(days=2), day, 1.0),
            forecast(None, AS_OF - timedelta(days=10), 0.0),
        ],
        AS_OF,
    )
    assert score.mean_error_days == 3.0
    assert score.mean_bias_days == 1.0
    assert score.least_error_days == round(16 / 3, 1)
    assert score.in_range == 0.5
    assert score.late_score == round((0.25 + 0 + 1) / 3, 3)


def test_unfinished_milestones_are_reported(store):
    """Covers: M4-REQ-04c"""
    result = run_backtest(store, AS_OF)
    assert 0 < result.unfinished < result.forecasts
    assert f"For {result.unfinished} of the forecasts" in as_markdown(result)


def test_the_document_records_exactly_what_the_backtest_prints(loaded, tmp_path, capsys):
    """Whatever the result is, the document says it.

    Covers: M4-REQ-04d
    """
    assert main(["backtest", "--db", str(tmp_path / "portfolio.db")]) == 0
    printed = capsys.readouterr().out.strip()
    doc = Path(__file__).parent.parent / "docs" / "forecasting.md"
    assert printed in doc.read_text(encoding="utf-8")


def test_the_figures_quoted_in_prose_match_the_backtest(store):
    """Covers: M4-REQ-04d"""
    result = run_backtest(store, AS_OF)
    full = next(s for s in result.scores if s.method == FULL)
    quoted = f"scoring {full.late_score} against {result.base_late_score}"
    readme = Path(__file__).parent.parent / "README.md"
    assert quoted in " ".join(readme.read_text(encoding="utf-8").split())


def test_backtest_needs_a_store(tmp_path, capsys):
    """Covers: M4-REQ-04d"""
    assert main(["backtest", "--db", str(tmp_path / "none.db")]) == 1
    assert "bpa standardize" in capsys.readouterr().err
