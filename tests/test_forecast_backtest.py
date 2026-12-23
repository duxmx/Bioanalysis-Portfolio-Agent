"""The backtest sees only what was known at each cutoff (M4-REQ-04)."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from portfolio_agent.cli import main
from portfolio_agent.forecast.backtest import (
    FIRST,
    FULL,
    LATE_SHARE,
    METHODS,
    PLAN,
    Forecast,
    cutoffs,
    forecasts_at,
    run_backtest,
    score,
)
from portfolio_agent.forecast.history import Milestone, read_milestones
from portfolio_agent.forecast.report import many_portfolios, one_portfolio
from portfolio_agent.forecast.validation import run_seeds

AS_OF = date(2026, 12, 1)


@pytest.fixture
def milestones(store):
    return read_milestones(store)


def _figures(result):
    forecasts, stalled = result
    return [m.milestone_id for m in stalled], [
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
    assert before[1]
    assert _figures(forecasts_at(scrambled, cutoff)) == before


def test_no_forecast_is_for_a_date_already_past(milestones):
    """Covers: M4-REQ-03b, M4-REQ-04b"""
    for cutoff in cutoffs(milestones, AS_OF):
        for f in forecasts_at(milestones, cutoff)[0]:
            if f.method == LATE_SHARE:
                assert f.predicted is None
                continue
            assert f.predicted > cutoff
            if f.method != PLAN:
                assert cutoff < f.low <= f.predicted <= f.high


def test_every_method_is_scored_on_the_same_milestones(milestones):
    """Covers: M4-REQ-04b"""
    made, stalled = forecasts_at(milestones, date(2026, 9, 1))
    by_method = {}
    for f in made:
        by_method.setdefault(f.method, []).append(f.milestone.milestone_id)
    assert set(by_method) == set(METHODS)
    (shared,) = {tuple(ids) for ids in by_method.values()}
    assert stalled
    assert not {m.milestone_id for m in stalled} & set(shared)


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

    result = score(
        FULL,
        [
            forecast(day + timedelta(days=4), day, 0.5),
            forecast(day - timedelta(days=2), day, 1.0),
            forecast(None, AS_OF - timedelta(days=10), 0.0),
        ],
        AS_OF,
    )
    assert result.mean_error_days == 3.0
    assert result.mean_bias_days == 1.0
    assert result.least_error_days == pytest.approx(16 / 3)
    assert result.in_range == 0.5
    assert result.late_score == pytest.approx((0.25 + 0 + 1) / 3)
    # All three were late, so there is no order to judge.
    assert result.ranking is None


def _chance(planned_end, actual_end, chance):
    milestone = Milestone(
        "T-1", "ST-1", "active", None, None, None, date(2026, 1, 1), planned_end, actual_end
    )
    return Forecast(date(2026, 2, 1), milestone, FULL, late_chance=chance)


def test_a_milestone_already_due_is_not_scored_on_lateness():
    """Saying that overdue work will be late predicts nothing.

    Covers: M4-REQ-04e
    """
    late, on_time = date(2026, 4, 1), date(2026, 2, 20)
    overdue = [_chance(day, late, 0.0) for day in (date(2026, 1, 20), date(2026, 2, 1))]
    assert score(FULL, overdue, AS_OF).late_score is None
    fair = _chance(date(2026, 3, 1), on_time, 0.5)
    assert score(FULL, [*overdue, fair], AS_OF).late_score == 0.25


def test_ranking_is_the_chance_a_late_milestone_is_put_first():
    """Pairs of late and on time: 0.9 beats both, 0.4 beats one and ties one.

    Covers: M4-REQ-04e
    """
    planned, late, on_time = date(2026, 3, 1), date(2026, 4, 1), date(2026, 2, 20)
    made = [
        _chance(planned, late, 0.9),
        _chance(planned, late, 0.4),
        _chance(planned, on_time, 0.4),
        _chance(planned, on_time, 0.1),
    ]
    assert score(FULL, made, AS_OF).ranking == pytest.approx(3.5 / 4)


def test_what_was_left_out_is_reported(store):
    """Covers: M4-REQ-04c, M4-REQ-05a"""
    result = run_backtest(store, AS_OF)
    assert 0 < result.unfinished < result.forecasts
    assert 0 < result.not_yet_due < result.forecasts
    text = one_portfolio(result)
    assert f"{result.unfinished} are of milestones still unfinished" in text
    assert f"{result.stalled} more were left out as stalled" in text


def test_the_document_records_exactly_what_the_backtest_prints(loaded, tmp_path, capsys):
    """Whatever the result is, the document says it.

    CI checks the results over generated portfolios the same way, because they
    take too long for this suite.

    Covers: M4-REQ-04d
    """
    doc = Path(__file__).parent.parent / "docs" / "forecasting.md"
    store = str(tmp_path / "portfolio.db")
    assert main(["backtest", "--db", store, "--check", str(doc)]) == 0
    other = tmp_path / "other.md"
    other.write_text("something else", encoding="utf-8")
    assert main(["backtest", "--db", store, "--check", str(other)]) == 1
    assert "does not hold this result" in capsys.readouterr().err


def test_the_readme_quotes_figures_the_document_records():
    """Covers: M4-REQ-04d"""
    root = Path(__file__).parent.parent
    doc = (root / "docs" / "forecasting.md").read_text(encoding="utf-8")
    readme = " ".join((root / "README.md").read_text(encoding="utf-8").split())
    unseen = doc.split("--seeds 5000-5029`")[1]

    def cells(method):
        row = next(x for x in unseen.splitlines() if x.startswith(f"| {method} |"))
        return [c.strip() for c in row.split("|")]

    assert f"{cells(FULL)[2]} days on average, against {cells(PLAN)[2]} for the plan" in readme
    assert f"scored {cells(FULL)[6]} against {cells(LATE_SHARE)[6]}" in readme


def test_generated_portfolios_are_scored_and_averaged():
    """Uses seeds the settings were chosen on, never the ones kept unseen.

    Covers: M4-REQ-04f
    """
    seeds = range(9000, 9002)
    results = run_seeds(seeds, 40)
    assert len(results) == 2
    assert results[0] != results[1]
    assert results[0] == run_seeds([9000], 40)[0]
    text = many_portfolios(seeds, 40, results)
    errors = [s.mean_error_days for r in results for s in r.scores if s.method == FIRST]
    assert f"| {FIRST} | {sum(errors) / 2:.2f} |" in text


@pytest.mark.parametrize(
    "arguments", [["--seeds", "nine"], ["--seeds", "5-1"], ["--seeds", "1-1", "--studies", "50"]]
)
def test_backtest_refuses_seeds_or_sizes_it_cannot_use(arguments, capsys):
    """Covers: M4-REQ-04f"""
    assert main(["backtest", *arguments]) == 2
    assert capsys.readouterr().err


def test_backtest_needs_a_store(tmp_path, capsys):
    """Covers: M4-REQ-04d"""
    assert main(["backtest", "--db", str(tmp_path / "none.db")]) == 1
    assert "bpa standardize" in capsys.readouterr().err
